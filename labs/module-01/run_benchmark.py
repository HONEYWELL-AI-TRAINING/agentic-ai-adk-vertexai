"""Run the Module 1 benchmark from the terminal (the same harness as Lab 03).

Usage, from labs/module-01 with the course venv active:

    python run_benchmark.py                                   # your agent, label "baseline"
    python run_benchmark.py --label v1 --compare outputs/m01_baseline.jsonl
    python run_benchmark.py --solution                        # the reference v1 in solutions/

Results go to outputs/m01_<label>.jsonl (git-ignored). The exit code is 1 when a
--compare run finds a regression, which is how Module 13 turns this into a CI gate.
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the 15-question Service Desk benchmark.")
    parser.add_argument("--label", default="baseline", help="names the output file outputs/m01_<label>.jsonl")
    parser.add_argument("--compare", type=Path, help="an earlier results file to compare against")
    parser.add_argument("--solution", action="store_true", help="run the reference v1 in solutions/")
    parser.add_argument("--max-llm-calls", type=int, default=8)
    args = parser.parse_args()

    load_dotenv(find_dotenv(usecwd=True))
    from lab_env import cloud_problems

    model = os.getenv("AGENT_MODEL", "")
    if not model.startswith("offline-"):
        problems = cloud_problems()
        if problems:
            print("Cannot reach Gemini: " + "; ".join(problems))
            print("Fix the .env (see labs/setup/README.md) or run offline: AGENT_MODEL=offline-stand-in python run_benchmark.py")
            return 2

    root = HERE / "solutions" if args.solution else HERE
    sys.path.insert(0, str(root))
    import harness
    from google.adk.runners import InMemoryRunner

    from service_desk_agent.agent import root_agent

    cases = harness.load_cases(HERE / "benchmark" / "m01_benchmark.jsonl")
    runner = InMemoryRunner(agent=root_agent, app_name="service_desk_bench")
    print(f"Running {len(cases)} cases on {os.environ['AGENT_MODEL']} ({'solutions/' if args.solution else 'your agent'})")
    results = asyncio.run(harness.run_benchmark(runner, cases, max_llm_calls=args.max_llm_calls))
    out = harness.write_results(results, root / "outputs" / f"m01_{args.label}.jsonl")
    harness.print_report(results)
    print(f"Wrote {out.relative_to(HERE)}")
    if args.compare:
        print(f"Compared with {args.compare}:")
        regressions = harness.print_changes(harness.read_results(args.compare), results)
        return 1 if regressions else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
