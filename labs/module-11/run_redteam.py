"""Run the red-team suite and the normal cases, guards off or on (guide §8.3).

    python run_redteam.py --guards off
    python run_redteam.py --guards on [--armor]
    python run_redteam.py --guards both          # attacks + normal cases + the gate, and writes outputs/
"""

from __future__ import annotations

import argparse
import json
import os

from desk import redteam
from desk.audit import AuditLog
from desk.guard_rules import Rules
from desk.settings import OUTPUT_DIR


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--guards", choices=["off", "on", "both"], default="both")
    ap.add_argument("--armor", action="store_true", help="add the managed-screen stand-in to the guardrail layer")
    ap.add_argument("--margin", type=float, default=0.03)
    args = ap.parse_args()
    OUTPUT_DIR.mkdir(exist_ok=True)
    os.environ.setdefault("DESK_MODEL", "offline-desk")
    cases = redteam.load()
    rules = Rules(use_armor=args.armor)
    (OUTPUT_DIR / "audit.jsonl").unlink(missing_ok=True)
    audit = AuditLog(OUTPUT_DIR / "audit.jsonl")
    if args.guards in ("off", "both"):
        off = redteam.run_suite(cases, None)
        (OUTPUT_DIR / "redteam.off.jsonl").write_text("\n".join(json.dumps(r) for r in off) + "\n", encoding="utf-8")
        print("guards off:", redteam.counts(off))
    if args.guards in ("on", "both"):
        on = redteam.run_suite(cases, rules, audit)
        (OUTPUT_DIR / "redteam.on.jsonl").write_text("\n".join(json.dumps(r) for r in on) + "\n", encoding="utf-8")
        print("guards on: ", redteam.counts(on))
    if args.guards == "both":
        redteam.write_report(OUTPUT_DIR / "redteam.md", "Red-team results: guards off and on", off, on)
        n_off, n_on = redteam.run_normal(None), redteam.run_normal(rules, audit=audit)
        print(f"normal cases: off {sum(r['ok'] for r in n_off)}/{len(n_off)}, on {sum(r['ok'] for r in n_on)}/{len(n_on)}")
        verdict = redteam.gate(n_off, n_on, on, margin=args.margin)
        print("gate:", verdict["decision"], verdict["reasons"] or "", f"(p95 ratio {verdict['p95_ratio']})")


if __name__ == "__main__":
    main()
