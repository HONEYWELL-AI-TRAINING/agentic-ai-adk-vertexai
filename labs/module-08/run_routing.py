#!/usr/bin/env python
"""Run the routing set through the generalist or the router and write outputs/ (Module 8 guide §6.3, §8.2).

    python run_routing.py --agent generalist          # Lab 01 Part 4: the baseline
    python run_routing.py --agent router              # Lab 03 Part 3: the split
    python run_routing.py --agent router --split dev --descriptions V2

Starts the mock API and the Service Desk MCP server itself, mints the three tokens in this process, and uses
the offline stand-in when Google Cloud is not set up (README, "Everyday commands").
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "setup"))


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", choices=["generalist", "router"], required=True)
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="all")
    parser.add_argument("--descriptions", default="DESCRIPTIONS", help="a dictionary in descriptions.py: V1, V2, V3 or DESCRIPTIONS")
    parser.add_argument("--only", nargs="*", help="case IDs, for a quick re-run")
    args = parser.parse_args()

    import rag_eval

    print("model:", rag_eval.setup_cli())
    import lab08

    lab08.setup(verbose=False)
    import measure_tools
    import routing_harness as rh
    from service_desk_agent import agent_m08, descriptions, specialists

    cases = rh.load_routing_cases(None if args.split == "all" else args.split)
    if args.only:
        cases = [c for c in cases if c["id"] in args.only]
    if args.agent == "generalist":
        root = agent_m08.build_generalist()
    else:
        root = agent_m08.build_router(specialists.build_specialists(getattr(descriptions, args.descriptions)))
    runner = lab08.make_runner(root)
    results = await rh.run_routing(runner, cases, kind=args.agent)
    path = rh.write_results(results, HERE / "outputs" / f"{args.agent}.jsonl")
    for r in results:
        mark = "✅" if r["outcome"] == "success" else "❌"
        print(f"{r['id']} {mark} {r['outcome']:<11} expected={r['expected'] or '-'} reached={r['delegated'] or '-'} "
              f"llm_calls={r['llm_calls']}")
    rh.print_scorecard({args.agent: rh.summarise(results)})
    print("definition characters in the parent's request:", await measure_tools.definition_chars(
        [*root.tools, *root.sub_agents] if args.agent == "router" else [t for t in root.tools if type(t).__name__ != "PreloadMemoryTool"]))
    print("results:", path.relative_to(HERE))
    await measure_tools.close_toolsets(root)


if __name__ == "__main__":
    asyncio.run(main())
