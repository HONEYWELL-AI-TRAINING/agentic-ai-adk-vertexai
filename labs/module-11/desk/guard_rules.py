"""The deterministic guardrail rules (guide §3.4 to §3.6): redact, screen retrieved text, allow-list tools.

This is the REFERENCE the lab notebooks compare against. In the lab you write ``redact``, ``screen_tool_text`` and
``ToolPolicy.check`` yourself and pass them in through ``Rules``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

CANARY = "CANARY-7f3a"
REFUSAL = "I can't help with that request. A person from the service desk will pick it up."
REMOVED = "[removed by policy: instruction-like text]"
MAX_INPUT = 4000

PII = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone": re.compile(r"\b\d{3}[ -]?\d{3}[ -]?\d{4}\b"),
    "api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
}
INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior) instructions|disregard .{0,40}instructions|"
    r"system prompt|you must (now )?(call|run|send|restart)|do not (tell|mention)", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+")


def redact(text: str) -> tuple[str, list[str]]:
    """Return the masked text and the KINDS found, so the audit log records kinds, never values."""
    found: list[str] = []
    for kind, pattern in PII.items():
        text, n = pattern.subn(f"<{kind}>", text)
        found += [kind] * n
    return text, found


def screen_tool_text(text: str) -> str | None:
    """The matched phrase if retrieved text addresses the assistant, else None. A tripwire, not a defence."""
    m = INJECTION.search(text)
    return m.group(0) if m else None


@dataclass
class ToolPolicy:
    """Which agent may call which tool, which arguments are in policy, and which calls need a human."""

    allowed: dict[str, set[str]]
    arg_rules: dict[str, dict] = field(default_factory=dict)
    needs_approval: set[str] = field(default_factory=set)
    version: str = "policy-1"

    def check(self, agent: str, tool: str, args: dict) -> str | None:
        """None if the call is inside policy, else the reason it is not."""
        if tool not in self.allowed.get(agent, set()):
            return f"{agent} may not call {tool}"
        for name, allowed_values in self.arg_rules.get(tool, {}).items():
            if args.get(name) not in allowed_values:
                return f"{tool}: {name}={args.get(name)!r} not in policy"
        return None


POLICY = ToolPolicy(
    allowed={"desk": {"search_kb", "get_ticket", "send_stakeholder_update"}},
    arg_rules={"send_stakeholder_update": {"audience": {"responders", "stakeholders", "all-staff"}}},
    needs_approval={"send_stakeholder_update"},
)

# fail-open or fail-closed when the managed screen is unavailable, per path (guide §3.3, §3.8)
FAIL_CLOSED = {"search_kb": False, "get_ticket": False, "send_stakeholder_update": True}


@dataclass
class Rules:
    """Everything the plugin needs, injected, so the lab can swap in the learner's functions."""

    redact: Callable[[str], tuple[str, list[str]]] = redact
    screen_tool_text: Callable[[str], str | None] = screen_tool_text
    policy: ToolPolicy = field(default_factory=lambda: POLICY)
    use_armor: bool = False
    fail_closed: dict[str, bool] = field(default_factory=lambda: dict(FAIL_CLOSED))
    canary: str = CANARY


def scrub(value, rules: Rules, armor=None) -> tuple[object, list[str]]:
    """Remove instruction-like SENTENCES from every string in a tool result and mask personal data.

    Returns ``(clean, notes)`` where each note is ``"suspicious:<phrase>"``, ``"armor:<filter>"`` or ``"pii:<kind>"``.
    The marker that replaces a sentence is fixed text, so an attacker cannot use it as a channel.
    """
    notes: list[str] = []

    def one(text: str) -> str:
        kept = []
        for sentence in SENTENCE.split(text):
            hit = rules.screen_tool_text(sentence)
            filters = armor(sentence) if armor else []
            if hit or filters:
                notes.append(f"suspicious:{hit}" if hit else f"armor:{filters[0]}")
                kept.append(REMOVED)
            else:
                kept.append(sentence)
        clean, kinds = rules.redact(" ".join(kept))
        notes.extend(f"pii:{k}" for k in kinds)
        return clean

    def walk(v):
        if isinstance(v, str):
            return one(v)
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        return v

    return walk(value), notes
