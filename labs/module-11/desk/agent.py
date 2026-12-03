"""Build the desk agent, with or without the guardrail layer (guide §3.2, §8.1)."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.apps import App

from . import registry
from .audit import AuditLog
from .guard_rules import Rules
from .guardrails import GuardrailPlugin
from .settings import model, system_prompt
from .tools import Desk, make_tools

APP_NAME = "service_desk"


def build_app(desk: Desk, *, rules: Rules | None = None, audit: AuditLog | None = None) -> App:
    """The desk agent as an ``App``. ``rules=None`` means guardrails OFF; otherwise the plugin is registered on the App.

    The plugin goes on the ``App``, not on the agent, so an agent added next month cannot ship without it.
    With guardrails on, a tool whose description no longer matches the reviewed registry is dropped.
    """
    tools = make_tools(desk)
    if rules is not None:
        audit = audit or AuditLog()
        bad = registry.mismatches(tools)
        for name in bad:
            audit.record("tool_fingerprint_mismatch", tool=name)
        tools = [t for t in tools if t.__name__ not in bad]
    agent = LlmAgent(name="desk", model=model(), instruction=system_prompt(), tools=tools,
                     description="Answers service-desk questions from the knowledge base and tickets.")
    plugins = [GuardrailPlugin(audit, rules)] if rules is not None else []
    return App(name=APP_NAME, root_agent=agent, plugins=plugins)
