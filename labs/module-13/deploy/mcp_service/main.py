"""Cloud Run entry point for the Module 6 Service Desk MCP server.

Locally the server binds 127.0.0.1 and checks a lab-issued token. On Cloud Run it must bind 0.0.0.0 and the port in ``$PORT``, and
it must verify tokens against a published key set (``DESK_JWKS_URI``), not a key file from the lab. Cloud Run's own IAM check
(``roles/run.invoker``) sits in front of it: with ``--no-allow-unauthenticated`` an anonymous request never reaches this code.
"""
from __future__ import annotations

import os

from service_desk_mcp.server import mcp, token_verifier


def build_app():
    """The ASGI app (also used by the lab's offline check)."""
    mcp.auth = token_verifier()
    return mcp.http_app(path="/mcp", stateless_http=True)


if __name__ == "__main__":
    mcp.auth = token_verifier()
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), path="/mcp",
            stateless_http=True, show_banner=False)
