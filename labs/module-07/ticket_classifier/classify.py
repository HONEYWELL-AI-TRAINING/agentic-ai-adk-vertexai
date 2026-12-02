"""One classifier interface for every contender: prompted Gemini, tuned Gemini and the offline stand-ins (guide §6.1)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Protocol

from .taxonomy import CODES, SYSTEM_PROMPTED, SYSTEM_TUNED, estimate_tokens, ticket_prompt


@dataclass
class Prediction:
    code: str | None                 # None when the reply is not exactly one taxonomy code
    raw: str
    latency_ms: float | None         # None offline: a NumPy matrix product is not a model call
    input_tokens: int
    output_tokens: int               # reply plus thinking: both are billed at the output rate


class Classifier(Protocol):
    name: str
    offline: bool

    def classify(self, ticket: dict) -> Prediction: ...


def parse_code(reply: str) -> str | None:
    """A reply counts only if it is exactly one taxonomy code (the prompted baseline may answer as JSON)."""
    reply = reply.strip()
    try:
        reply = json.loads(reply)["category"]
    except (ValueError, KeyError, TypeError):
        pass
    return reply if reply in CODES else None


class GeminiClassifier:
    """Live Gemini, prompted or tuned. Needs ``GOOGLE_API_KEY`` (prompted only) or ADC (prompted or a tuned endpoint)."""

    offline = False

    def __init__(self, name: str, model: str, instruction: str, *, constrain: bool, examples: str = "") -> None:
        from google import genai
        from google.genai import types

        self.name, self.model, self.examples = name, model, examples
        # A tuned endpoint lives in one location, so its client is created for that location (guide §6.1).
        self.client = genai.Client(location=model.split("/")[3]) if model.startswith("projects/") else genai.Client()
        self.config = types.GenerateContentConfig(
            system_instruction=instruction, temperature=0.0,
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL))
        if constrain:           # controlled generation: the prompted baseline only; it can hurt a tuned model
            self.config.response_mime_type = "application/json"
            self.config.response_json_schema = {"type": "object", "required": ["category"],
                                                "properties": {"category": {"type": "string", "enum": CODES}}}

    def classify(self, ticket: dict) -> Prediction:
        start = time.perf_counter()
        response = self.client.models.generate_content(model=self.model, contents=self.examples + ticket_prompt(ticket), config=self.config)
        latency = (time.perf_counter() - start) * 1000
        usage = response.usage_metadata
        reply = response.text or ""
        return Prediction(parse_code(reply), reply, latency, usage.prompt_token_count or 0,
                          (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0))


def prompted(model: str, name: str = "prompted (Gemini)") -> GeminiClassifier:
    """The baseline: every definition, rule and example in the system prompt, on every call."""
    return GeminiClassifier(name, model, SYSTEM_PROMPTED, constrain=True)


def tuned(endpoint: str, name: str = "tuned (Gemini endpoint)") -> GeminiClassifier:
    """A tuned model with the short prompt it was trained on, and no controlled generation."""
    return GeminiClassifier(name, endpoint, SYSTEM_TUNED, constrain=False)


def count_tokens(system: str, ticket: dict, reply: str, examples: str = "") -> tuple[int, int]:
    return estimate_tokens(system + examples + ticket_prompt(ticket)), estimate_tokens(reply)
