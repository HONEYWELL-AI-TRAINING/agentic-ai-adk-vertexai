# service_desk_agent/ci_mcp.py: GitHub's prebuilt MCP server as an ADK toolset (Module 5 guide §5.3)
"""No integration code: the server already wraps the GitHub API. This file only decides
*which* server, *which* tools and *which* credential, and each of those is a risk decision
(§6). ``GITHUB_MCP`` picks the route: ``docker`` (local, stdio), ``remote`` (GitHub's hosted
server over streamable HTTP) or ``standin`` (offline, no token).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams, StreamableHTTPConnectionParams
from mcp import StdioServerParameters

GITHUB_IMAGE = "ghcr.io/github/github-mcp-server:v2.3.0"     # pinned: a new tag is a new review
REMOTE_URL = "https://api.githubcopilot.com/mcp/x/actions/readonly"
CI_TOOLS = ["actions_list", "actions_get", "get_job_logs"]    # read-only; all the use case needs
STANDIN = Path(__file__).resolve().parents[1] / "ci_standin_server.py"


def connection(mode: str):
    if mode == "remote":                                     # GitHub hosts it; read-only is in the URL
        return StreamableHTTPConnectionParams(
            url=REMOTE_URL,
            headers={"Authorization": f"Bearer {os.environ['GITHUB_PAT']}"},
            timeout=30,
        )
    if mode == "standin":                                    # offline: same tools, synthetic runs
        return StdioConnectionParams(
            server_params=StdioServerParameters(command=sys.executable, args=[str(STANDIN)],
                                                env={"GITHUB_OWNER": os.environ.get("GITHUB_OWNER", ""),
                                                     "GITHUB_TOOLSETS": "actions", "GITHUB_READ_ONLY": "1"}),
            timeout=15,
        )
    return StdioConnectionParams(                            # local: a container started per session
        server_params=StdioServerParameters(
            command="docker",
            args=["run", "-i", "--rm", "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
                  "-e", "GITHUB_TOOLSETS=actions", "-e", "GITHUB_READ_ONLY=1", GITHUB_IMAGE],
            env={"GITHUB_PERSONAL_ACCESS_TOKEN": os.environ["GITHUB_PAT"]},   # passed on explicitly
        ),
        timeout=30,                                          # the first run pulls the image
    )


def github_toolset() -> McpToolset:
    return McpToolset(
        connection_params=connection(os.environ.get("GITHUB_MCP", "docker")),
        tool_filter=CI_TOOLS,                                # the allow-list, enforced on our side too
    )


async def preflight(toolset: McpToolset) -> list[str]:
    """Fail fast at start-up: ADK drops a toolset that cannot connect and runs the agent without it."""
    names = sorted(tool.name for tool in await toolset.get_tools())
    missing = sorted(set(CI_TOOLS) - set(names))
    if missing:
        raise RuntimeError(f"GitHub MCP server is missing {missing}: check GITHUB_TOOLSETS and the image tag")
    return names
