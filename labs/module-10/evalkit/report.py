"""Render the baseline scorecard (guide §8.6) as Markdown: the artefact the Solution Build keeps."""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from . import scorecard as sc
from .golden import GOLDEN, MODULE_DIR, golden_hash, load_golden


def code_revision() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=MODULE_DIR, timeout=5)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def render_scorecard(baseline: list[dict], candidate: list[dict], meta: dict, problems: list[str],
                     recommendation: str, margin: float) -> str:
    """``meta`` keys: baseline_config, candidate_config, judge, calibration, repeats."""
    cases = load_golden()
    dev = sum(c["split"] == "dev" for c in cases)
    rows = [("Golden set", f"`{GOLDEN.name}` · hash `{golden_hash()}` · {len(cases)} cases ({dev} dev / {len(cases) - dev} holdout)"),
            ("Code revision", f"`{code_revision()}`"), ("Date", dt.date.today().isoformat()),
            ("Baseline configuration", meta["baseline_config"]), ("Candidate configuration", meta["candidate_config"]),
            ("Judge and rubric", meta["judge"]), ("Judge calibration", meta["calibration"]),
            ("Repeats per case", str(meta["repeats"])), ("Margin (chosen before the run)", f"-{margin}")]
    table = "\n".join(f"| {k} | {v} |" for k, v in rows)
    verdict = "**HOLD.** " + "; ".join(problems) if problems else "**May ship.** No scope breached the margin."
    return "\n".join([
        "# Scorecard: Diagnostics model swap", "", "| Item | Value |", "| ---- | ----- |", table, "",
        "## Baseline", "", "```text", sc.format_card(sc.scorecard(baseline), "baseline"), "```", "",
        "## Candidate", "", "```text", sc.format_card(sc.scorecard(candidate), "candidate"), "```", "",
        "## Paired change per specialist", "", "```text", sc.paired_table(baseline, candidate, margin=margin), "```", "",
        "## Gate", "", verdict, "", "## Recommendation", "", recommendation.strip(), ""])
