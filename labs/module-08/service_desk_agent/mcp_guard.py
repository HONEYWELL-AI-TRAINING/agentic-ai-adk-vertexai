# service_desk_agent/mcp_guard.py: the agent honours the server review (Module 5 Lab 02)
"""A review is only a control if the agent enforces it. ``reviewed_tools`` is an ADK
``tool_filter`` predicate: it exposes a tool only while its description and input schema
still match the fingerprint locked by ``review_server.py --lock``. A server that changes a
tool after review (a rug pull) loses that tool at the next ``tools/list``, without anyone
having to notice first.

ADK lists an MCP server's tools once per turn (each ``run_async``) unless
``tool_list_cache_ttl_seconds`` is set, so the check runs on the definitions the model is about to read.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from google.adk.tools import BaseTool

from review_server import LOCKS, fingerprint     # one fingerprint, shared with the review script

MODULE = Path(__file__).resolve().parents[1]


def reviewed_tools(server: str, allow: list[str] | None = None) -> Callable[..., bool]:
    """tool_filter: only allow-listed tools whose definition is unchanged since the review was locked."""
    lock = LOCKS / f"{server}.lock.json"
    approved: dict[str, str] = json.loads(lock.read_text()) if lock.is_file() else {}

    def predicate(tool: BaseTool, readonly_context=None) -> bool:
        if allow is not None and tool.name not in allow:
            return False
        raw = getattr(tool, "raw_mcp_tool", None)
        return raw is not None and approved.get(tool.name) == fingerprint(raw)

    return predicate
