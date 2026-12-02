"""Service Desk Agent: the first component of the Enterprise Operations Copilot.

Module 1's v1 lives in ``agent.py`` (``root_agent``). Module 2 added ``agent_m02.py``
(context policy and memory), Module 3 ``agent_m03.py`` (agentic RAG with source routing,
grading and a citation self-check), Module 5 ``agent_m05.py`` (CI status from GitHub's prebuilt
MCP server) and Module 6 ``agent_m06.py``, whose ``app`` reaches tickets only through the course's
own Service Desk MCP server; it is what ``adk web`` serves.

``adk web`` needs ``DESK_MCP_TOKEN`` in the environment and the server running (README, "Everyday commands").
"""

import os

from . import _offline  # lab fallback: registers the offline stand-in (inert unless AGENT_MODEL=offline-*)

# Lab fallback: without a GitHub token, the agent talks to the offline stand-in server.
if not os.environ.get("GITHUB_MCP"):
    os.environ["GITHUB_MCP"] = "docker" if os.environ.get("GITHUB_PAT") else "standin"
if os.environ["GITHUB_MCP"] == "standin" and not os.environ.get("GITHUB_OWNER"):
    os.environ["GITHUB_OWNER"] = "training-org"            # the stand-in's organisation

from . import agent  # noqa: E402
from .agent_m06 import app  # noqa: E402
