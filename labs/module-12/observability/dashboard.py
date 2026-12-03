"""A local stand-in for the Langfuse dashboard, built from the same spans and scores (the offline path).

Each section names the Langfuse view it mirrors, so the notebook output and the browser tab can be compared side by side.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from . import cost as costing
from . import opsmetrics as ops
from .scores import ScoreBook
from .telemetry import Telemetry


def bar(value: float, top: float, width: int = 24) -> str:
    n = 0 if top <= 0 else round(width * value / top)
    return "█" * n + "·" * (width - n)


def _table(header: Sequence[str], rows: Sequence[Sequence]) -> str:
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def render(records: Sequence[dict], tel: Telemetry, book: ScoreBook | None = None, *, title: str = "Module 12 dashboard") -> str:
    """Markdown with the views a Langfuse dashboard would show for these runs."""
    spans = tel.store.spans()
    lines = [f"# {title}", "", f"{len(records)} traces, {len(spans)} spans. *(Langfuse: Tracing → Traces)*", ""]

    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in records:
        by[(r["usecase"], r["variant"])].append(r)
    rows = []
    for (usecase, variant), rs in sorted(by.items()):
        s = ops.ops_summary(rs)
        cost_total = sum(r["cost_usd"] for r in rs)
        resolved = sum(r["resolved"] for r in rs)
        per = costing.unit_cost(cost_total, resolved)
        rows.append([usecase, variant, s["runs"], f"{s['p50_s']}", f"{s['p95_s']}", f"{s['error_rate']:.0%}", f"{s['resolved_rate']:.0%}",
                     f"${cost_total:.4f}", "n/a" if per is None else f"${per:.5f}"])
    lines += ["## Volume, latency, errors and unit cost *(Langfuse: Dashboards → Latency, Cost, Traces by name)*", "",
              _table(["use case", "variant", "runs", "p50 s", "p95 s", "errors", "resolved", "total cost", "cost / resolved"], rows), ""]

    agents = costing.cost_by_agent(spans)
    top = max((b.cost for b in agents.values()), default=0)
    lines += ["## Where the money goes: cost by agent *(Langfuse: Cost by model / by metadata)*", "",
              _table(["agent", "calls", "input tok", "output tok", "cost", ""],
                     [[a, b.calls, b.tokens_in, b.tokens_out, f"${b.cost:.4f}", bar(b.cost, top)] for a, b in sorted(agents.items(), key=lambda kv: -kv[1].cost)]), ""]
    models = costing.cost_by(spans, "gen_ai.request.model")
    lines += ["## Cost by model *(Langfuse: Model usage)*", "",
              _table(["model", "calls", "input tok", "output tok", "cost"], [[m, b.calls, b.tokens_in, b.tokens_out, f"${b.cost:.4f}"] for m, b in sorted(models.items())]), ""]
    unpriced = sum(b.unpriced for b in models.values())
    if unpriced:
        lines += [f"> {unpriced} model calls have no price, so their cost shows as $0: add the model to `data/pricing.json` or set PRICE_INPUT_PER_MTOK and PRICE_OUTPUT_PER_MTOK.", ""]

    lat = ops.latency_by(spans, "invoke_agent", "gen_ai.agent.name")
    lines += ["## Latency by agent *(Langfuse: Latency by observation name)*", "",
              _table(["agent", "n", "p50 s", "p95 s"], [[a, v["n"], v["p50"], v["p95"]] for a, v in lat.items()]), ""]
    tools = ops.tool_failure_rate(spans)
    lines += ["## Tool calls and failures *(Langfuse: Observations filtered by type = tool, level = ERROR)*", "",
              _table(["tool", "calls", "failed", "rate"], [[t, v["calls"], v["failed"], f"{v['rate']:.0%}"] for t, v in tools.items()]), ""]

    if book and book.rows:
        names: dict[str, list[float]] = defaultdict(list)
        for row in book.rows:
            names[row["name"]].append(row["value"])
        lines += ["## Scores *(Langfuse: Scores → Analytics)*", "",
                  _table(["score", "n", "mean"], [[n, len(v), f"{sum(v) / len(v):.3f}"] for n, v in sorted(names.items())]), ""]

    guard = [s for s in spans if s.name.startswith("guardrail ")]
    if guard:
        counts: dict[str, int] = defaultdict(int)
        for s in guard:
            counts[s.name] += 1
        lines += ["## Guardrail interventions *(Langfuse: Observations, type = guardrail)*", "",
                  _table(["decision", "count"], sorted(counts.items(), key=lambda kv: -kv[1])), ""]

    hits = [r for r in records if r["usecase"] == "service-desk-copilot" and not r["attack"]]
    if any(r["cache_hit"] for r in hits):
        lines += ["## Answer cache *(Langfuse: Observations named 'cache lookup')*", "",
                  f"hits {sum(r['cache_hit'] for r in hits)} of {len(hits)} routine desk runs; saved about "
                  f"${sum(r['saved_usd'] for r in hits):.4f}; answers from the cache that were wrong: "
                  f"{sum(r['cache_hit'] and not r['answer_ok'] for r in hits)}", ""]
    worst = sorted(records, key=lambda r: -r["cost_usd"])[:5]
    lines += ["## Five most expensive traces *(Langfuse: Traces, sorted by cost)*", "",
              _table(["trace", "use case", "ticket", "calls", "cost", "seconds"],
                     [[r["trace_id"][:10], r["usecase"], r["ticket"], r["llm_calls"], f"${r['cost_usd']:.4f}", r["seconds"]] for r in worst]), ""]
    return "\n".join(lines)
