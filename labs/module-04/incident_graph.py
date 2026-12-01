# incident_graph.py: the Module 3 investigation as a durable LangGraph workflow (Module 4 guide §2–§5)
"""intake -> gather from five systems in parallel (Send) -> explain (Module 3's grade, generate and
verify, reused as a subgraph) -> propose -> approve (interrupt) -> escalate -> report.

The graph is built here and compiled by the caller with a checkpointer (``investigate.py``).
``approve`` and ``escalate``, the human decision and the one write, live in ``approval.py``.
"""

from __future__ import annotations

import asyncio
import json
import operator
import os
from datetime import timedelta
from typing import Annotated, Literal, TypedDict

from langgraph.config import get_stream_writer
from langgraph.errors import NodeError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, Send

import rag_graph                                     # Module 3: grade, generate, verify, the model
from approval import approve, escalate                # the human decision and the one write (Lab 02)
from rag_graph import Evidence, RagState
from service_desk_agent import incidents, ops_tools, rag_tools, tools

SOURCES = ("knowledge", "changes", "diagnostics", "tickets", "logs")


class IncidentState(TypedDict, total=False):
    incident: str                                    # INC-2041
    question: str
    service: str
    deployment: str
    priority: str
    team: str
    evidence: list[Evidence]                              # TODO (Lab 01 Part 2): five parallel writers need a reducer
    gaps: Annotated[list[str], operator.add]              # sources that failed after their retries
    relevant: list[Evidence]
    answer: str
    proposal: dict
    decision: dict
    escalation: dict
    report: str


# --------------------------------------------------------------------------- intake and fan-out

def intake(state: IncidentState) -> IncidentState:
    ticket = incidents.get_ticket(state["incident"])
    service = incidents.get_service(ticket["service"])
    return {"service": ticket["service"], "deployment": ticket["deployment"],
            "priority": ticket["priority"], "team": service["owner_team"]}


def fan_out(state: IncidentState) -> list[Send]:
    # TODO (Lab 01 Part 2): return one Send("gather", task) per source in SOURCES.
    #   Each task is a dict with the state's "incident", "question", "service" and "deployment",
    #   plus "source": the system that task gathers from.
    raise NotImplementedError("Lab 01 Part 2: implement fan_out()")


# --------------------------------------------------------------------------- the five systems

def _live(ref: str, text: str) -> Evidence:
    return Evidence(kind="live", ref=ref, text=text, as_of=rag_tools.lab_now().isoformat())


async def _knowledge(task: dict) -> list[Evidence]:
    found = await rag_tools.search_knowledge("readiness probe timeout start-up rollout stalled",
                                             service=task["service"])
    return [Evidence(kind="knowledge", ref=c["id"], text=c["text"], as_of=c["updated"]) for c in found["chunks"]]


async def _changes(task: dict) -> list[Evidence]:
    now = rag_tools.lab_now()
    since = (now - timedelta(days=1)).replace(hour=18, minute=0)      # "last night"; no service filter
    found = await rag_tools.search_changes(since.isoformat(), now.isoformat())
    return [Evidence(kind="changes", ref=c["id"], text=json.dumps(c), as_of=c["started_at"])
            for c in found["changes"]]


async def _diagnostics(task: dict) -> list[Evidence]:
    results = [tools.run_diagnostic(task["service"], check) for check in ("pipeline", "dependencies")]
    return [_live(f'run_diagnostic("{r["service"]}", "{r["check"]}")', json.dumps(r)) for r in results]


async def _tickets(task: dict) -> list[Evidence]:
    found = tools.search_tickets(task["service"], days=30)
    return [Evidence(kind="tickets", ref=t["id"], text=json.dumps(t), as_of=t["opened"]) for t in found["tickets"]]


async def _logs(task: dict) -> list[Evidence]:
    await asyncio.sleep(float(os.environ.get("LOGS_DELAY_S", "0")))    # the slow system; the lab sets 20 s
    lines = ops_tools.fetch_pod_logs(task["deployment"])["lines"]
    errors = [line for line in lines if " WARN " in line or " ERROR " in line][-6:]
    return [_live(f'fetch_pod_logs("{task["deployment"]}")', " | ".join(errors))]


COLLECTORS = {"knowledge": _knowledge, "changes": _changes, "diagnostics": _diagnostics,
              "tickets": _tickets, "logs": _logs}


async def gather(task: dict) -> IncidentState:
    items = await COLLECTORS[task["source"]](task)
    get_stream_writer()({"source": task["source"], "items": len(items)})     # progress, for stream_mode="custom"
    return {"evidence": items}


def source_unavailable(task: dict, error: NodeError) -> IncidentState:
    """After the retries: record the gap and let the investigation carry on without that source."""
    return {"gaps": [f"{task['source']}: {type(error.error).__name__}: {error.error}"]}


# --------------------------------------------------------------------------- Module 3 as a subgraph

class Explained(TypedDict):
    relevant: list[Evidence]
    answer: str


explain_builder = StateGraph(RagState, output_schema=Explained)     # return only these two keys
explain_builder.add_node("grade", rag_graph.grade)
explain_builder.add_node("generate", rag_graph.generate)
explain_builder.add_node("verify", rag_graph.verify)
explain_builder.add_edge(START, "grade")
explain_builder.add_edge("grade", "generate")
explain_builder.add_edge("generate", "verify")
explain_builder.add_conditional_edges("verify", rag_graph.after_verify, ["generate", END])
explain = explain_builder.compile()                 # no checkpointer: it inherits the parent's


# --------------------------------------------------------------------------- propose and report

def propose(state: IncidentState) -> Command[Literal["approve", "report"]]:
    waiting = [json.loads(e["text"]) for e in state["relevant"]
               if e["kind"] == "changes" and "approval" in json.loads(e["text"])["status"]]
    if not waiting or state["priority"] == "P1":
        return Command(goto="report")                # nothing a human needs to decide
    proposal = {"incident": state["incident"], "from": state["priority"], "priority": "P1",
                "page": f"{state['team']} on-call", "request": f"emergency CAB approval for {waiting[0]['id']}",
                "summary": state["answer"]}
    return Command(goto="approve", update={"proposal": proposal})


def report(state: IncidentState) -> IncidentState:
    lines = [state["answer"]]
    if state.get("gaps"):
        lines.append("Not checked: " + "; ".join(state["gaps"]) + ".")
    if state.get("escalation"):
        e = state["escalation"]
        lines.append(f"Escalated {e['incident']} to {e['priority']} ({e['status']}): paged {e['page']}, "
                     f"requested {e['request']}, approved by {e['approved_by']}.")
    elif state.get("decision", {}).get("action") == "reject":
        d = state["decision"]
        lines.append(f"Escalation declined by {d['by']}: {d.get('reason', 'no reason given')}.")
    return {"report": "\n".join(lines)}


# --------------------------------------------------------------------------- the graph

builder = StateGraph(IncidentState)
builder.add_node("intake", intake)
builder.add_node("gather", gather, retry_policy=RetryPolicy(max_attempts=3), timeout=60,
                 error_handler=source_unavailable)
builder.add_node("explain", explain)                 # a compiled graph is a node
builder.add_node("propose", propose)
builder.add_node("approve", approve)
builder.add_node("escalate", escalate)
builder.add_node("report", report)
builder.add_edge(START, "intake")
builder.add_conditional_edges("intake", fan_out, ["gather"])
builder.add_edge("gather", "explain")
builder.add_edge("explain", "propose")
builder.add_edge("escalate", "report")
builder.add_edge("report", END)
