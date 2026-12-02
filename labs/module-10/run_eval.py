#!/usr/bin/env python
"""Run the golden set against a system and write one JSON line per run (guide §8.2).

    python run_eval.py --label baseline --repeats 3                        # seeded simulator, baseline profile
    python run_eval.py --label candidate --profile cheap --repeats 3       # the cheaper Diagnostics model
    python run_eval.py --label live --system m09 --split dev               # the real Module 9 team (offline stand-in or Gemini)

Writes outputs/<label>.jsonl (deterministic checks) and outputs/<label>.judged.jsonl (verdict and success).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]

from evalkit import golden, runner, scorecard  # noqa: E402
from evalkit.judge import RUBRIC_V2, judge_mode, make_judge  # noqa: E402

OUT = HERE / "outputs"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", required=True)
    ap.add_argument("--system", choices=["sim", "m09"], default="sim")
    ap.add_argument("--profile", choices=["baseline", "cheap"], default="baseline", help="simulator profile")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--split", choices=["dev", "holdout", "all"], default="all")
    ap.add_argument("--judge", choices=["standin", "gemini"], default=None,
                    help="standin (offline) or gemini (needs a key or ADC; JUDGE_MODEL from .env); default: LAB_JUDGE or standin")
    ap.add_argument("--no-judge", action="store_true")
    args = ap.parse_args()
    from dotenv import find_dotenv, load_dotenv
    load_dotenv(find_dotenv(usecwd=True))
    args.judge = args.judge or judge_mode()

    cases = golden.load_golden(split=None if args.split == "all" else args.split)
    issues = golden.problems(cases)
    if issues:
        sys.exit("golden set rejected:\n  " + "\n  ".join(issues))
    if args.system == "m09":
        from evalkit.m09 import m09_system
        system = m09_system()
    else:
        system = runner.simulated(args.profile)
    records = runner.evaluate(cases, system, args.label, args.repeats)
    OUT.mkdir(exist_ok=True)
    scorecard.write(OUT / f"{args.label}.jsonl", records)
    print(f"{len(records)} runs -> outputs/{args.label}.jsonl  (golden {golden.golden_hash()}, {len(cases)} cases x {args.repeats})")
    if not args.no_judge:
        judged = runner.judge_records(records, cases, make_judge(RUBRIC_V2, args.judge == "standin"))
        scorecard.write(OUT / f"{args.label}.judged.jsonl", judged)
        scorecard.print_card(scorecard.scorecard(judged), args.label)


if __name__ == "__main__":
    main()
