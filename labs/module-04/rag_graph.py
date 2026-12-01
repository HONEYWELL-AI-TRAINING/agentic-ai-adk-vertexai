# rag_graph.py: the same agentic RAG flow as an explicit, stateful LangGraph graph (Module 3 guide §6.3)
"""Plan -> fan out per source (Send) -> grade -> generate -> verify, with a checkpointer per thread.

Module 4 makes this graph durable (a Postgres checkpointer, interrupts). Offline
(AGENT_MODEL=offline-*) the chat model is a scripted stand-in from ``_offline_rag.py``.
"""

from __future__ import annotations

import json
import operator
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent))

from service_desk_agent import rag_tools, tools  # noqa: E402
from service_desk_agent.citations import citation_problems  # noqa: E402
from service_desk_agent.grading import Grades  # noqa: E402

if os.environ["AGENT_MODEL"].startswith("offline-"):
    from service_desk_agent._offline_rag import OfflineChat

    model = OfflineChat(rag_tools.lab_now())                     # scripted: plans, grades and writes by rules
else:
    from langchain.chat_models import init_chat_model

    model = init_chat_model(f"google_genai:{os.environ['AGENT_MODEL']}", temperature=0)


class SubQuery(BaseModel):
    source: Literal["knowledge", "changes", "live"]
    query: str = ""                                  # knowledge: keywords
    service: str = ""
    since: str = ""                                  # changes: ISO 8601 UTC window
    until: str = ""
    check: Literal["pipeline", "config", "dependencies"] = "pipeline"   # live


class QueryPlan(BaseModel):
    sub_queries: list[SubQuery]


class Evidence(TypedDict):
    kind: str                                        # knowledge | changes | live
    ref: str                                         # document ID, record ID, or tool call
    text: str
    as_of: str                                       # when the source said it


class RagState(TypedDict, total=False):
    question: str
    plan: list[dict]                                 # JSON-shaped: checkpoints serialise it
    evidence: Annotated[list[Evidence], operator.add]    # parallel nodes append, never overwrite
    relevant: list[Evidence]
    attempts: int
    answer: str
    unsupported: list[str]
    revisions: int


PLAN_PROMPT = """Current time (UTC): {now}. Plan the searches that answer the question.
knowledge: runbooks, KB, postmortems (keywords). changes: DEP-/CR- records that started in a
window ("last night" is 18:00 the previous day until now). live: run_diagnostic on a service.
{retry}Question: {question}"""


async def plan(state: RagState) -> RagState:
    retry = "The previous plan found too little; use other keywords or a wider window.\n" \
        if state.get("attempts") else ""
    result = await model.with_structured_output(QueryPlan).ainvoke(PLAN_PROMPT.format(
        now=rag_tools.lab_now().isoformat(timespec="minutes"), retry=retry, question=state["question"]))
    return {"plan": [sq.model_dump() for sq in result.sub_queries], "attempts": state.get("attempts", 0) + 1}


def fan_out(state: RagState) -> list[Send]:
    return [Send(sq["source"], sq) for sq in state["plan"]]     # each node gets its own sub-query


async def knowledge(sq: dict) -> RagState:
    found = await rag_tools.search_knowledge(sq["query"], service=sq["service"] or None)
    return {"evidence": [Evidence(kind="knowledge", ref=c["id"], text=c["text"], as_of=c["updated"])
                         for c in found["chunks"]]}


async def changes(sq: dict) -> RagState:
    found = await rag_tools.search_changes(sq["since"], sq["until"], service=sq["service"] or None)
    return {"evidence": [Evidence(kind="changes", ref=c["id"], text=json.dumps(c), as_of=c["started_at"])
                         for c in found.get("changes", [])]}


async def live(sq: dict) -> RagState:
    result = tools.run_diagnostic(sq["service"], sq["check"])
    return {"evidence": [Evidence(kind="live", ref=f'run_diagnostic("{sq["service"]}", "{sq["check"]}")',
                                  text=json.dumps(result), as_of=rag_tools.lab_now().isoformat())]}


LIVE_TTL = timedelta(minutes=5)


async def grade(state: RagState) -> RagState:
    latest = {e["ref"]: e for e in state["evidence"]}.values()      # the newest reading of each source wins
    cutoff = rag_tools.lab_now() - LIVE_TTL
    live = [e for e in latest if e["kind"] == "live" and datetime.fromisoformat(e["as_of"]) >= cutoff]
    docs = [e for e in latest if e["kind"] != "live"]
    keep: set[str] = set()
    if docs:
        listing = "\n".join(f"- id={e['ref']} | {e['text'][:600]}" for e in docs)
        grades = await model.with_structured_output(Grades).ainvoke(
            f"Mark a result relevant only if it holds a fact needed to answer: {state['question']}\n{listing}")
        keep = {g.id for g in grades.grades if g.relevant}
    return {"relevant": [e for e in docs if e["ref"] in keep] + live}


MAX_REQUERIES = 2


def after_grade(state: RagState) -> Literal["generate", "plan", "insufficient"]:
    planned = {sq["source"] for sq in state["plan"]}
    if planned <= {e["kind"] for e in state["relevant"]}:      # every source the plan asked has evidence
        return "generate"
    return "plan" if state["attempts"] <= MAX_REQUERIES else "insufficient"


async def generate(state: RagState) -> RagState:
    numbered = "\n".join(f"[{i}] {e['ref']} ({e['kind']}, {e['as_of']}): {e['text'][:800]}"
                         for i, e in enumerate(state["relevant"], start=1))
    fix = f"Your last answer had these problems: {'; '.join(state['unsupported'])}.\n" \
        if state.get("unsupported") else ""
    reply = await model.ainvoke(f"{fix}Answer from this evidence only. Put [n] after each claim. "
                                f"Live data describes the moment it was retrieved.\n{numbered}\n\n"
                                f"Question: {state['question']}")
    return {"answer": reply.text}


MAX_REVISIONS = 1


def verify(state: RagState) -> RagState:
    problems = citation_problems(state["answer"], [dict(e, n=i) for i, e in enumerate(state["relevant"], 1)])
    if problems and state.get("revisions", 0) < MAX_REVISIONS:
        return {"unsupported": problems, "revisions": state.get("revisions", 0) + 1}
    note = f"\n\n(Self-check: {'; '.join(problems)}.)" if problems else ""
    return {"unsupported": [], "answer": state["answer"] + note}


def after_verify(state: RagState) -> Literal["generate", "__end__"]:
    return "generate" if state["unsupported"] else END


def insufficient(state: RagState) -> RagState:
    return {"answer": "I could not find enough evidence to answer this. Searched: "
                      + "; ".join(f"{sq['source']}: {sq['query'] or sq['service'] or sq['since'] + ' to ' + sq['until']}"
                                  for sq in state["plan"])}


builder = StateGraph(RagState)
for name, fn in [("plan", plan), ("knowledge", knowledge), ("changes", changes), ("live", live),
                 ("grade", grade), ("generate", generate), ("verify", verify), ("insufficient", insufficient)]:
    builder.add_node(name, fn)
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", fan_out, ["knowledge", "changes", "live"])
for branch in ("knowledge", "changes", "live"):
    builder.add_edge(branch, "grade")          # one edge per branch: grade runs after whichever ran
builder.add_conditional_edges("grade", after_grade, ["generate", "plan", "insufficient"])
builder.add_edge("generate", "verify")
builder.add_conditional_edges("verify", after_verify, ["generate", END])
builder.add_edge("insufficient", END)
graph = builder.compile(checkpointer=InMemorySaver())
