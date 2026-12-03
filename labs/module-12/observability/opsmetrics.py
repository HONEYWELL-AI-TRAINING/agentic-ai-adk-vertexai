"""Latency percentiles and rates from spans and run records (guide 3.1)."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.trace import StatusCode

from .telemetry import AGENT, OP, TOOL


def percentile(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile (q in 0..100). Small samples make p95 a single run: say so when you quote it."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def seconds(span: ReadableSpan) -> float:
    return (span.end_time - span.start_time) / 1e9


def latency_by(spans: Iterable[ReadableSpan], op: str, key: str) -> dict[str, dict[str, float]]:
    """p50 / p95 / n of span durations for one operation, grouped by an attribute (agent name, tool name, model)."""
    groups: dict[str, list[float]] = defaultdict(list)
    for s in spans:
        a = s.attributes or {}
        if a.get(OP) == op:
            groups[str(a.get(key, "?"))].append(seconds(s))
    return {k: {"n": len(v), "p50": round(percentile(v, 50), 3), "p95": round(percentile(v, 95), 3)} for k, v in sorted(groups.items())}


def tool_failure_rate(spans: Iterable[ReadableSpan]) -> dict[str, dict[str, float]]:
    """Per tool: calls, failures (an ERROR span, or a result that carried an error) and the failure rate."""
    calls: dict[str, int] = defaultdict(int)
    failed: dict[str, int] = defaultdict(int)
    for s in spans:
        a = s.attributes or {}
        if a.get(OP) != "execute_tool" or a.get("span.role") == "handoff" or a.get(TOOL) == "set_model_response":
            continue
        name = str(a.get(TOOL))
        calls[name] += 1
        if a.get("tool.failed") or s.status.status_code == StatusCode.ERROR:
            failed[name] += 1
    return {n: {"calls": calls[n], "failed": failed[n], "rate": round(failed[n] / calls[n], 3)} for n in sorted(calls)}


def ops_summary(records: Sequence[dict]) -> dict:
    """One row of operational numbers over run records (see runs.RunRecord): the table of guide 3.1."""
    n = len(records) or 1
    secs = [r["seconds"] for r in records]
    calls = [r["llm_calls"] for r in records]
    return {
        "runs": len(records),
        "p50_s": round(percentile(secs, 50), 2), "p95_s": round(percentile(secs, 95), 2),
        "error_rate": round(sum(bool(r["error"]) for r in records) / n, 3),
        "tool_failure_runs": round(sum(r["tool_failures"] > 0 for r in records) / n, 3),
        "calls_p50": percentile(calls, 50), "calls_p95": percentile(calls, 95),
        "escalation_rate": round(sum(bool(r["escalated"]) for r in records) / n, 3),
        "resolved_rate": round(sum(bool(r["resolved"]) for r in records) / n, 3),
    }
