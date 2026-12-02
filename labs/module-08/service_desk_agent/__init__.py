"""Service Desk Agent: the first component of the Enterprise Operations Copilot.

Module 1's v1 lives in ``agent.py``; Module 2 added ``agent_m02.py`` (context policy and memory), Module 3
``agent_m03.py`` (agentic RAG), Module 5 ``agent_m05.py`` (CI over MCP) and Module 6 ``agent_m06.py`` (tickets
over the course's own MCP server). Module 8 splits that agent: ``specialists.py`` builds Change-Risk,
Diagnostics and Knowledge with scoped toolsets, ``descriptions.py`` holds what the router reads, and
``agent_m08.py`` builds the single generalist and the router over the specialists.

``app`` and ``root_agent`` (what ``adk web`` serves) are the router. They are built on first use because
the toolsets need tokens: ``adk web`` needs the Service Desk MCP server running and three tokens in the
environment (README, "Everyday commands").
"""

import os

from . import _offline  # lab fallback: registers the offline stand-in (inert unless AGENT_MODEL=offline-*)

# Lab fallback: without a GitHub token, the agent talks to the offline stand-in server.
if not os.environ.get("GITHUB_MCP"):
    os.environ["GITHUB_MCP"] = "docker" if os.environ.get("GITHUB_PAT") else "standin"
if os.environ["GITHUB_MCP"] == "standin" and not os.environ.get("GITHUB_OWNER"):
    os.environ["GITHUB_OWNER"] = "training-org"            # the stand-in's organisation

_built: dict = {}


def __getattr__(name: str):
    if name in ("app", "root_agent"):
        if not _built:
            from .agent_m08 import build_app, build_router

            _built["root_agent"] = build_router()
            _built["app"] = build_app(_built["root_agent"])
        return _built[name]
    raise AttributeError(name)
