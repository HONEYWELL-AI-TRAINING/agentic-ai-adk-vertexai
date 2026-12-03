"""Instructor demo console for Module 12: four scenes, each a few minutes, each mapped to a lab.

    python demo.py trace      # one incident as a tree, with tokens, cost and the slowest tool      (Lab 01)
    python demo.py traffic    # a day of traffic over both use cases, then the dashboard            (Lab 02)
    python demo.py levers     # baseline vs two levers on the golden set, and the gate's verdicts   (Lab 03)
    python demo.py show       # all three, no prompts

Runs on the offline stand-ins by default and on Gemini when it is configured. With LANGFUSE_PUBLIC_KEY and
LANGFUSE_SECRET_KEY in .env every run is also a trace in Langfuse Cloud: keep that tab open next to the terminal.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]

from lab_env import configure  # noqa: E402

from observability import cost as costing  # noqa: E402
from observability import dashboard, faults, levers, opsmetrics, runs, traffic  # noqa: E402
from observability.scores import ScoreBook  # noqa: E402
from observability.settings import OUTPUT_DIR  # noqa: E402
from observability.telemetry import check_langfuse, init_telemetry  # noqa: E402


def banner(text: str) -> None:
    print(f"\n{'=' * 100}\n{text}\n{'=' * 100}")


def tree_lines(spans) -> list[str]:
    by_parent: dict = {}
    for s in spans:
        by_parent.setdefault(s.parent.span_id if s.parent else None, []).append(s)
    out: list[str] = []

    def walk(parent, depth):
        for s in sorted(by_parent.get(parent, []), key=lambda s: s.start_time):
            a = s.attributes
            tokens = f"  {a['gen_ai.usage.input_tokens']:>5} in {a['gen_ai.usage.output_tokens']:>4} out  ${costing.span_cost(s):.5f}" \
                if a.get("gen_ai.operation.name") == "generate_content" else ""
            out.append(f"{'  ' * depth}{s.name:<{46 - 2 * depth}}{(s.end_time - s.start_time) / 1e6:>6.0f} ms{tokens}")
            walk(s.context.span_id, depth + 1)

    walk(None, 0)
    return out


async def scene_trace(tel) -> None:
    banner("Scene 1 - one incident, as a tree (Lab 01)")
    faults.install(faults.FaultPlan(fail_rate={}, slow_rate={}))
    case = next(c for c in traffic.incident_cases() if c["id"] == "A-c1")
    rec = await runs.run_incident(case, tel, levers.BASELINE, user="eng-104")
    print("\n".join(tree_lines(tel.store.spans(rec.trace_id))))
    print(f"\ntrace {rec.trace_id} | {rec.llm_calls} model calls | {rec.tokens_in} in / {rec.tokens_out} out | ${rec.cost_usd:.4f} | {rec.seconds:.1f} s")
    print("Open it in Langfuse: Tracing > Traces, paste the trace id.")


async def scene_traffic(tel, book) -> list[dict]:
    banner("Scene 2 - a day of traffic, two use cases (Lab 02)")
    records = [r.as_dict() for r in await traffic.run_plan(traffic.make_plan(40, 60, seed=5), tel, levers.BASELINE, book=book)]
    print(dashboard.render(records, tel, book, title="Local dashboard (what Langfuse shows, as a table)"))
    return records


async def scene_levers(tel, book) -> None:
    banner("Scene 3 - two levers against the baseline, gated (Lab 03)")
    margin = {"max_resolved_drop": 0.05, "min_saving": 0.10}
    plan = traffic.golden_plan(2)
    results = {}
    for cfg in (levers.BASELINE, levers.ROUTED, levers.ROUTED_CR, levers.CACHED):
        results[cfg.name] = [r.as_dict() for r in await traffic.run_plan(plan, tel, cfg, book=book)]
        print(f"  ran {cfg.name}")
    rate = lambda rs: sum(r["resolved"] for r in rs) / len(rs)  # noqa: E731
    cpr = lambda rs: sum(r["cost_usd"] for r in rs) / max(1, sum(r["resolved"] for r in rs))  # noqa: E731
    print(f"\nmargin: resolved may drop {margin['max_resolved_drop']:.0%}, saving per resolved ticket must be {margin['min_saving']:.0%}\n")
    print(f"{'lever':<22}{'targets':<22}{'resolved':>9}{'$/resolved':>12}{'saving':>8}  verdict")
    for name, usecase in (("routed-diagnostics", "incident-team"), ("routed-change-risk", "incident-team"), ("cached", "service-desk-copilot")):
        pick = lambda rs: [r for r in rs if r["usecase"] == usecase]  # noqa: E731
        b, c = pick(results["baseline"]), pick(results[name])
        saving = 1 - cpr(c) / cpr(b)
        ok = rate(b) - rate(c) <= margin["max_resolved_drop"] and saving >= margin["min_saving"]
        print(f"{name:<22}{usecase:<22}{rate(c):>9.0%}{cpr(c):>12.5f}{saving:>8.0%}  {'keep' if ok else 'REVERT'}")


async def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "show"
    configure(HERE)
    tel = init_telemetry()
    print("Telemetry:", tel.describe(), "|", check_langfuse()[1])
    book = ScoreBook(send_to_langfuse=tel.langfuse)
    if command in ("trace", "show"):
        await scene_trace(tel)
    if command in ("traffic", "show"):
        records = await scene_traffic(tel, book)
        OUTPUT_DIR.mkdir(exist_ok=True)
        (OUTPUT_DIR / "demo_runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    if command in ("levers", "show"):
        await scene_levers(tel, book)
    if command not in ("trace", "traffic", "levers", "show"):
        sys.exit(__doc__)
    tel.flush()
    print(f"\nscores: {len(book.rows)} kept, {book.push()} sent to Langfuse")


if __name__ == "__main__":
    asyncio.run(main())
