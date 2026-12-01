# adk_escalation.py: the same pause-before-escalation step as an ADK 2.x Workflow (Module 4 guide §6.3)
from typing import Literal

from google.adk import Context, Workflow
from google.adk.apps.app import App, ResumabilityConfig
from google.adk.events import RequestInput
from pydantic import BaseModel

from service_desk_agent import incidents


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    by: str


def propose(ctx: Context, node_input) -> dict:
    ticket = incidents.get_ticket("INC-2041")
    return {"incident": ticket["id"], "from": ticket["priority"], "priority": "P1",
            "page": "payments-platform on-call", "request": "emergency CAB approval for CR-3318"}


def approve(ctx: Context, node_input: dict):
    ctx.state["proposal"] = node_input
    yield RequestInput(message=f"Escalate {node_input['incident']} to {node_input['priority']}?",
                       payload=node_input, response_schema=Decision)     # the reply goes to the next node


def escalate(ctx: Context, node_input: dict) -> dict:
    if node_input["action"] == "reject":
        return {"status": "declined", "by": node_input["by"]}
    p = ctx.state["proposal"]
    return incidents.escalate_incident(f"adk:{ctx.session.id}:{p['priority']}", p["incident"], p["priority"],
                                       p["page"], p["request"], approved_by=node_input["by"])


workflow = Workflow(name="escalation", edges=[("START", propose, approve, escalate)])
app = App(name="escalation", root_agent=workflow, resumability_config=ResumabilityConfig(is_resumable=True))
