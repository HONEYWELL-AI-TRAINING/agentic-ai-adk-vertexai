# service_desk_mcp/settings.py: names the server and the lab identity provider agree on (Module 6 guide §6.3)
"""Shared constants. ``URL`` is both where clients connect and the audience of every token."""

from __future__ import annotations

import os
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
OUTPUTS = MODULE / "outputs"
URL = os.environ.get("DESK_MCP_URL", "http://127.0.0.1:8765/mcp")     # also the tokens' audience
ISSUER = "https://lab-idp.example"                                      # the lab identity provider
SCOPES = ("tickets:read", "tickets:write", "tickets:escalate")
