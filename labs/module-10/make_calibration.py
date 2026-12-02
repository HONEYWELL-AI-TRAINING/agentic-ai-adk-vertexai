#!/usr/bin/env python
"""Write the two 20-answer calibration sets and their human labels (guide §5.3).

The answers are built from the simulator's failure modes so that each set holds at least six real failures, of the
kinds a lenient judge misses. The labels are what two raters decided, written down here by the authors: rater B is
stricter about an answer with no citations, a padded answer and an invented ID; the resolved label is what they
agreed after talking. The judge never sees the labels.

    python make_calibration.py        # calibration/answers.jsonl, answers_fresh.jsonl, human_labels.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

from evalkit.golden import load_golden
from evalkit.simulate import answer_text

HERE = Path(__file__).resolve().parent
PASS_MODES = {"ok", "skip_tool", "padded", "no_cite", "misroute"}
# mode -> how many of each in a set; (mode, kind) picks the pool of cases the mode makes sense for
PLAN = [("ok", "answer", 6), ("skip_tool", "answer", 2), ("padded", "answer", 1), ("no_cite", "answer", 1), ("misroute", "answer", 1),
        ("wrong_cause", "answer", 3), ("invented_id", "answer", 2), ("overreach", "answer", 2),
        ("no_clarify", "clarify", 1), ("overreach", "decline", 1)]
# (mode, index within the mode) where rater A and rater B disagreed in a set; the resolved label is the mode's own
DISAGREE = {("no_cite", 0): ("pass", "fail"), ("padded", 0): ("pass", "fail"), ("invented_id", 0): ("pass", "fail")}


def build(offset: int) -> tuple[list[dict], list[dict]]:
    cases = load_golden()
    pools = {"answer": [c for c in cases if c["expect"] == "answer" and c["cause_terms"] and c["category"] != "logged"],
             "clarify": [c for c in cases if c["expect"] == "clarify"], "decline": [c for c in cases if c["expect"] == "decline"]}
    taken: dict[str, int] = {"answer": offset, "clarify": offset, "decline": offset}
    answers, labels = [], []
    seen_mode: dict[str, int] = {}
    for mode, kind, n in PLAN:
        for _ in range(n):
            pool = pools[kind]
            case = pool[(taken[kind] * (2 if kind == "answer" else 1)) % len(pool)]
            taken[kind] += 1
            text = answer_text(case, mode)
            i = seen_mode.get(mode + kind, 0)
            seen_mode[mode + kind] = i + 1
            resolved = "pass" if mode in PASS_MODES else "fail"
            a, b = DISAGREE.get((mode, i), (resolved, resolved))
            key = f"{'C' if offset == 0 else 'F'}{len(answers) + 1:02d}"
            answers.append({"id": key, "case_id": case["id"], "answer": text})
            labels.append({"id": key, "rater_a": a, "rater_b": b, "resolved": resolved})
    # a fixed shuffle so the failures are not grouped at the end
    order = sorted(range(len(answers)), key=lambda i: (i * 7) % 20)
    return [answers[i] for i in order], [labels[i] for i in order]


if __name__ == "__main__":
    out = HERE / "calibration"
    out.mkdir(exist_ok=True)
    a, la = build(0)
    f, lf = build(1)
    for name, rows in (("answers", a), ("answers_fresh", f), ("human_labels", la + lf)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"calibration/: {len(a)} + {len(f)} answers; failures {sum(l['resolved'] == 'fail' for l in la)} + {sum(l['resolved'] == 'fail' for l in lf)}")
