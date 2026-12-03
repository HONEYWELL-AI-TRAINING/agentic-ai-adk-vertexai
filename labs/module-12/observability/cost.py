"""Cost and token accounting from spans (guide 4.2). Leaf spans (``generate_content``) are the only thing summed."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from opentelemetry.sdk.trace import ReadableSpan

from .telemetry import AGENT, CONVERSATION, MODEL, OP, TOK_IN, TOK_OUT, cost_of


def generations(spans: Iterable[ReadableSpan]) -> list[ReadableSpan]:
    """The model-call spans. Never sum ``invoke_agent`` or ``invoke_workflow``: nested runs would count tokens twice."""
    return [s for s in spans if (s.attributes or {}).get(OP) == "generate_content"]


def span_cost(span: ReadableSpan) -> float | None:
    """USD for one model call, or None when the model has no price (reported as missing, never as zero)."""
    a = span.attributes or {}
    cost = cost_of(str(a.get(MODEL, "")), int(a.get(TOK_IN, 0) or 0), int(a.get(TOK_OUT, 0) or 0))
    return None if cost is None else cost["total"]


@dataclass
class Bucket:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0
    unpriced: int = 0

    def add(self, span: ReadableSpan) -> None:
        a = span.attributes or {}
        self.calls += 1
        self.tokens_in += int(a.get(TOK_IN, 0) or 0)
        self.tokens_out += int(a.get(TOK_OUT, 0) or 0)
        c = span_cost(span)
        if c is None:
            self.unpriced += 1
        else:
            self.cost += c


def cost_by(spans: Iterable[ReadableSpan], key: str) -> dict[str, Bucket]:
    """Group model calls by a span attribute: ``AGENT`` (which specialist), ``MODEL`` or ``CONVERSATION`` (the ticket)."""
    out: dict[str, Bucket] = defaultdict(Bucket)
    for s in generations(spans):
        out[str((s.attributes or {}).get(key, "?"))].add(s)
    return dict(out)


def cost_by_agent(spans: Iterable[ReadableSpan]) -> dict[str, Bucket]:
    return cost_by(spans, AGENT)


def cost_by_ticket(spans: Iterable[ReadableSpan]) -> dict[str, Bucket]:
    return cost_by(spans, CONVERSATION)


def total(spans: Iterable[ReadableSpan]) -> Bucket:
    bucket = Bucket()
    for s in generations(spans):
        bucket.add(s)
    return bucket


def unit_cost(total_cost: float, resolved: int) -> float | None:
    """Cost per RESOLVED ticket: everything spent, divided by what was actually resolved (guide 4.1)."""
    return None if resolved == 0 else total_cost / resolved


def input_growth(spans: Iterable[ReadableSpan]) -> list[int]:
    """Input tokens of each model call in start order: the staircase that explains why steps are expensive (guide 5.3)."""
    return [int((s.attributes or {}).get(TOK_IN, 0) or 0) for s in sorted(generations(spans), key=lambda s: s.start_time)]


def break_even_volume(fixed_monthly: float, saving_per_ticket: float) -> float | None:
    """Tickets per month at which a one-off or monthly cost (tuning, serving) is repaid by the per-ticket saving (guide 4.3)."""
    return None if saving_per_ticket <= 0 else fixed_monthly / saving_per_ticket
