# service_desk_agent/desk_mcp.py: the agent reaches tickets only through the Service Desk MCP server (Module 6 guide §5.2)
"""No ticketing code in the agent: one toolset, connecting with the agent's own identity.

``DESK_MCP_TOKEN`` is a token for *this* server with the ``tickets:read`` scope. It comes from the shell
(``export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)``), never from ``.env``.
"""

from __future__ import annotations

import os

from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

DESK_URL = os.environ.get("DESK_MCP_URL", "http://127.0.0.1:8765/mcp")
DESK_TOOLS = ["search_tickets", "get_ticket"]          # read-only: the agent stays within POL-004


def service_desk_toolset() -> McpToolset:
    if not os.environ.get("DESK_MCP_TOKEN"):
        raise RuntimeError("DESK_MCP_TOKEN is not set. Mint the agent's token in the shell: "
                           "export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)")
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=DESK_URL,
            headers={"Authorization": f"Bearer {os.environ['DESK_MCP_TOKEN']}"},   # the agent's own identity
            timeout=10,
        ),
        tool_filter=DESK_TOOLS,
    )


async def preflight(toolset: McpToolset) -> list[str]:
    """Fail fast at start-up: ADK drops a toolset that cannot connect and runs the agent without it."""
    names = sorted(tool.name for tool in await toolset.get_tools())
    missing = sorted(set(DESK_TOOLS) - set(names))
    if missing:
        raise RuntimeError(f"Service Desk MCP server is missing {missing}: check DESK_MCP_URL and the token's scopes")
    return names
