# approval_mcp.py: Module 4's escalation step, through the Service Desk MCP server (Module 6 guide §5.4)
"""Module 4's workflow keeps its human approval (``interrupt()``); only the *write* moves. This node
replaces ``escalate_incident`` with a call to the server's ``escalate_ticket``, using the workflow's
own token (``tickets:read tickets:escalate``).

Two things moved into the server: it pages the owning team's on-call engineer from the catalogue (the
proposal's ``page`` field is ignored), and it makes the escalation idempotent, so a replay after a crash
returns the first result with ``replayed: True`` instead of paging twice.

Mint the token in the shell, never in a file::

    export DESK_WORKFLOW_TOKEN=$(python lab_idp.py escalation-workflow tickets:read tickets:escalate)
"""

from __future__ import annotations

import os

from fastmcp import Client
from langchain_core.runnables import RunnableConfig

DESK_URL = os.environ.get("DESK_MCP_URL", "http://127.0.0.1:8765/mcp")


async def escalate(state: dict, config: RunnableConfig) -> dict:
    p = state["proposal"]
    async with Client(DESK_URL, auth=os.environ["DESK_WORKFLOW_TOKEN"]) as desk:   # tickets:read tickets:escalate
        result = await desk.call_tool("escalate_ticket", {
            "ticket_id": p["incident"], "priority": p["priority"],
            "reason": p["request"], "approved_by": state["decision"]["by"],
        })
    return {"escalation": result.structured_content}
