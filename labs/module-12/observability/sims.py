"""Lab infrastructure, not part of the agents: stand-in models that behave like two Gemini tiers.

Modules 9 and 11 ship scripted stand-ins whose latency is a few milliseconds and whose token counts are fixed. A
dashboard of identical bars teaches nothing, so these subclasses add what a real model shows:

* ``offline-stand-in``       the Module 9 team model with realistic latency (jitter, longer for longer prompts)
* ``offline-stand-in-lite``  the "cheap tier": faster, priced lower in ``data/pricing.json``, and WORSE in one deliberate
                             way: the Diagnostics specialist often drops its knowledge-base citation (seeded, so a
                             rerun gives the same answer). That is what Lab 03's quality gate has to catch.
* ``offline-desk``           the Module 11 desk model with token counts estimated from the request (the original
                             always reports 100) and the same latency model.

They are NOT language models. Latency is scaled by ``SIM_LATENCY`` (seconds per call at 1.0 tokens/ms; default 0.12; set
0 for instant tests). Real numbers come from Gemini: set ``AGENT_MODEL`` and ``DESK_MODEL`` to a Gemini model id.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import random
from collections.abc import AsyncGenerator

from google.adk.models import LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry, _llm_registry_dict

from .settings import use_module_paths

use_module_paths()
from desk import standin as desk_standin  # noqa: E402  (Module 11)
from incident_team import offline  # noqa: E402  (Module 9)

DEGRADE_RATE = 0.6          # share of Diagnostics answers where the lite model drops the KB citation
_rng = random.Random(12)


def sim_seconds(tokens: int, lite: bool = False) -> float:
    """A latency draw: base + per-token + log-normal jitter. Lite is about 2.2x faster."""
    base = float(os.getenv("SIM_LATENCY", "0.12"))
    if base <= 0:
        return 0.0
    draw = base * (0.6 + tokens / 1500) * _rng.lognormvariate(0, 0.35)
    return draw / 2.2 if lite else draw


def _stable_fraction(text: str) -> float:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


class SimTeam(offline.OfflineTeam):
    """Module 9's stand-in with a latency model and an optional cheap-tier degradation."""

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-stand-in.*"]

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        view = offline._View(llm_request)
        lite = self.model.endswith("-lite")
        await asyncio.sleep(sim_seconds(view.tokens, lite))
        async for response in super().generate_content_async(llm_request, stream):
            if lite and view.name == "diagnostics":
                self._degrade(view, response)
            yield response

    @staticmethod
    def _degrade(view, response: LlmResponse) -> None:
        for part in (response.content.parts if response.content else []):
            call = part.function_call
            if call and call.name == "set_model_response" and _stable_fraction(view.task) < DEGRADE_RATE:
                args = dict(call.args or {})
                args["evidence"] = [e for e in args.get("evidence", []) if not e.startswith("KB-")]
                args["confidence"] = "medium"
                call.args = args


class SimDesk(desk_standin.DeskStandIn):
    """Module 11's stand-in with token counts estimated from the request, and the latency model."""

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-desk.*"]

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        tokens = _estimate(llm_request)
        await asyncio.sleep(sim_seconds(tokens))
        async for response in super().generate_content_async(llm_request, stream):
            if response.usage_metadata:
                response.usage_metadata.prompt_token_count = tokens
            yield response


def _estimate(request: LlmRequest) -> int:
    """About four characters per token over the system instruction, the tool declarations and the conversation."""
    return offline._View._estimate(request.config, request.contents)


def register() -> None:
    """Register the subclasses AHEAD of the originals: ADK picks the first registered pattern that matches a model id.

    The Module 9 stand-in's pattern (``offline-.*``) also matches ``offline-desk``, so order matters. This touches ADK's
    private registry dict; it is lab infrastructure, not something to copy into a service.
    """
    LLMRegistry.register(SimTeam)
    LLMRegistry.register(SimDesk)
    ordered = {k: v for k, v in _llm_registry_dict.items() if v in (SimTeam, SimDesk)}
    ordered.update({k: v for k, v in _llm_registry_dict.items() if k not in ordered})
    _llm_registry_dict.clear()
    _llm_registry_dict.update(ordered)
    for fn in (LLMRegistry.resolve,):
        clear = getattr(fn, "cache_clear", None)
        if clear:
            clear()
