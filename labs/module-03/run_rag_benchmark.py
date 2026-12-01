"""Plain RAG against agentic RAG on the use case's five questions, Q01-Q05 (Module 3 guide §8.1-§8.2).

Usage, from labs/module-03 with the course venv active:

    python run_rag_benchmark.py                    # both modes, your package
    python run_rag_benchmark.py --mode plain       # the chain only
    python run_rag_benchmark.py --solution         # the reference package in solutions/

Results go to outputs/m03_rag_<mode>.jsonl (git-ignored). A question counts as correct
when the answer mentions the expected IDs, the agent called the tools the question needs
(and none for Q05), and the citations passed the self-check.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


async def run(modes: list[str]) -> dict[str, list[dict]]:
    import rag_eval

    cases = rag_eval.load_jsonl("rag_questions.jsonl")
    results: dict[str, list[dict]] = {}
    for mode in modes:
        rows = []
        for case in cases:
            rows.append(await (rag_eval.run_plain(case) if mode == "plain" else rag_eval.run_agentic(case)))
        results[mode] = rows
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Q01-Q05: plain RAG vs agentic RAG.")
    parser.add_argument("--mode", choices=("plain", "agentic", "both"), default="both")
    parser.add_argument("--solution", action="store_true", help="run the reference package in solutions/")
    args = parser.parse_args()

    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE / "solutions" if args.solution else HERE))
    import rag_eval

    model = rag_eval.setup_cli()
    modes = ["plain", "agentic"] if args.mode == "both" else [args.mode]
    print(f"Q01-Q05 on {model} ({'solutions/' if args.solution else 'your package'})")
    results = asyncio.run(run(modes))
    for mode, rows in results.items():
        print(f"\n--- {mode} ---")
        rag_eval.print_rows(rows)
        out = rag_eval.write_rows(rows, HERE / "outputs" / f"m03_rag_{mode}.jsonl")
        print(f"{mode}: {rag_eval.summarise(rows)}  -> {out.relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
