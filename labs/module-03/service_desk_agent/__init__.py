"""Service Desk Agent: the first component of the Enterprise Operations Copilot.

Module 1's v1 lives in ``agent.py`` (``root_agent``). Module 2 added ``agent_m02.py``
(context policy and memory). Module 3 adds ``agent_m03.py``, whose ``app`` (agentic RAG
with source routing, grading and a citation self-check) is what ``adk web`` serves.
"""

from . import _offline  # lab fallback: registers the offline stand-in (inert unless AGENT_MODEL=offline-*)
from . import agent
from .agent_m03 import app
