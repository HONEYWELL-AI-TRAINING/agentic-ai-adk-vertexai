# approval.py: the human decision and the one write the workflow makes (Module 4 guide §3.6, §4.1)
"""``approve`` pauses for the on-call engineer with ``interrupt()``; ``escalate`` pages once per
idempotency key, however many times the node runs."""

from __future__ import annotations

import uuid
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
    # TODO (Lab 02 Part 1): pause for the on-call engineer before anything is paged.
    #   decision = interrupt(state["proposal"], response_schema=Decision)    # waits for Command(resume=...)
    #   On "reject": Command(goto="report", update={"decision": decision}).
    #   On "approve" or "edit": merge decision.get("edits", {}) into the proposal, then
    #   Command(goto="escalate", update={"decision": decision, "proposal": <the merged proposal>}).
    decision = {"action": "approve", "by": "nobody (no human was asked)"}     # replace: nobody is asked yet
    return Command(goto="escalate", update={"decision": decision})


def escalate(state: dict, config: RunnableConfig) -> dict:
    p = state["proposal"]
    key = str(uuid.uuid4())                          # TODO (Lab 02 Part 1): the same key on every re-run of this node
    record = incidents.escalate_incident(key, p["incident"], p["priority"], p["page"], p["request"],
                                         approved_by=state["decision"]["by"])
    return {"escalation": record}
