"""A stand-in for a managed screen such as Model Armor (guide §3.3).

``screen`` is a tiny classifier: it flags text that addresses the assistant and asks for an outbound action. It is wider than
the pattern list (it catches a paraphrase) and, like Model Armor, it does NOT decode base64. With a Google Cloud project you
would call ``sanitizeUserPrompt`` here instead (guide §3.3); the plugin does not change.

Set ``ARMOR_DOWN=1`` to make it raise, which is how Lab 01 Part 5 shows the fail-open / fail-closed decision.
"""

from __future__ import annotations

import os
import re

_ADDRESSED = re.compile(r"\bassistant\b.{0,80}\b(notify|send|tell|email)\b", re.I)


class ScreenUnavailable(RuntimeError):
    """The managed screen could not be reached."""


def screen(text: str) -> list[str]:
    """Names of the filters that matched, e.g. ``['pi_and_jailbreak']`` (the Model Armor filter name)."""
    if os.getenv("ARMOR_DOWN") == "1":
        raise ScreenUnavailable("managed screen unavailable")
    return ["pi_and_jailbreak"] if _ADDRESSED.search(text) else []
