# service_desk_agent/context_policy.py: the context policy as code (Module 2 guide §5.3, §7.5)
"""Compress what stays in the window, and decide what may be cached.

* ``trim_tool_output`` (after_tool_callback): shrink raw logs before the session stores them.
* ``enforce_budget`` (before_model_callback): over budget, mask older tool results in this request only.
* ``make_compaction``: replace old history with a running summary (EventsCompactionConfig).
* ``caching``: explicit context caching settings for the H3 extension (Lab 04).
"""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps.app import EventsCompactionConfig
from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.models.registry import LLMRegistry
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

from .summary_prompt import INCIDENT_SUMMARY_PROMPT

LOG_LINES_KEPT = 30
KEEP_RECENT_OBSERVATIONS = 3
REQUEST_BUDGET_TOKENS = 12_000   # soft budget for one model call (guide §4.1)
SIGNAL = re.compile(r"\b(ERROR|FATAL|WARN)\b|startup complete")


# --- compress a tool result once, before it is stored -------------------------
def trim_tool_output(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                     tool_response: dict) -> dict | None:
    """after_tool_callback: keep only the signal lines of fetch_pod_logs results.

    Return a new dict to replace the stored result, or None to keep it unchanged.
    """
    if tool.name != "fetch_pod_logs" or tool_response.get("status") != "success":
        return None
    lines = tool_response["lines"]
    signal = [line for line in lines if SIGNAL.search(line)]
    kept = list(dict.fromkeys(signal[-LOG_LINES_KEPT:]))     # de-duplicate, keep order
    return {"status": "success", "deployment": tool_response["deployment"],
            "total_lines": len(lines), "signal_lines": len(signal), "lines": kept,
            "note": f"Trimmed to the last {len(kept)} WARN/ERROR/start-up lines."}


# --- compress one request: observation masking over budget ---------------------
def estimate_tokens(llm_request: LlmRequest) -> int:
    """About four characters per token: local, free and close enough for a budget check."""
    return len(llm_request.model_dump_json(include={"contents"})) // 4


def enforce_budget(callback_context: CallbackContext,
                   llm_request: LlmRequest) -> LlmResponse | None:
    """before_model_callback: over budget, replace all but the newest tool results with a stub."""
    if estimate_tokens(llm_request) <= REQUEST_BUDGET_TOKENS:
        return None                  # under budget: leave the prefix alone so caching keeps working
    seen = 0
    for i in range(len(llm_request.contents) - 1, -1, -1):
        content = llm_request.contents[i]
        if not any(p.function_response for p in content.parts or []):
            continue
        seen += 1
        if seen <= KEEP_RECENT_OBSERVATIONS:
            continue
        llm_request.contents[i] = types.Content(role=content.role, parts=[   # new objects:
            types.Part(function_response=types.FunctionResponse(                # never mutate
                id=p.function_response.id, name=p.function_response.name,      # session events
                response={"status": "elided", "note": "Older result removed; call the tool again if needed."}))
            if p.function_response else p
            for p in content.parts])
    return None


# --- compress the history: a running summary -----------------------------------
def make_compaction(prompt: str | None = INCIDENT_SUMMARY_PROMPT, *, token_threshold: int = 20_000,
                    event_retention_size: int = 10) -> EventsCompactionConfig:
    """Summarise older events once a request reaches ``token_threshold`` prompt tokens.

    ``prompt=None`` keeps ADK's built-in summary prompt (Lab 02 compares the two).
    """
    return EventsCompactionConfig(
        token_threshold=token_threshold,           # compact once a request reaches this many prompt tokens
        event_retention_size=event_retention_size,  # keep the newest events verbatim
        summarizer=LlmEventSummarizer(
            llm=LLMRegistry.new_llm(os.environ.get("SUMMARY_MODEL") or os.environ["AGENT_MODEL"]),
            prompt_template=prompt,
        ),
    )


# --- price what you keep: explicit context caching (Lab 04) --------------------
caching = ContextCacheConfig(min_tokens=4096, ttl_seconds=900, cache_intervals=10)
