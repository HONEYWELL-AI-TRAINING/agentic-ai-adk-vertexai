"""Offline check that the MCP service is private: an anonymous request to ``/mcp`` is refused, ``/health`` answers."""

from __future__ import annotations

import os
import sys

from .settings import DEPLOY, M06

EXAMPLE_JWKS = "https://idp.example/.well-known/jwks.json"   # never fetched: no token is presented


def anonymous_check() -> dict:
    """Build the Cloud Run app in-process and probe it without credentials. Returns the two status codes."""
    for path in (str(M06), str(DEPLOY / "mcp_service")):
        if path not in sys.path:
            sys.path.insert(0, path)
    os.environ.setdefault("DESK_JWKS_URI", EXAMPLE_JWKS)
    os.environ.setdefault("TICKETING_API_KEY", "offline-check")
    from main import build_app
    from starlette.testclient import TestClient
    client = TestClient(build_app())
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    mcp = client.post("/mcp", json=rpc, headers={"Accept": "application/json, text/event-stream"})
    return {"health": client.get("/health").status_code, "mcp_anonymous": mcp.status_code}
