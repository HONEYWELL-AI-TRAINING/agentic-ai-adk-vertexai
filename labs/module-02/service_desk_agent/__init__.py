"""Service Desk Agent: the first component of the Enterprise Operations Copilot.

Module 1's v1 lives in ``agent.py`` (``root_agent``). Module 2 adds ``agent_m02.py``,
whose ``app`` (the memory agent with its context policy) is what ``adk web`` serves.
"""

from . import _offline  # lab fallback: registers the offline stand-in (inert unless AGENT_MODEL=offline-*)
from . import agent
from .agent_m02 import app
