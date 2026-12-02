# approval.py: the human decision and the one write the workflow makes (Module 4 guide §3.6, §4.1)
"""``approve`` pauses for the on-call engineer with ``interrupt()``; ``escalate`` pages once per
idempotency key, however many times the node runs."""

from __future__ import annotations

from typing import Literal

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command, interrupt
from typing_extensions import TypedDict as Schema

from service_desk_agent import incidents

class Decision(Schema, total=False):
    action: Literal["approve", "edit", "reject"]
    by: str
    edits: dict                                      # e.g. {"priority": "P2"}
    reason: str


def approve(state: dict) -> Command[Literal["escalate", "report"]]:
    decision = interrupt(state["proposal"], response_schema=Decision)   # pauses here until Command(resume=...)
    if decision["action"] == "reject":
        return Command(goto="report", update={"decision": decision})
    proposal = state["proposal"] | decision.get("edits", {})
    return Command(goto="escalate", update={"decision": decision, "proposal": proposal})


def escalate(state: dict, config: RunnableConfig) -> dict:
    p = state["proposal"]
    key = f"{config['configurable']['thread_id']}:{p['priority']}"     # the same key on every re-run
    record = incidents.escalate_incident(key, p["incident"], p["priority"], p["page"], p["request"],
                                         approved_by=state["decision"]["by"])
    return {"escalation": record}
