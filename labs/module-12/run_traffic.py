"""Send a day of realistic traffic through both use cases and print the local dashboard (also the instructor's pre-warm).

    python run_traffic.py                       # baseline only: 60 incident runs + 90 desk runs
    python run_traffic.py --variants all        # every variant: the data for Lab 03
    python run_traffic.py --quick               # 12 + 18 runs, for a smoke test

With LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY set, every run is also a trace in Langfuse Cloud, with scores attached.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]

from lab_env import configure  # noqa: E402  (the shared notebook helper: loads .env, falls back to the offline stand-ins)

from observability import dashboard, levers, traffic  # noqa: E402
from observability.scores import ScoreBook  # noqa: E402
from observability.settings import OUTPUT_DIR  # noqa: E402
from observability.telemetry import init_telemetry  # noqa: E402

VARIANTS = {c.name: c for c in (levers.BASELINE, levers.ROUTED, levers.ROUTED_CR, levers.CACHED, levers.CAPPED)}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variants", default="baseline", help="comma list of variant names (baseline, routed-diagnostics, routed-change-risk, cached, capped), or 'all'")
    parser.add_argument("--incidents", type=int, default=60)
    parser.add_argument("--desk", type=int, default=90)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--no-langfuse", action="store_true", help="keep spans local even when Langfuse keys are set")
    args = parser.parse_args()
    n_inc, n_desk = (12, 18) if args.quick else (args.incidents, args.desk)
    names = list(VARIANTS) if args.variants == "all" else args.variants.split(",")

    configure(HERE)
    tel = init_telemetry(langfuse=False if args.no_langfuse else None)
    print("Telemetry:", tel.describe())
    book = ScoreBook(send_to_langfuse=tel.langfuse)
    plan = traffic.make_plan(n_inc, n_desk)
    records = []
    for name in names:
        started = time.perf_counter()
        done = await traffic.run_plan(plan, tel, VARIANTS[name], book=book)
        records += [r.as_dict() for r in done]
        print(f"  {name:<9} {len(done)} runs in {time.perf_counter() - started:.0f} s")
    tel.flush()
    sent = book.push()
    if tel.langfuse:
        print(f"Langfuse: {len(book.rows)} scores, {sent} sent" + (f", problems: {sorted(set(book.errors))[:3]}" if book.errors else ""))
    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    report = dashboard.render(records, tel, book)
    (OUTPUT_DIR / "dashboard.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    asyncio.run(main())
