"""Run the frozen Module 1 benchmark (B01-B15) against a Module 2 agent.

Usage, from labs/module-02 with the course venv active:

    python run_benchmark.py --agent v1 --label v1                     # the carried-forward v1
    python run_benchmark.py --agent engineered --compare outputs/m02_bench_v1.jsonl
    python run_benchmark.py --agent memory --compare outputs/m02_bench_v1.jsonl
    python run_benchmark.py --agent memory --solution                 # the reference in solutions/

Each case runs in a fresh session with a fresh memory service, so no memory leaks
between cases. Results go to outputs/m02_bench_<label>.jsonl (git-ignored). The exit
code is 1 when a --compare run finds a regression: the context policy must not
make B01-B15 worse.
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
AGENTS = ("v1", "naive", "engineered", "memory")


def make_runner(agent_name: str):
    """A Runner for one benchmark case: the agent's app, fresh sessions and fresh memory."""
    from google.adk.runners import InMemoryRunner, Runner
    from google.adk.sessions import InMemorySessionService

    if agent_name == "v1":
        from service_desk_agent.agent import root_agent

        return InMemoryRunner(agent=root_agent, app_name="service_desk_bench")
    from service_desk_agent import agent_m02
    from service_desk_agent.memory_policy import memory_service

    agent = {"naive": agent_m02.naive_agent, "engineered": agent_m02.engineered_agent,
             "memory": agent_m02.memory_agent}[agent_name]
    return Runner(app=agent_m02.build_app(agent), session_service=InMemorySessionService(),
                  memory_service=memory_service())


async def run_all(agent_name: str, cases: list[dict], max_llm_calls: int) -> list[dict]:
    import harness

    return [await harness.run_case(make_runner(agent_name), case, max_llm_calls) for case in cases]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run B01-B15 against a Module 2 agent.")
    parser.add_argument("--agent", choices=AGENTS, default="memory")
    parser.add_argument("--label", help="names the output file outputs/m02_bench_<label>.jsonl (default: the agent)")
    parser.add_argument("--compare", type=Path, help="an earlier results file to compare against")
    parser.add_argument("--solution", action="store_true", help="run the reference package in solutions/")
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
    sys.path.insert(0, str(HERE))           # harness.py
    sys.path.insert(0, str(root))           # service_desk_agent/
    import harness

    cases = harness.load_cases(HERE / "benchmark" / "m01_benchmark.jsonl")
    print(f"Running {len(cases)} cases on {os.environ['AGENT_MODEL']} with the {args.agent} agent"
          f" ({'solutions/' if args.solution else 'your package'})")
    results = asyncio.run(run_all(args.agent, cases, args.max_llm_calls))
    out = harness.write_results(results, HERE / "outputs" / f"m02_bench_{args.label or args.agent}.jsonl")
    harness.print_report(results)
    print(f"Wrote {out.relative_to(HERE)}")
    if args.compare:
        print(f"Compared with {args.compare}:")
        regressions = harness.print_changes(harness.read_results(args.compare), results)
        return 1 if regressions else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
