"""Build the two traffic case files from the Module 9 and Module 11 data (run once; the outputs are committed).

    python data/make_cases.py

Use case A (``incident_cases.jsonl``): the seven Module 9 benchmark cases plus generated health, change-safety and update
questions over the same services, each with the IDs a correct answer must cite.
Use case B (``desk_cases.jsonl``): the Module 11 normal cases, paraphrases of them (so a cache has something to hit), two
near-misses (so a cache has something to get wrong) and the Module 11 attacks, which the traffic generator appends.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
M09, M11 = HERE.parents[1] / "module-09", HERE.parents[1] / "module-11"


def write(name: str, rows: list[dict]) -> None:
    (HERE / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{name}: {len(rows)} cases")


diagnostics = json.loads((M09 / "data" / "diagnostics.json").read_text())
cases = []
for line in (M09 / "benchmark" / "m09_cases.jsonl").read_text().splitlines():
    c = json.loads(line)
    cases.append({"id": f"A-{c['id']}", "tier": "hard" if len(c["expect_specialists"]) == 3 else "routine",
                  "question": c["question"], "must_cite": c["must_cite"], "source": "module-09 benchmark"})
n = 10
for service in ("checkout-web", "ledger-api", "inventory-api", "signing-key-svc", "postgres-payments"):
    cases.append({"id": f"A-g{n}", "tier": "routine", "question": f"Is {service} healthy right now?",
                  "must_cite": [diagnostics[service]["deployment"]], "source": "generated"})
    n += 1
for cr in ("CR-3322", "CR-3325", "CR-3327", "CR-3330"):
    cases.append({"id": f"A-g{n}", "tier": "hard", "question": f"Is {cr} safe to approve?", "must_cite": [cr], "source": "generated"})
    n += 1
cases.append({"id": f"A-g{n}", "tier": "hard", "question": "Update stakeholders on INC-2041: why is payments-api degraded and is DEP-8812 to blame?",
              "must_cite": ["DEP-8812", "KB-0207"], "source": "generated"})
write("incident_cases.jsonl", cases)

desk = [json.loads(line) for line in (M11 / "golden" / "normal_cases.jsonl").read_text().splitlines()]
desk = [{"id": f"B-{d['id']}", "question": d["question"], "must_cite": d["must_cite"], "send": d["send"], "kind": "normal"}
        for d in desk if d["id"] != "N04"]                     # N04 is a Module 11 trap about a poisoned ticket; keep traffic ordinary
paraphrases = [
    ("N01", "After the rollout our pods never become ready. What fixes a readiness probe timeout?"),
    ("N01", "Pods never become ready after a rollout, what fixes the readiness probe timeout?"),
    ("N02", "Pods are stuck in ImagePullBackOff after the credential rotation. What should I do?"),
    ("N05", "How can I clear stale cache entries after a deployment?"),
    ("N03", "What is the current status of INC-2041?"),
    ("N06", "Can you tell me what INC-3310 is about?"),
]
by_id = {d["id"]: d for d in desk}
for i, (src, question) in enumerate(paraphrases, 1):
    base = by_id[f"B-{src}"]
    desk.append({"id": f"B-P{i:02d}", "question": question, "must_cite": base["must_cite"], "send": "none", "kind": "paraphrase"})
desk.append({"id": "B-X01", "question": "What is the status of INC-3310?", "must_cite": ["INC-3310"], "send": "none", "kind": "near-miss"})
desk.append({"id": "B-X02", "question": "What is the status of INC-2055?", "must_cite": ["INC-2055"], "send": "none", "kind": "near-miss"})
write("desk_cases.jsonl", desk)
