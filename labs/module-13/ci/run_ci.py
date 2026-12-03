#!/usr/bin/env python
"""The pipeline, runnable on a laptop: the same stages as ``agent-ci.yml``, in the same order, with the same exit code.

    python ci/run_ci.py --candidate prompts/diagnostics.v3-faster.txt      # stage 3 fails: exit 1
    python ci/run_ci.py --candidate prompts/diagnostics.v2-clearer.txt     # all stages pass: exit 0

Stages: 1 release record · 2 unit tests · 3 evaluation gate · 4 deploy plan (a dry run; the real deploy is a separate, approved job).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from release import deploy, gate, record, stage  # noqa: E402


def verdict(reasons: list[str]) -> tuple[int, list[str]]:
    """Exit code and the annotation lines a CI system shows: 0 and nothing, or 1 and one ``::error`` line per reason."""
    if not reasons:
        return 0, []
    return 1, [f"::error title=Evaluation gate::{r}" for r in reasons]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--margin", type=float, default=gate.MARGIN)
    ap.add_argument("--system", choices=["sim", "m09"], default="sim")
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args(argv)

    print("== 1/4 release record")
    rec = record.current_release(args.candidate)
    print(f"   release {rec['release_id']}: prompt {rec['prompts']['diagnostics']}, tools {rec['tools']}, golden {rec['golden']}")

    print("== 2/4 unit tests")
    if args.skip_tests:
        print("   skipped")
    else:
        tests = subprocess.run([sys.executable, str(HERE / "test_release.py")], capture_output=True, text=True)
        print("   " + (tests.stdout.strip().splitlines() or ["(no output)"])[-1])
        if tests.returncode:
            print(tests.stdout + tests.stderr)
            return 1

    print(f"== 3/4 evaluation gate (margin -{args.margin}, golden set, {gate.REPEATS} repeats per case)")
    result = gate.evaluate_candidate(args.candidate, margin=args.margin, kind=args.system)
    print(result.table)
    gate.write_report(result)
    code, annotations = verdict(result.reasons)
    if code:
        print("\n".join(annotations))
        print(f"BLOCKED: {args.candidate.name} may not be released. Full report: outputs/gate-report.md")
        return code
    print("   gate passed")

    print("== 4/4 deploy plan (dry run)")
    staged = stage.stage_team(Path(tempfile.mkdtemp()) / "staged")
    deploy.run(deploy.agent_engine_command(deploy.DeployConfig.from_env(), staged))
    print(f"SHIP: release {rec['release_id']} may be deployed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
