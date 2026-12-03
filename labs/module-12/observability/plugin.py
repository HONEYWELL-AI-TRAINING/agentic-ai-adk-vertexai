"""A plugin that puts what ADK leaves out of its spans (inputs and outputs) on them, masked and clipped (guide 2.4).

ADK 2.x spans carry structure, timings and token counts but not the prompt or the tool arguments. Langfuse is far more
useful with them, and they are also where personal data lives, so this plugin is the single place that decides what
leaves the process: everything goes through :func:`telemetry.clip`, which masks e-mail addresses and phone numbers, and
``CAPTURE_CONTENT=0`` switches content off completely.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from google.adk.events.event import Event
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from .settings import env_flag
from .telemetry import CONTENT, LF, clip

IN, OUT = LF + "observation.input", LF + "observation.output"


def _json(value: Any) -> str:
    return json.dumps(value, default=str)


class TraceContentPlugin(BasePlugin):
    """Registered on the ``App`` so every agent, present and future, is covered by the same rule."""

    def __init__(self) -> None:
        super().__init__(name="trace_content")
        self.enabled = env_flag("CAPTURE_CONTENT", True)
        self._inputs: dict[tuple[str, str], str] = {}

    def _set(self, key: str, value: str) -> None:
        span = trace.get_current_span()
        if self.enabled and span.is_recording():
            span.set_attribute(key, clip(value))

    async def before_model_callback(self, *, callback_context, llm_request) -> Optional[LlmResponse]:
        """Remember what this model call was shown. The generate_content span does not exist yet, so keep it for the event."""
        last = next((c for c in reversed(llm_request.contents) if c.parts), None)
        if last is not None and self.enabled:
            parts = []
            for p in last.parts:
                if p.text:
                    parts.append(p.text)
                elif p.function_response:
                    parts.append(f"[tool result {p.function_response.name}] " + _json(p.function_response.response))
            self._inputs[(callback_context.invocation_id, callback_context.agent_name)] = " ".join(parts)
        return None

    async def on_event_callback(self, *, invocation_context, event) -> Optional[Event]:
        """A model response event carries the span's ``event_id``: file input and output under it for the exporter."""
        if not self.enabled or not event.usage_metadata:
            return None
        out = []
        for p in (event.content.parts if event.content else []):
            if p.text:
                out.append(p.text)
            elif p.function_call:
                out.append(f"[call {p.function_call.name}] " + _json(dict(p.function_call.args or {})))
        if len(CONTENT) > 20000:
            CONTENT.clear()
        CONTENT[event.id] = (self._inputs.pop((event.invocation_id, event.author), ""), " ".join(out))
        return None

    async def before_tool_callback(self, *, tool, tool_args: dict[str, Any], tool_context) -> Optional[dict]:
        self._set(IN, _json(tool_args))
        return None

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result: dict) -> Optional[dict]:
        self._set(OUT, _json(result))
        if isinstance(result, dict) and ("error_message" in result or "error" in result):
            span = trace.get_current_span()           # a tool that answers with an error is a failed tool call
            if span.is_recording():
                text = str(result.get("error_message") or result.get("error"))[:200]
                span.set_attribute("tool.failed", True)
                span.set_status(Status(StatusCode.ERROR, text))
        return None
