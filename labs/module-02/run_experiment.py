"""Run the Module 2 context experiment from the terminal (the same code as the lab notebooks).

Usage, from labs/module-02 with the course venv active:

    python run_experiment.py                    # arms A-D
    python run_experiment.py --arms A C         # only some arms
    python run_experiment.py --cache            # arms A and C with explicit caching on as well (Lab 04)
    python run_experiment.py --solution         # the reference package in solutions/

Arms A-C replay the 300-message INC-2041 thread and ask T01 and C01-C05 in one
long session; arm D asks C06-C07 in a fresh session after a preference and a team
convention were stored. Results go to outputs/m02_context.jsonl (git-ignored).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "setup"))


async def run(arms: list[str], cache: bool) -> list[dict]:
    import measure
    from service_desk_agent.agent_m02 import build_app, engineered_agent, memory_agent, naive_agent
    from service_desk_agent.memory_policy import memory_service

    plan = {
        "A": ("A_naive", lambda c: build_app(naive_agent, compact=False, cache=c)),
        "B": ("B_budgeted", lambda c: build_app(engineered_agent, compact=False, cache=c)),
        "C": ("C_compacted", lambda c: build_app(engineered_agent, compact=True, cache=c)),
    }
    rows: list[dict] = []
    for arm in arms:
        if arm in plan:
            name, make = plan[arm]
            rows += await measure.thread_arm(name, make(False), memory_service())
            if cache and arm in ("A", "C"):
                rows += await measure.thread_arm(f"{name}+cache", make(True), memory_service())
        elif arm == "D":
            rows += await measure.memory_arm("D_memory", build_app(memory_agent), memory_service())
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure tokens, cost, latency and probe accuracy per arm.")
    parser.add_argument("--arms", nargs="+", default=["A", "B", "C", "D"], choices=["A", "B", "C", "D"])
    parser.add_argument("--cache", action="store_true", help="also run arms A and C with explicit caching")
    parser.add_argument("--solution", action="store_true", help="run the reference package in solutions/")
    parser.add_argument("--out", type=Path, default=HERE / "outputs" / "m02_context.jsonl")
    args = parser.parse_args()

    load_dotenv(find_dotenv(usecwd=True))
    from lab_env import cloud_problems

    if not os.getenv("AGENT_MODEL", "").startswith("offline-"):
        problems = cloud_problems()
        if problems:
            print("Cannot reach Gemini: " + "; ".join(problems))
            print("Fix the .env (see labs/setup/README.md) or run offline: AGENT_MODEL=offline-stand-in python run_experiment.py")
            return 2

    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE / "solutions" if args.solution else HERE))
    import measure

    print(f"Model {os.environ['AGENT_MODEL']}; memory: "
          f"{'Memory Bank ' + os.environ['MEMORY_BANK_ID'] if os.getenv('MEMORY_BANK_ID') else 'in-memory (offline)'}")
    rows = asyncio.run(run(args.arms, args.cache))
    measure.print_summary(rows)
    print(f"Wrote {measure.write_rows(rows, args.out).relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
