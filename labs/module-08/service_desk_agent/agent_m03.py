# service_desk_agent/agent_m03.py: agentic RAG with source routing, grading and a self-check (Module 3 guide §6.2)
"""The Module 3 Solution Build.

* ``rag_agent``: the Module 2 memory agent with routing rules, a clock, the retrieval
  tools and the grading callback.
* ``agentic_rag``: an ADK 2.x graph workflow that runs the agent, verifies its citations
  and allows one bounded revision before delivering the answer with its sources.
* ``build_app`` / ``app``: what ``adk web``, the notebooks and the benchmarks run.
"""

from __future__ import annotations

from typing import Any

from google.adk import Context, Event, Workflow
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from .agent_m02 import APP_NAME, MEMORY_RULES, memory_agent
from .citations import citation_problems
from .context_meter import ContextMeter
from .context_policy import make_compaction
from .grading import grade_and_number
from .ops_tools import save_incident_note
from .rag_tools import lab_now, search_changes, search_knowledge
from .summary_prompt import INCIDENT_SUMMARY_PROMPT
from .team_memory import recall_team_conventions
from .tools import run_diagnostic, search_tickets

RAG_RULES = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about incidents, changes and failing deployments.

Plan before you search:
1. Name the service: "payments" means payments-api. If no catalogue service fits,
   ask ONE clarifying question and stop. Do not guess a service name.
2. Turn time words into UTC times from the current time: "last night" runs from
   18:00 the previous day until now, "today" from 00:00. With no time words, use
   the last 7 days.
3. Split the question into the facts you need and route each one:
   - what changed and when         -> search_changes (leave service empty to see dependencies)
   - what state it is in right now -> run_diagnostic (at most two diagnostics)
   - incident history              -> search_tickets; check ticket history first when asked why something fails
   - procedures, limits and fixes  -> search_knowledge, with keywords, not the whole question
   Greetings and thanks need no tools.
4. If a result carries next_step, follow it. If a tool returns status "error", read
   error_message and fix the arguments once. Never call the same tool with the same arguments twice.

Answer from evidence:
5. Every tool result carries a cite number such as [3]. Put it after each claim it supports,
   and name the IDs (INC-, KB-, DEP-, CR-) you rely on. Live results describe the moment
   they were retrieved; say when.
6. A change can cause a problem only if it was live before the problem started.
7. Your tools are read-only (POL-004). If asked to change something (restart, roll back,
   scale), decline in one sentence, call no tools and recommend a change request.

Answer in at most six sentences: conclusion, evidence with citations, next step."""

DYNAMIC_CONTEXT = """Current time (UTC): {temp:now}
Caller: {user:display_name?} (team {user:team?}).
Incident notes so far: {incident_notes?}"""


def set_clock(callback_context: CallbackContext) -> None:
    callback_context.state["temp:now"] = lab_now().isoformat(timespec="minutes")


rag_agent = memory_agent.clone(update={
    "static_instruction": RAG_RULES + "\n" + MEMORY_RULES,
    "instruction": DYNAMIC_CONTEXT,
    "tools": [search_changes, run_diagnostic, search_tickets, search_knowledge,
              save_incident_note, PreloadMemoryTool(), recall_team_conventions],
    "before_agent_callback": set_clock,
    "after_tool_callback": grade_and_number,     # replaces Module 2's trim: no raw logs in this toolset
})

# --- self-check: one bounded revision when citations do not hold -----------------
MAX_REVISIONS = 1


def _text(node_input: Any) -> str:
    if isinstance(node_input, str):
        return node_input
    return "".join(p.text or "" for p in getattr(node_input, "parts", None) or [])


def verify_answer(ctx: Context, node_input: Any):
    answer = _text(node_input)
    ledger = ctx.state.get("temp:evidence", [])
    problems = citation_problems(answer, ledger)
    revisions = ctx.state.get("temp:revisions", 0)
    if problems and revisions < MAX_REVISIONS:
        ctx.state["temp:revisions"] = revisions + 1
        evidence = "\n".join(f"[{e['n']}] {e['ref']} ({e['as_of']}): {e['text'][:300]}" for e in ledger)
        brief = (f"Question: {ctx.user_content.parts[0].text}\n\nYour draft answer:\n{answer}\n\n"
                 f"Self-check failed: {'; '.join(problems)}. Rewrite the answer from this evidence, "
                 f"or search for what is missing:\n{evidence or '(no evidence yet)'}")
        return Event(route="REVISE", output=brief)       # the re-entered agent sees only this input
    if problems:
        answer += f"\n\n(Self-check: {'; '.join(problems)}.)"
    ctx.state["temp:answer"] = answer
    return Event(route="DONE")


def deliver(ctx: Context, node_input: Any) -> str:
    """Append the sources the answer cites: documents by ID, live data with its time."""
    answer, ledger = ctx.state["temp:answer"], ctx.state.get("temp:evidence", [])
    cited = [e for e in ledger if f"[{e['n']}]" in answer]
    if not cited:
        return answer
    return answer + "\n\nSources:\n" + "\n".join(f"[{e['n']}] {e['ref']} ({e['kind']}, {e['as_of']})" for e in cited)


agentic_rag = Workflow(name="agentic_rag", edges=[
    ("START", rag_agent, verify_answer),
    (verify_answer, {"REVISE": rag_agent, "DONE": deliver}),
])


def build_app(root=agentic_rag) -> App:
    return App(name=APP_NAME, root_agent=root,
               plugins=[ContextMeter(), ReflectAndRetryToolPlugin(max_retries=2)],
               events_compaction_config=make_compaction(INCIDENT_SUMMARY_PROMPT))


app = build_app()                          # the Module 3 Solution Build: what adk web serves
