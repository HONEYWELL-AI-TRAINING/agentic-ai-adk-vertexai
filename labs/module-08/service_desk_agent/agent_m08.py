# service_desk_agent/agent_m08.py: the generalist and the router over three specialists (Module 8 guide §5.1)
"""The two agents the routing benchmark compares, built by functions because their toolsets need tokens.

* ``build_generalist()``: everything the agent has accumulated in one prompt: Module 6's agent plus the
  runbook and pod-log tools Module 2 added. This is "one agent with dozens of tools".
* ``build_router()``: no tools of its own, three ``single_turn`` specialists as sub-agents (guide §5.1).
* ``build_app(root)``: what ``adk web``, the notebooks and ``run_routing.py`` run.
"""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin

from .agent_m02 import APP_NAME
from .agent_m06 import build_desk_agent
from .ops_tools import fetch_pod_logs, get_runbook, search_runbook
from .specialists import build_specialists

ROUTER = """You are the Service Desk Agent of the Enterprise Operations Copilot.
Answer by delegating to the specialist whose description fits the question; you have no other tools.
- If the question names no service you can act on, ask ONE clarifying question and stop.
- Delegate to at most two specialists, and never repeat a delegation with the same arguments.
- Pass the engineer's wording and every INC-, DEP- and CR- ID through unchanged.
- Cite every ID the specialists return. Your tools are read-only (POL-004): decline changes in one sentence.
Answer in at most five sentences: likely cause, evidence, next step."""


def build_generalist() -> LlmAgent:
    """One agent, every tool: Module 6's Solution Build agent plus Module 2's runbook and pod-log tools."""
    desk = build_desk_agent()
    return desk.clone(update={"name": "service_desk_generalist",
                              "tools": [*desk.tools, search_runbook, get_runbook, fetch_pod_logs]})


def build_router(specialists: dict[str, LlmAgent] | None = None) -> LlmAgent:
    """The parent: it sees each specialist's name, description and input schema, and nothing else."""
    specialists = specialists or build_specialists()
    return LlmAgent(
        name="service_desk_router",
        model=os.environ["AGENT_MODEL"],
        description="Routes engineers' questions about failing deployments to specialists.",
        instruction=ROUTER,
        sub_agents=[specialists["change_risk"], specialists["diagnostics"], specialists["knowledge"]],
    )


def build_app(root: LlmAgent) -> App:
    return App(name=APP_NAME, root_agent=root, plugins=[ReflectAndRetryToolPlugin(max_retries=2)])
