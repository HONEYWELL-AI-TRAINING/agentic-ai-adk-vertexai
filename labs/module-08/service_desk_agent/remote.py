# service_desk_agent/remote.py: a specialist that lives in another process (Module 8 guide §5.2, §7.2)
"""``RemoteA2aAgent`` consumes an A2A server as a sub-agent. The description is yours, not the card's: the router's
model reads it, and a remote card is text from a system you do not control (guide §4.4)."""

from __future__ import annotations

from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

from . import descriptions


def remote_diagnostics(url: str = "http://localhost:8002", timeout: float = 60) -> RemoteA2aAgent:
    """Diagnostics over A2A. ``timeout`` is in seconds: ADK's default is 600, far too long to leave an engineer waiting."""
    return RemoteA2aAgent(name="diagnostics", agent_card=f"{url}/.well-known/agent-card.json",
                          description=descriptions.DESCRIPTIONS["diagnostics"], timeout=timeout)


def remote_change_risk_graph(url: str = "http://localhost:8011", timeout: float = 60) -> RemoteA2aAgent:
    """The LangGraph specialist, named ``change_risk`` so the router and the routing harness treat it as the real one."""
    return RemoteA2aAgent(name="change_risk", agent_card=f"{url}/.well-known/agent-card.json",
                          description=descriptions.DESCRIPTIONS["change_risk"], timeout=timeout)
