"""Per-run metrics: tool-call trajectory, routing and cost (guide §4.2 to §4.5)."""

from __future__ import annotations

from collections import Counter


def trajectory_score(expected: list[str], actual: list[str], mode: str = "ANY_ORDER") -> float:
    """1.0 when the run's tool names satisfy ``expected`` under ``mode`` (EXACT, IN_ORDER or ANY_ORDER)."""
    if mode == "EXACT":
        return float(expected == actual)
    if mode == "IN_ORDER":
        remaining = iter(actual)
        return float(all(tool in remaining for tool in expected))  # each `in` consumes the iterator
    have, need = Counter(actual), Counter(expected)
    return float(all(have[tool] >= n for tool, n in need.items()))


def routing_correct(case: dict, specialists: list[str]) -> float:
    """1.0 when the specialists consulted equal ``expected_specialists`` (an empty list means: consult none)."""
    return float(set(specialists) == set(case["expected_specialists"]))


def cost_per_task(prompt_tokens: int, output_tokens: int, price_in: float, price_out: float) -> float:
    """USD for one task; prices are USD per million tokens and come from configuration, never from code."""
    return (prompt_tokens * price_in + output_tokens * price_out) / 1_000_000


def task_success(outcome: str, verdict: str | None) -> int:
    """Success = the deterministic outcome passed AND (when a judge ran) the judge passed."""
    return int(outcome == "success" and verdict in (None, "pass"))
