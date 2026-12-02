"""The per-specialist scorecard and the regression gate (guide §6.4)."""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

from .stats import paired_bootstrap, percentile, wilson

# A record is one run of one case: {"id", "repeat", "specialist", "tier", "success", "trajectory", "routing",
#                                   "latency_s", "cost_usd", ...}


def read(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write(path: str | Path, records: list[dict]) -> None:
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def per_case(records: list[dict]) -> dict[str, dict]:
    """Collapse repeats: one row per case id holding the mean of each metric (a pass-rate per case, guide §4.5)."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        groups[r["id"]].append(r)
    keys = ("success", "trajectory", "routing", "latency_s", "cost_usd")
    return {i: {**rows[0], **{k: statistics.mean(r[k] for r in rows) for k in keys}, "runs": len(rows)}
            for i, rows in groups.items()}


def scorecard(records: list[dict], by: str = "specialist") -> dict[str, dict]:
    """Rows per group (``by``) plus ``ALL``. Intervals are over cases, so repeats do not inflate the sample."""
    cases = per_case(records)
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in cases.values():
        groups[row[by]].append(row)
        groups["ALL"].append(row)
    card = {}
    for name, rows in groups.items():
        k, n = sum(r["success"] for r in rows), len(rows)
        card[name] = {"n": n, "success": k / n, "ci": wilson(k, n),
                      "trajectory": statistics.mean(r["trajectory"] for r in rows),
                      "routing": statistics.mean(r["routing"] for r in rows),
                      "p50_s": percentile([r["latency_s"] for r in rows], 0.5),
                      "p95_s": percentile([r["latency_s"] for r in rows], 0.95),
                      "cost_per_1k": 1000 * statistics.mean(r["cost_usd"] for r in rows)}
    return card


def gate(baseline: list[dict], candidate: list[dict], margin: float = 0.05, max_p95_ratio: float = 1.25,
         by: str = "specialist") -> list[str]:
    """Return the reasons the candidate must NOT ship; an empty list means it may.

    Non-inferiority: for ALL and for each group, the 95% lower bound of the paired change in success must stay
    above ``-margin``. Choose the margin BEFORE you look at the result and write it in the ticket.
    """
    base, cand = per_case(baseline), per_case(candidate)
    ids = sorted(base.keys() & cand.keys())
    problems = []
    if len(ids) != len(base) or len(ids) != len(cand):
        problems.append(f"case sets differ: {len(base)} baseline, {len(cand)} candidate, {len(ids)} shared")
    scopes = {"ALL": ids} | {g: [i for i in ids if base[i][by] == g] for g in sorted({base[i][by] for i in ids})}
    for scope, subset in scopes.items():
        delta, low, _ = paired_bootstrap([base[i]["success"] for i in subset], [cand[i]["success"] for i in subset])
        if low < -margin:
            problems.append(f"{scope}: success {delta:+.3f} (95% lower bound {low:+.3f} < -{margin})")
    p95 = lambda rows: percentile([r["latency_s"] for r in rows], 0.95)  # noqa: E731
    if p95([cand[i] for i in ids]) > max_p95_ratio * p95([base[i] for i in ids]):
        problems.append(f"p95 latency above {max_p95_ratio}x baseline")
    return problems


def format_card(card: dict[str, dict], title: str = "") -> str:
    order = [k for k in card if k != "ALL"] + ["ALL"]
    lines = [f"{'group':<13}{'n':>3} {'success':>8} {'95% CI':>12} {'traj':>5} {'route':>6} {'p50':>5} {'p95':>5} {'$/1k':>7}  {title}"]
    for name in order:
        r = card[name]
        lines.append(f"{name:<13}{r['n']:>3} {r['success']:>8.2f} {r['ci'][0]:>6.2f}-{r['ci'][1]:<5.2f} {r['trajectory']:>5.2f} "
                     f"{r['routing']:>6.2f} {r['p50_s']:>5.1f} {r['p95_s']:>5.1f} {r['cost_per_1k']:>7.2f}")
        title = ""
    return "\n".join(lines)


def print_card(card: dict[str, dict], title: str = "") -> None:
    print(format_card(card, title))


def paired_table(baseline: list[dict], candidate: list[dict], by: str = "specialist", margin: float = 0.05) -> str:
    """Per group: the paired change in success with its interval, and whether it clears the margin."""
    base, cand = per_case(baseline), per_case(candidate)
    ids = sorted(base.keys() & cand.keys())
    groups = ["ALL"] + sorted({base[i][by] for i in ids})
    lines = [f"{'group':<13}{'n':>3} {'Δ success':>10} {'95% interval':>17}  verdict (margin -{margin})"]
    for g in groups:
        subset = ids if g == "ALL" else [i for i in ids if base[i][by] == g]
        d, lo, hi = paired_bootstrap([base[i]["success"] for i in subset], [cand[i]["success"] for i in subset])
        lines.append(f"{g:<13}{len(subset):>3} {d:>+10.3f} {lo:>+8.3f}..{hi:<+7.3f}  {'HOLD' if lo < -margin else 'ok'}")
    return "\n".join(lines)
