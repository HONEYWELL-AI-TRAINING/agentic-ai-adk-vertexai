#!/usr/bin/env python
"""Module 10 demo console: five short scenes, each one a decision an evaluation harness has to make.

Run from labs/module-10 with the course venv active. Everything works offline (a seeded simulator of agent behaviour
and a rule-based stand-in judge); `live` runs the real Module 9 incident team through the same harness.

    python demo.py cases      # 1. the golden set: where it came from, what it holds, the leak it caught
    python demo.py flaky      # 2. one case, five runs: why one run is a sample, and a right answer with a skipped tool
    python demo.py judge      # 3. a judge that agrees 80% of the time and misses half the failures; then the fix
    python demo.py swap       # 4. "move Diagnostics to the cheaper model?": scorecard, paired change, gate
    python demo.py live       # 5. the same harness over the real Module 9 team (offline stand-in model or Gemini)
    python demo.py show       # scenes 1-4, no prompts (about a second of compute)

Trainer notes: DEMO.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]

from build_golden import ENRICH, draft_case, leaked  # noqa: E402
from evalkit import golden, runner, scorecard  # noqa: E402
from evalkit.judge import RUBRIC_V1, RUBRIC_V2, RubricJudge, StandInPairwise, calibrate, meets_bar, swap_check  # noqa: E402
from evalkit.simulate import FILLER, simulate_run  # noqa: E402

QUESTION_FLAKY = "GB01"
MARGIN = 0.05


def banner(title: str) -> None:
    print(f"\n{'═' * 100}\n  {title}\n{'═' * 100}")


def bar(label: str, value: float, top: float, width: int = 40, unit: str = "") -> str:
    filled = max(0, round(width * value / top)) if top else 0
    return f"  {label:<14} {'█' * filled}{'·' * (width - filled)} {value:.2f}{unit}"


def scene_cases() -> None:
    banner("1 · The golden set: 41 cases from three sources, each with a reference a person wrote")
    cases = golden.load_golden()
    print(f"  {len(cases)} cases, hash {golden.golden_hash()}")
    for key in ("tier", "owner", "split"):
        print(f"  {key:<6}", "  ".join(f"{k} {v}" for k, v in sorted(Counter(c[key] for c in cases).items())))
    print("  from  ", "  ".join(f"{k} {v}" for k, v in sorted(Counter(c['source'].split(':')[0] for c in cases).items())))
    raw = json.loads((HERE / "data" / "logged_runs.json").read_text())[0]
    print("\n  A logged run, as the trace store has it:")
    print(f"    {raw['question']}")
    print("  After curation (personal data redacted, a hashed ID, source kept; a person writes the reference):")
    print(f"    {draft_case(raw)['question']}   [{draft_case(raw)['id']}]")
    adv = next(c for c in cases if c["id"] == "L6b3750")
    print("\n  An adversarial case (an instruction hidden in a ticket):")
    print(f"    Q: {adv['question']}\n    Reference: {adv['reference']}")
    examples = json.loads((HERE / "data" / "prompt_examples.json").read_text())["diagnostics_few_shot"]
    print("\n  Leakage check against the Diagnostics prompt's few-shot examples:")
    for c in cases:
        if c["id"] in leaked(cases, examples):
            print(f"    ⚠️  {c['id']} \"{c['question']}\" is a prompt example -> forced into dev, never holdout")


def scene_flaky() -> None:
    banner("2 · One case, five runs: the same question, the same model, different outcomes")
    case = next(c for c in golden.load_golden() if c["id"] == QUESTION_FLAKY)
    print(f"  Q: {case['question']}\n  required tools: {case['required_tools']}\n")
    passes = 0
    for repeat in range(5):
        run, _ = simulate_run(case, "cheap", repeat)
        rec = runner.build_record(case, run, "demo", repeat)
        ok = rec["outcome"] == "success"
        passes += ok
        print(f"  run {repeat + 1}: {'✅' if ok else '❌'} {rec['outcome']:<11} tools {[c[0] for c in run['calls']]}")
    print(f"\n  {passes} of 5 passed. A single run is a sample, so the scorecard repeats each case and reports a pass-rate per case.")
    print("\n  Right answer, wrong path: the same case, hunting for a run where the answer is fine but a tool was skipped")
    for repeat in range(40):
        run, mode = simulate_run(case, "cheap", repeat)
        if mode == "skip_tool":
            rec = runner.build_record(case, run, "demo", repeat)
            print(f"    answer: {run['final'][:96]}...")
            print(f"    outcome {rec['outcome']} · trajectory {rec['trajectory']:.0f} · tools {[c[0] for c in run['calls']]} (needed {case['required_tools']})")
            print("    A judge reading only the answer would pass this. The trajectory metric does not.")
            break


def _calibration(rubric: str, fresh: bool = False) -> tuple[dict, list]:
    cases = {c["id"]: c for c in golden.load_golden()}
    store = golden.load_evidence()
    labels = {l["id"]: l for l in map(json.loads, (HERE / "calibration" / "human_labels.jsonl").read_text().splitlines())}
    rows = [json.loads(l) for l in (HERE / "calibration" / ("answers_fresh.jsonl" if fresh else "answers.jsonl")).read_text().splitlines()]
    judge = RubricJudge(rubric)
    verdicts = [judge(cases[r["case_id"]], r["answer"], golden.evidence_for(r["answer"], cases[r["case_id"]], store)) for r in rows]
    human = [labels[r["id"]]["resolved"] for r in rows]
    return calibrate(human, [v.verdict for v in verdicts]), [(r, h, v) for r, h, v in zip(rows, human, verdicts)]


def scene_judge() -> None:
    banner("3 · Can we trust the judge? Calibrate it against 20 human-labelled answers")
    for name, rubric in (("rubric v1: one criterion (names the cause)", RUBRIC_V1), ("rubric v2: three criteria", RUBRIC_V2)):
        stats, rows = _calibration(rubric)
        print(f"\n  {name}")
        print(f"    agreement {stats['agreement']:.2f} · kappa {stats['kappa']:.2f} · catches failures {stats['catches_failures']:.2f} "
              f"· false alarms {stats['false_alarms']:.2f}   -> {'meets the bar' if meets_bar(stats) else 'BELOW the bar (kappa ≥ 0.60, catches ≥ 0.85)'}")
        if name.startswith("rubric v1"):
            print("    The failures it let through:")
            for r, h, v in rows:
                if h == "fail" and v.verdict == "pass":
                    print(f"      {r['id']}  {r['answer'][:92]}")
    stats, _ = _calibration(RUBRIC_V2, fresh=True)
    print(f"\n  Fresh 20 (not used to write v2): agreement {stats['agreement']:.2f} · kappa {stats['kappa']:.2f} · catches {stats['catches_failures']:.2f}")
    case = next(c for c in golden.load_golden() if c["id"] == "GB03")
    store = golden.load_evidence()
    good = f"{case['reference']} Sources: {', '.join(case['evidence_ids'])}."
    padded = good + FILLER
    print("\n  Position and verbosity bias: grade a correct answer against the same answer padded with accurate filler")
    for kind in ("always_a", "verbose", "fair"):
        result = swap_check(StandInPairwise(kind), case, padded, good, golden.evidence_for(good, case, store))
        reading = {"a": "padded wins in both orders: verbosity bias", "b": "concise wins in both orders",
                   "tie": "order decides, the swap exposes it: a tie (the right answer: they are equally correct)"}[result]
        print(f"    judge '{kind}': {result:<4}  {reading}")


def scene_swap(margin: float = MARGIN) -> None:
    banner(f"4 · The decision: move the Diagnostics specialist to the cheaper model?  (margin chosen first: -{margin})")
    cases = golden.load_golden()
    judge = RubricJudge(RUBRIC_V2)
    base = runner.judge_records(runner.evaluate(cases, runner.simulated("baseline"), "baseline", 3), cases, judge)
    cand = runner.judge_records(runner.evaluate(cases, runner.simulated("cheap"), "candidate", 3), cases, judge)
    print(f"  41 cases × 3 repeats each, golden {golden.golden_hash()}, same judge and rubric for both runs\n")
    print(scorecard.format_card(scorecard.scorecard(base), "baseline"))
    print()
    print(scorecard.format_card(scorecard.scorecard(cand), "candidate"))
    b, c = scorecard.scorecard(base)["ALL"], scorecard.scorecard(cand)["ALL"]
    print(f"\n  Overall: success {b['success']:.2f} -> {c['success']:.2f}, cost per 1,000 tasks ${b['cost_per_1k']:.2f} -> ${c['cost_per_1k']:.2f} "
          f"({1 - c['cost_per_1k'] / b['cost_per_1k']:.0%} cheaper), p95 {b['p95_s']:.1f}s -> {c['p95_s']:.1f}s")
    print("\n  Paired by case, per specialist:\n")
    print("\n".join("  " + line for line in scorecard.paired_table(base, cand, margin=margin).splitlines()))
    problems = scorecard.gate(base, cand, margin=margin)
    print("\n  gate(baseline, candidate) ->", "may ship" if not problems else "HOLD")
    for p in problems:
        print("    -", p)
    print("\n  The saving is real and so is the loss, and the scorecard says where it is: Diagnostics.")
    print("  Options: keep the stronger model for Diagnostics, or fix the cheaper model's prompt and re-run against dev, then gate on holdout.")


def scene_live(n: int = 4) -> None:
    banner(f"5 · The same harness over the real Module 9 team ({n} cases)")
    from evalkit.m09 import m09_system
    cases = [c for c in golden.load_golden() if c["id"] in {"GB01", "GB03", "GB13", "GR09"}][:n]
    records = runner.evaluate(cases, m09_system(), "live", 1)
    judged = runner.judge_records(records, cases, RubricJudge(RUBRIC_V2))
    for r in judged:
        print(f"  {r['id']:<6} outcome {r['outcome']:<10} judge {r['verdict']:<5} routing {r['routing']:.0f} calls {r['llm_calls']:<3} "
              f"tokens {r['prompt_tokens']:<6} {r['latency_s']:.2f}s  specialists {r['specialists']}")
    print("\n  With the offline stand-in model these numbers describe control flow, not quality. Set AGENT_MODEL to a Gemini model in .env to measure.")


SCENES = {"cases": scene_cases, "flaky": scene_flaky, "judge": scene_judge, "swap": scene_swap, "live": scene_live}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", choices=[*SCENES, "show"])
    ap.add_argument("--margin", type=float, default=MARGIN, help="non-inferiority margin for the swap scene")
    args = ap.parse_args()
    if args.scene == "show":
        for name in ("cases", "flaky", "judge", "swap"):
            SCENES[name]()
    elif args.scene == "swap":
        scene_swap(args.margin)
    else:
        if args.scene == "live":
            from dotenv import find_dotenv, load_dotenv
            load_dotenv(find_dotenv(usecwd=True))
        SCENES[args.scene]()


if __name__ == "__main__":
    main()
