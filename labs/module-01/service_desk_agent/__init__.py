"""Service Desk Agent: the first component of the Enterprise Operations Copilot."""

from . import _offline  # lab fallback: registers the offline stand-in (inert unless AGENT_MODEL=offline-*)
from . import agent
