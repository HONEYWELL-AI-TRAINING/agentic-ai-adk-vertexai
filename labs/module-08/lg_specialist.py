# lg_specialist.py: a LangGraph specialist served over A2A (Module 8 guide §7.2)
"""The graph stays a LangGraph graph; an A2A server wraps it; ADK calls it like any other specialist.

    uvicorn lg_specialist:app --port 8011

The graph's one node reads the change records in ``data/`` and rates the risk by rule, so the whole stretch runs
with no model. In the course's own system it would be Module 4's investigation graph.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TypedDict

from a2a.helpers.proto_helpers import (
    new_task_from_user_message, new_text_artifact_update_event, new_text_status_update_event)
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events.event_queue_v2 import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, TaskState
from langgraph.graph import END, START, StateGraph
from starlette.applications import Starlette

DATA = Path(__file__).resolve().parent / "data"
URL = "http://localhost:8011"


class RiskState(TypedDict):
    question: str
    answer: str


def score(state: RiskState) -> dict:
    """Rate the change a question names: a change that is not live yet cannot be the cause, and is not a risk to roll back."""
    records = {r["id"]: r for r in json.loads((DATA / "change_records.json").read_text())}
    ids = re.findall(r"(?:DEP|CR)-\d{4}", state["question"])
    if not ids or ids[0] not in records:
        return {"answer": "UNKNOWN: name a DEP- or CR- ID so I can find its change record."}
    record = records[ids[0]]
    pending = "waiting" in record["status"]
    rating = "LOW" if pending else "HIGH"
    why = "is not live yet" if pending else f"is {record['status']}"
    return {"answer": f"{rating}: {record['id']} ({record['service']}) {why}."}


graph = StateGraph(RiskState).add_node("score", score).add_edge(START, "score").add_edge("score", END).compile()


class GraphExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)                                           # first event: the Task
        result = await graph.ainvoke({"question": context.get_user_input(), "answer": ""})
        await event_queue.enqueue_event(new_text_artifact_update_event(
            task.id, task.context_id, "risk", result["answer"], last_chunk=True))
        await event_queue.enqueue_event(new_text_status_update_event(
            task.id, task.context_id, TaskState.TASK_STATE_COMPLETED, "done"))          # terminal state

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("this graph is short enough to run to the end")


card = AgentCard(
    name="change_risk_graph",
    description="Rates the risk of one change record, for example 'Is DEP-8812 safe to roll back?'. "
                "Not for diagnosing a failing pipeline and not for runbooks. Returns HIGH, LOW or UNKNOWN with the reason.",
    version="1.0.0",
    supported_interfaces=[AgentInterface(url=URL, protocol_binding="JSONRPC", protocol_version="1.0")],
    capabilities=AgentCapabilities(streaming=False),
    default_input_modes=["text/plain"], default_output_modes=["text/plain"],
    skills=[AgentSkill(id="score_change_risk", name="Score change risk",
                       description="Risk rating and reason for one deployment or change record.",
                       tags=["change", "risk"], examples=["Is DEP-8812 safe to roll back?"])],
)
handler = DefaultRequestHandler(agent_executor=GraphExecutor(), task_store=InMemoryTaskStore(), agent_card=card)
app = Starlette(routes=[*create_agent_card_routes(card), *create_jsonrpc_routes(handler, rpc_url="/")])
