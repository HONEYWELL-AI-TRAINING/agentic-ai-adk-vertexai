"""ContextMeter: an app-wide plugin that records every model call's tokens and latency.

Attach one per App (``build_app`` does). Lab 01 reads ``meter.calls`` to see what
each request cost; Module 12 turns the same rows into cost per answer.
"""

from __future__ import annotations

import time

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin


class ContextMeter(BasePlugin):
    """Measure every model call in the app: prompt, cached and output tokens, and latency."""

    def __init__(self) -> None:
        super().__init__(name="context_meter")
        self.calls: list[dict] = []
        self._started: dict[str, float] = {}

    async def before_model_callback(self, *, callback_context: CallbackContext,
                                    llm_request: LlmRequest) -> LlmResponse | None:
        self._started[callback_context.invocation_id] = time.perf_counter()
        return None

    async def after_model_callback(self, *, callback_context: CallbackContext,
                                   llm_response: LlmResponse) -> LlmResponse | None:
        usage = llm_response.usage_metadata
        if usage and not llm_response.partial:
            started = self._started.pop(callback_context.invocation_id, time.perf_counter())
            self.calls.append({
                "agent": callback_context.agent_name,
                "prompt": usage.prompt_token_count or 0,
                "cached": usage.cached_content_token_count or 0,
                "output": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
                "latency_s": round(time.perf_counter() - started, 3),
            })
        return None
