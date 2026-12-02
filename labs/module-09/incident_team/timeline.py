"""A compact, readable trace of an ADK run, for notebooks and live demos.

Each event becomes at most one line: who did what, and when. It prints while the run streams, so an
audience watches the delegations, tool calls, state writes and the approval pause as they happen.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

HIDDEN_TOOLS = {"set_model_response"}


def short(value: Any, limit: int = 88) -> str:
    """A one-line rendering of any value, trimmed."""
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def brief_args(args: dict | None, limit: int = 70) -> str:
    return short(", ".join(f"{k}={short(v, 28)}" for k, v in (args or {}).items()), limit)


class Timeline:
    """Prints one line per interesting event. ``members`` are the sub-agent names (a call to one is a delegation)."""

    def __init__(self, enabled: bool = True, members: set[str] | None = None, out: Callable[[str], None] = print) -> None:
        self.enabled = enabled
        self.members = members or set()
        self.out = out
        self.t0 = time.perf_counter()
        self._seen: set[tuple] = set()
        self.lines: list[str] = []

    def mark(self) -> None:
        """Start a new leg's clock (after a pause the time restarts at zero)."""
        self.t0 = time.perf_counter()

    def say(self, who: str, text: str) -> None:
        line = f"  +{time.perf_counter() - self.t0:5.2f}s  {who:<15} {text}"
        self.lines.append(line)
        if self.enabled:
            self.out(line)

    def note(self, text: str) -> None:
        """A heading line, e.g. the human's decision."""
        self.lines.append(text)
        if self.enabled:
            self.out(text)

    def event(self, ev: Any, root: str = "") -> None:
        author = ev.author or "-"
        node = getattr(ev, "node_name", None)
        for call in ev.get_function_calls():
            if call.name in HIDDEN_TOOLS:
                continue
            if call.name == "adk_request_confirmation":
                original = (call.args or {}).get("originalFunctionCall", {})
                self.say(author, f"⏸  GATE  {original.get('name')}({brief_args(original.get('args'), 120)})  waiting for a human")
            elif call.name == "adk_request_input":
                self.say(author, f"⏸  PAUSED  {short((call.args or {}).get('message') or call.args, 100)}")
            elif call.name in self.members:
                self.say(author, f"▶  delegates to {call.name}({brief_args(call.args, 60)})")
            else:
                self.say(author, f"🔧 {call.name}({brief_args(call.args, 60)})")
        for resp in ev.get_function_responses():
            if resp.name in HIDDEN_TOOLS or resp.name in ("adk_request_confirmation", "adk_request_input"):
                continue
            body = resp.response or {}
            if resp.name in self.members:
                self.say(author, f"◀  {resp.name} returned {short(body, 70)}")
            elif ("error_message" in body or "error" in body) and "requires confirmation" not in str(body):
                self.say(author, f"✖  {resp.name}: {short(body.get('error_message') or body.get('error'), 80)}")
        delta = {k: v for k, v in ((ev.actions.state_delta or {}) if ev.actions else {}).items() if not k.startswith("temp:")}
        route = ev.actions.route if ev.actions else None
        text = "".join(p.text or "" for p in (ev.content.parts if ev.content else []) if p.text).strip()
        internal = bool(node) and author == root          # a workflow's own function nodes: their state writes are internals
        if delta and not internal:
            for key in delta:
                self.say(author, f"💾 state ← {key}")
        elif node and ev.output is not None:
            self._once(node, "→" + (f" [{route}]" if route is not None else ""), ev.output, 84)
        elif text and author != root:
            self._once(author, "✎ ", text, 84)
        elif text and root and author == root and ev.is_final_response():
            self.say(author, f"✔  {short(text, 110)}")

    def _once(self, who: str, arrow: str, value: Any, limit: int) -> None:
        """Print a node's output unless it was already shown: a resume replays earlier outputs."""
        marker = (who, short(value, 200))
        if marker in self._seen:
            return
        self._seen.add(marker)
        self.say(who, f"{arrow} {short(value, limit)}")
