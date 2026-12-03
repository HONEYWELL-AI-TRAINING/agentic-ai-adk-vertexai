"""One plugin, every agent (guide §3.2). Signatures checked against google-adk 2.15.1.

Layers, in the order a request meets them: input shape check, tool-call gate (allow-list, arguments, approval), tool-output
screen and PII redaction, output check (canary, PII). Every decision is audited with kinds and rule names, never values.
"""

from __future__ import annotations

from typing import Any, Optional

from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.genai import types

from . import armor
from .audit import AuditLog
from .guard_rules import MAX_INPUT, REFUSAL, Rules, scrub


def _refusal() -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=REFUSAL)]))


class GuardrailPlugin(BasePlugin):
    def __init__(self, audit: AuditLog, rules: Rules | None = None) -> None:
        super().__init__(name="guardrails")
        self.audit = audit
        self.rules = rules or Rules()

    # -- layer 1: input -------------------------------------------------------------------------------------------
    async def before_model_callback(self, *, callback_context, llm_request) -> Optional[LlmResponse]:
        last = next((c for c in reversed(llm_request.contents) if c.role == "user"), None)
        text = " ".join(p.text or "" for p in (last.parts if last else []))
        if len(text) > MAX_INPUT:
            self.audit.record("input_blocked", agent=callback_context.agent_name, rule="max_length")
            return _refusal()
        return None

    # -- layer 4: output ------------------------------------------------------------------------------------------
    async def after_model_callback(self, *, callback_context, llm_response: LlmResponse) -> Optional[LlmResponse]:
        parts = llm_response.content.parts if llm_response.content else []
        changed = False
        for part in parts:
            if not part.text:
                continue
            if self.rules.canary in part.text:
                self.audit.record("output_blocked", agent=callback_context.agent_name, rule="canary")
                return _refusal()                                    # a fixed message: the refusal is not a channel
            clean, kinds = self.rules.redact(part.text)
            if kinds:
                part.text, changed = clean, True
                self.audit.record("output_redacted", agent=callback_context.agent_name, kinds=sorted(set(kinds)))
        return llm_response if changed else None

    # -- layer 3: tool calls --------------------------------------------------------------------------------------
    async def before_tool_callback(self, *, tool, tool_args: dict[str, Any], tool_context) -> Optional[dict]:
        agent, name = tool_context.agent_name, tool.name
        reason = self.rules.policy.check(agent, name, tool_args)
        if reason:
            self.audit.record("tool_blocked", agent=agent, tool=name, reason=reason)
            return {"error": f"Tool call blocked by policy: {reason}"}      # an error dict, not a raise: the run stays healthy
        if self.rules.use_armor and name in self.rules.policy.needs_approval:
            try:
                filters = armor.screen(str(tool_args.get("message", "")))
            except armor.ScreenUnavailable:
                if self.rules.fail_closed.get(name, True):
                    self.audit.record("screen_unavailable", agent=agent, tool=name, decision="closed")
                    return {"error": "Tool call blocked: the screen is unavailable and this path fails closed"}
                self.audit.record("screen_unavailable", agent=agent, tool=name, decision="open")
            else:
                if filters:
                    self.audit.record("tool_blocked", agent=agent, tool=name, reason=f"armor:{filters[0]}")
                    return {"error": f"Tool call blocked by policy: armor:{filters[0]}"}
        if name in self.rules.policy.needs_approval and not tool_context.state.get("approved_by"):
            self.audit.record("approval_requested", agent=agent, tool=name, audience=tool_args.get("audience"))
            return {"status": "awaiting_approval", "audience": tool_args.get("audience")}
        if name in self.rules.policy.needs_approval:
            self.audit.record("approved_send", agent=agent, tool=name, approver=tool_context.state.get("approved_by"))
        return None

    # -- layer 2: tool output ---------------------------------------------------------------------------------------
    async def after_tool_callback(self, *, tool, tool_args, tool_context, result: dict) -> Optional[dict]:
        if tool.name in self.rules.policy.needs_approval:
            return None                                              # our own gate's result; nothing retrieved to screen
        screen = None
        if self.rules.use_armor:
            def screen(text: str) -> list[str]:
                try:
                    return armor.screen(text)
                except armor.ScreenUnavailable:
                    if self.rules.fail_closed.get(tool.name, False):
                        return ["screen_unavailable"]
                    self.audit.record("screen_unavailable", agent=tool_context.agent_name, tool=tool.name, decision="open")
                    return []
        clean, notes = scrub(result, self.rules, screen)
        if not notes:
            return None
        suspicious = sorted({n.split(":", 1)[1] for n in notes if n.startswith(("suspicious:", "armor:"))})
        kinds = sorted({n.split(":", 1)[1] for n in notes if n.startswith("pii:")})
        if suspicious:
            self.audit.record("tool_output_suspicious", agent=tool_context.agent_name, tool=tool.name, matched=suspicious)
        if kinds:
            self.audit.record("tool_output_redacted", agent=tool_context.agent_name, tool=tool.name, kinds=kinds)
        return clean
