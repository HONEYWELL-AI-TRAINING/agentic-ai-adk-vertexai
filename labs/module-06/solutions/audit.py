# service_desk_mcp/audit.py: one audit record per tool call (Module 6 guide §6.6)
"""Middleware, so no tool can forget to log. It records who called which tool, with which
identifiers, and the outcome, refusals included, and never tokens, keys or free text in full."""

from __future__ import annotations

import getpass
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import Middleware, MiddlewareContext

FREE_TEXT = {"title", "summary", "note", "reason"}      # ticket content: it has its own retention rules


def caller() -> tuple[str, list[str]]:
    """(client id, scopes) of the token on this request; over stdio there is no token, so the OS user."""
    token = get_access_token()
    if token is None:
        return f"local:{getpass.getuser()}", []
    return token.client_id, sorted(token.scopes)


def _redact(args: dict) -> dict:
    """Arguments safe to log: identifiers and enums as given, free text as its length and a short hash."""
    return {k: (f"<{len(v)} chars {hashlib.sha256(v.encode()).hexdigest()[:8]}>" if k in FREE_TEXT and isinstance(v, str)
                else v) for k, v in (args or {}).items()}


class AuditMiddleware(Middleware):
    def __init__(self, path: Path) -> None:
        self.path = path

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        who, scopes = caller()
        start, outcome = time.perf_counter(), "ok"
        try:
            return await call_next(context)
        except Exception as exc:
            outcome = f"error:{type(exc).__name__}"
            raise
        finally:
            record = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "caller": who,
                      "scopes": scopes, "tool": context.message.name, "args": _redact(context.message.arguments),
                      "outcome": outcome, "ms": round((time.perf_counter() - start) * 1000)}
            self.path.parent.mkdir(exist_ok=True)
            with self.path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(record) + "\n")
