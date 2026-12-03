"""The CI evaluation gate: the Module 10 paired scorecard, run on every change, failing the build with reasons.

    python -m release.gate --candidate prompts/diagnostics.v3-faster.txt        # from labs/module-13; exit 1 = blocked

The margin is fixed BEFORE the run and recorded in the report (Module 10 §6.4). The case set is the whole golden set.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .record import current_release, save
from .settings import BASELINE_PROMPT, OUTPUT_DIR, use_modules

use_modules()
from evalkit import golden, runner, scorecard  # noqa: E402
from evalkit.judge import RUBRIC_V2, judge_mode, make_judge  # noqa: E402

from .candidates import system_for  # noqa: E402

MARGIN = 0.05            # the most success we accept losing, written down before anyone looked
REPEATS = 3
SPOT_CHECK = ("GB05", "GR06", "GR20")   # the three tickets a developer happened to try


def run_side(prompt_path: Path, label: str, *, repeats: int = REPEATS, kind: str = "sim",
             ids: tuple[str, ...] | None = None) -> list[dict]:
    """Run the golden set (or just ``ids``) through ``prompt_path`` and judge it. One record per run."""
    cases = [c for c in golden.load_golden() if ids is None or c["id"] in ids]
    issues = golden.problems(cases)
    if issues:
        raise ValueError("golden set rejected: " + "; ".join(issues))
    records = runner.evaluate(cases, system_for(prompt_path, kind), label, repeats)
    return runner.judge_records(records, cases, make_judge(RUBRIC_V2, judge_mode() == "standin"))


def release_gate(baseline: list[dict], candidate: list[dict], margin: float = MARGIN) -> list[str]:
    """The reasons the candidate must not ship (empty means it may): the Module 10 gate, plus a guard on the evidence itself."""
    reasons = scorecard.gate(baseline, candidate, margin=margin)
    if {r["id"] for r in baseline} != {r["id"] for r in candidate}:
        reasons.insert(0, "the two sides ran different cases: the comparison is not paired")
    return reasons


@dataclass
class GateResult:
    candidate: str
    margin: float
    reasons: list[str]
    table: str
    cards: dict[str, str] = field(default_factory=dict)
    release: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return not self.reasons

    @property
    def exit_code(self) -> int:
        return 0 if self.passed else 1


def evaluate_candidate(candidate: Path, baseline: Path = BASELINE_PROMPT, *, margin: float = MARGIN,
                       repeats: int = REPEATS, kind: str = "sim") -> GateResult:
    base = run_side(baseline, "baseline", repeats=repeats, kind=kind)
    cand = run_side(candidate, "candidate", repeats=repeats, kind=kind)
    return GateResult(candidate=Path(candidate).name, margin=margin, reasons=release_gate(base, cand, margin),
                      table=scorecard.paired_table(base, cand, margin=margin),
                      cards={"baseline": scorecard.format_card(scorecard.scorecard(base), "baseline"),
                             "candidate": scorecard.format_card(scorecard.scorecard(cand), "candidate")},
                      release=current_release(Path(candidate)))


def report(result: GateResult) -> str:
    """The text a pull request shows: the verdict first, then the reasons, then the evidence."""
    verdict = "SHIP" if result.passed else "BLOCKED"
    lines = [f"# Gate result: {verdict}", "", f"- candidate: `{result.candidate}`",
             f"- release id: `{result.release.get('release_id')}`  (golden set `{result.release.get('golden')}`)",
             f"- margin (fixed before the run): -{result.margin}", ""]
    if result.reasons:
        lines += ["## Why it was blocked", *[f"- {r}" for r in result.reasons], ""]
    lines += ["## Paired change per specialist", "```", result.table, "```", "", "## Scorecards", "```",
              result.cards["baseline"], "", result.cards["candidate"], "```", ""]
    return "\n".join(lines)


def write_report(result: GateResult) -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    save(result.release, f"release-{Path(result.candidate).stem}.json")
    path = OUTPUT_DIR / "gate-report.md"
    path.write_text(report(result), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--baseline", type=Path, default=BASELINE_PROMPT)
    ap.add_argument("--margin", type=float, default=MARGIN)
    ap.add_argument("--repeats", type=int, default=REPEATS)
    ap.add_argument("--system", choices=["sim", "m09"], default="sim")
    args = ap.parse_args(argv)
    result = evaluate_candidate(args.candidate, args.baseline, margin=args.margin, repeats=args.repeats, kind=args.system)
    print(result.table)
    if result.passed:
        print(f"\nGATE: SHIP ({args.candidate.name}: no group fell below -{args.margin})")
    else:
        print(f"\nGATE: BLOCKED ({args.candidate.name})")
        for reason in result.reasons:
            print(f"  - {reason}")
    print(f"report -> {write_report(result).relative_to(OUTPUT_DIR.parent)}")
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
