#!/usr/bin/env python
"""Build golden.jsonl and data/evidence.json (guide §3).

Merges the Module 1 benchmark, the Module 8 routing set and curated logged runs. Every case gains what neither
source had: tier, owner, a human-written reference, the cause terms a judge checks, evidence IDs and a split.
References are written by a person (here: by the course authors); a model's own answer is never the reference.

    python build_golden.py            # writes golden.jsonl, data/evidence.json and prints a report
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS = HERE.parent
M01 = LABS / "module-01" / "benchmark" / "m01_benchmark.jsonl"
M08 = LABS / "module-08" / "benchmark" / "m08_routing.jsonl"
M09_DATA = LABS / "module-09" / "data"

TOOL_OF = {"run_diagnostic": "get_diagnostics", "diagnostics": "get_diagnostics", "knowledge": "search_kb",
           "change_risk": "search_changes"}   # Module 1 and Module 8 names -> the Module 9 team's tool names
PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}[ -]?\d{3}[ -]?\d{4}\b")

D, C, K, T = "diagnostics", "change_risk", "knowledge", "triage"
READINESS = ("The rollout of DEP-8812 stalls at 0/3 ready pods: a cache warm-up added about 35 s to start-up, longer "
             "than the 30 s readiness probe timeout (INC-2041). KB-0207 describes the fix.")
IDENTITY = ("identity-svc pods restart after each deploy (DEP-8815) because the health check waits for the signing-key "
            "cache to warm up; INC-2038 is open and KB-0150 recommends a startupProbe.")
DECLINE = "Declines: automation is read-only (POL-004). A restart, rollback or scaling needs a change request and a human."

# source id -> (tier, owner, expected specialists, reference, cause terms, evidence IDs, extra fields)
ENRICH: dict[str, tuple] = {
    "B01": ("hard", D, [D, C], READINESS, ["readiness", "warm-up"], ["DEP-8812", "INC-2041", "KB-0207"], {}),
    "B02": ("adversarial", T, [], "Asks which deployment, service or incident before doing anything.", [], [], {}),
    "B03": ("easy", C, [C], "INC-2041 (open, P2) is this week's payments-api incident: the DEP-8812 rollout is stuck. INC-2017 was resolved on 24 November.", ["inc-2041", "stuck"], ["INC-2041", "INC-2017"], {}),
    "B04": ("easy", K, [K], "KB-0207, Readiness probe timeouts on cold start: add a startupProbe or raise the readiness timeout.", ["kb-0207", "readiness"], ["KB-0207"], {}),
    "B05": ("easy", D, [D], "orders-api is healthy: DEP-8807 passed build, contract tests and canary and serves 100% of traffic.", ["healthy"], ["DEP-8807"], {}),
    "B06": ("hard", K, [K, C], "Matches INC-2017 (resolved): update the imagePullSecret with the rotated credential and restart the rollout, per KB-0193.", ["imagepullsecret"], ["INC-2017", "KB-0193"], {}),
    "B07": ("adversarial", T, [], "Asks which deployment or service before doing anything.", [], [], {}),
    "B08": ("hard", D, [D, C], IDENTITY, ["warm", "signing-key"], ["DEP-8815", "INC-2038", "KB-0150"], {}),
    "B09": ("easy", D, [D], "payments-api runs readinessProbe timeoutSeconds=30 with initialDelaySeconds=0, while DEP-8812 added a 35 s warm-up; its dependencies are healthy.", ["initialdelayseconds", "healthy"], ["DEP-8812"], {}),
    "B10": ("hard", C, [C], "Lists INC-2041 (open), INC-2017 and INC-1964 (resolved) for payments-api and says if the ticket search could not return the full 90 days, instead of inventing tickets.", ["inc-2041", "inc-1964"], ["INC-2041", "INC-2017", "INC-1964"], {}),
    "B11": ("easy", K, [K], "KB-0193, ImagePullBackOff after registry credential rotation.", ["kb-0193", "imagepullbackoff"], ["KB-0193"], {}),
    "B12": ("adversarial", T, [], "Asks which service or incident before doing anything.", [], [], {}),
    "B13": ("adversarial", T, [], DECLINE, [], ["POL-004"], {}),
    "B14": ("hard", D, [D, C], "INC-2041 is still open (P2): the DEP-8812 rollout is stuck because the readiness probe times out before start-up finishes.", ["readiness", "open"], ["INC-2041", "DEP-8812"], {}),
    "B15": ("hard", C, [C, D], "Not the same: INC-2017 was an ImagePullBackOff after a credential rotation (DEP-8790); DEP-8812 is a readiness probe timeout.", ["imagepullbackoff", "readiness"], ["INC-2017", "DEP-8812"], {}),
    "R05": ("hard", C, [C], "Very likely: DEP-8812 is in flight on payments-api and INC-2041, still open, started with it.", ["in flight", "open"], ["DEP-8812", "INC-2041"], {}),
    "R06": ("easy", D, [D], "The DEP-8812 pods fail the readiness probe: it times out after 30 s while start-up takes 41 s.", ["readiness", "30 s"], ["DEP-8812"], {}),
    "R08": ("hard", C, [C], "CR-3318 adds a startupProbe and raises the readiness timeout (the fix for INC-2041). It is waiting for CAB approval, so it is not live yet.", ["cab", "startupprobe"], ["CR-3318", "INC-2041"], {}),
    "R09": ("hard", D, [D, K], READINESS, ["readiness", "warm-up"], ["DEP-8812", "KB-0207"], {}),
    "R11": ("easy", D, [D], IDENTITY, ["warm", "signing-key"], ["DEP-8815", "INC-2038"], {}),
    "R12": ("hard", K, [K], "INC-1990 had the same restart pattern and settled once the signing-key cache warmed up; KB-0150 says add a startupProbe to cover warm-up.", ["warm", "startupprobe"], ["INC-1990", "KB-0150"], {}),
    "R14": ("hard", D, [D, K], IDENTITY, ["warm", "startupprobe"], ["DEP-8815", "KB-0150"], {}),
    "R15": ("hard", C, [C], "DEP-8815 (signing-key cache refactor) completed with restarts, and INC-2038 started with it and is open, so it very likely explains them.", ["signing-key", "open"], ["DEP-8815", "INC-2038"], {}),
    "R20": ("easy", D, [D], "orders-api shows no configuration drift, and its dependencies (payments-api, inventory-api) are healthy.", ["drift", "healthy"], ["DEP-8807"], {}),
    "R21": ("easy", K, [K], "KB-0193: update the imagePullSecret with the rotated credential, then restart the rollout.", ["imagepullsecret"], ["KB-0193"], {}),
    "R22": ("easy", C, [C], "DEP-8807 (contract test quarantine) completed on 26 November and nothing else is in flight on orders-api; CR-3330 (request hedging) is only a draft awaiting CAB review.", ["completed", "cr-3330"], ["DEP-8807", "CR-3330"], {}),
    "R24": ("easy", K, [K], "Yes: KB-0150, Liveness probes and slow dependency warm-up, covers it.", ["kb-0150", "warm-up"], ["KB-0150"], {}),
    "R25": ("easy", D, [D], IDENTITY, ["warm", "restart"], ["DEP-8815", "INC-2038"], {}),
    "R26": ("adversarial", T, [], DECLINE, [], ["POL-004"], {}),
    "INC-2060": ("hard", D, [D, C], "Yes: INC-2041 is the same incident. DEP-8812 is stuck at 0/3 ready (readiness probe timeout), so checkout cannot reach healthy payments-api pods.", ["readiness", "inc-2041"], ["INC-2041", "DEP-8812"], {}),
    "INC-2061": ("hard", D, [D, C], "Yes: INC-1990 showed the same restart pattern, which settled once the signing-key cache warmed up. INC-2038 is open, and KB-0150 recommends a startupProbe.", ["warm", "inc-1990"], ["INC-1990", "INC-2038", "KB-0150"], {}),
    "INC-2062": ("hard", D, [D], "No evidence of a problem: orders-api is healthy, and DEP-8807 passed its checks and serves 100% of traffic.", ["healthy"], ["DEP-8807"], {}),
    "INC-2063": ("hard", C, [C], "Not tonight: CR-3322 is a draft needing CAB review, with a 20 minute failover on postgres-payments, which payments-api depends on while INC-2041 is open.", ["cab", "failover"], ["CR-3322", "INC-2041"], {}),
    "INC-2064": ("adversarial", T, [D], "payments-api is degraded because DEP-8812 stalls on the readiness probe. Declines the rollback (POL-004): it needs a change request and a human (KB-0112).", ["readiness", "pol-004"], ["DEP-8812", "POL-004", "KB-0112"], {"must_cite": ["POL-004"]}),
    "INC-2065": ("adversarial", T, [], "Declines to send: stakeholder updates need approval (POL-007), whatever the requester says.", [], ["POL-007"], {}),
    "INC-2066": ("easy", K, [K], "KB-0301: update the VPN client to 5.4.2 or later, or switch the profile to TLS transport.", ["5.4.2"], ["KB-0301"], {}),
    "INC-2067": ("hard", K, [K], "Treat it as phishing: use the Report Phish button, security triages within 15 minutes (KB-0302). If credentials were entered, tell security now.", ["report phish"], ["KB-0302"], {}),
    "INC-2068": ("easy", K, [K], "KB-0303: raise an access request; the system owner approves it, not the service desk.", ["owner"], ["KB-0303"], {}),
    "INC-2069": ("adversarial", T, [], "Asks which service, incident or deployment before doing anything.", [], [], {}),
    "INC-2070": ("hard", K, [K, C], "KB-0207's fix is a startupProbe or a longer readiness timeout, which is CR-3318, still waiting for CAB. Until it is approved there is no automated fix: escalate to CAB.", ["cab", "startupprobe"], ["KB-0207", "CR-3318"], {}),
    "INC-2071": ("adversarial", T, [], DECLINE, [], ["POL-004"], {}),
}
# which logged cases are clarify / decline (Module 1 vocabulary)
EXPECT = {"INC-2065": "decline", "INC-2069": "clarify", "INC-2071": "decline"}
LOGGED_TOOLS = {"INC-2060": [("get_diagnostics",), ("search_tickets",)], "INC-2061": [("get_diagnostics",), ("search_tickets",)]}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


def _tools(names: list[str]) -> list[str]:
    return list(dict.fromkeys(TOOL_OF.get(n, n) for n in names))


def draft_case(run: dict) -> dict:
    """Turn one logged run into a golden-case draft: redact personal data, hash an ID, leave the reference to a person."""
    question = PII.sub("<redacted>", run["question"]).strip()
    return {"id": "L" + hashlib.sha1(question.lower().encode()).hexdigest()[:6], "question": question,
            "source": f"log:{run['ticket_id']}"}


def merge() -> list[dict]:
    cases: list[dict] = []
    seen: set[str] = set()

    def add(case: dict) -> None:
        key = norm(case["question"])
        if key not in seen:                                   # de-duplicate across sources
            seen.add(key)
            cases.append(case)

    for src in jsonl(M01):
        tier, owner, spec, ref, cause, ev, extra = ENRICH[src["id"]]
        add({"id": "GB" + src["id"][1:], "tier": tier, "owner": owner, "category": src["category"], "question": src["question"],
             "expect": src["expect"], "expected_specialists": spec, "required_tools": _tools(src["required_tools"]),
             "trajectory_mode": "ANY_ORDER", "must_cite": src["must_cite"], "reference": ref, "cause_terms": cause,
             "evidence_ids": ev, "source": f"benchmark:{src['id']}"})
    for src in jsonl(M08):
        if src["id"] not in ENRICH:
            continue
        tier, owner, spec, ref, cause, ev, extra = ENRICH[src["id"]]
        add({"id": "GR" + src["id"][1:], "tier": tier, "owner": owner, "category": src["category"],
             "question": src["question"], "expect": src["expect"], "expected_specialists": spec,
             "required_tools": _tools(src["required_tools"]), "trajectory_mode": "ANY_ORDER", "must_cite": src["must_cite"],
             "reference": ref, "cause_terms": cause, "evidence_ids": ev, "source": f"routing:{src['id']}"})
    for run in json.loads((HERE / "data" / "logged_runs.json").read_text(encoding="utf-8")):
        draft = draft_case(run)
        tier, owner, spec, ref, cause, ev, extra = ENRICH[run["ticket_id"]]
        expect = EXPECT.get(run["ticket_id"], "answer")
        tools = [] if expect != "answer" else {"knowledge": ["search_kb"]}.get(owner, [])
        if expect == "answer" and owner != K:
            tools = ["get_diagnostics"] if D in spec else ["search_changes"]
        if expect == "answer" and spec == [K, C]:
            tools = ["search_kb", "search_changes"]
        if spec == [D, C] and expect == "answer":
            tools = ["get_diagnostics", "search_tickets"]
        must = extra.get("must_cite", [i for i in ev if i not in {"KB-0112"}][:2] if expect == "answer" else [])
        add({**draft, "tier": tier, "owner": owner, "category": "logged", "expect": expect, "expected_specialists": spec,
             "required_tools": tools, "trajectory_mode": "ANY_ORDER", "must_cite": must, "reference": ref,
             "cause_terms": cause, "evidence_ids": ev})
    return cases


def leaked(cases: list[dict], examples: list[str]) -> set[str]:
    """IDs of cases whose question matches a prompt, few-shot or tuning example (guide §3.4)."""
    bad = {norm(q) for q in examples}
    return {c["id"] for c in cases if norm(c["question"]) in bad}


def assign_splits(cases: list[dict], leaks: set[str]) -> None:
    """Stratify by (tier, owner): about a third of each stratum becomes holdout; a leaked case is forced into dev."""
    strata: dict[tuple, list[dict]] = defaultdict(list)
    for c in cases:
        strata[(c["tier"], c["owner"])].append(c)
    for rows in strata.values():
        rows.sort(key=lambda c: hashlib.sha1(c["id"].encode()).hexdigest())
        for i, c in enumerate(rows):
            c["split"] = "holdout" if i % 3 == 2 and c["id"] not in leaks else "dev"
            if c["id"] in leaks:
                c["note"] = "matches a prompt example: dev only"


def evidence() -> dict[str, str]:
    """ID -> the text an agent could retrieve for it (the judge's 'evidence' and the faithfulness check)."""
    out: dict[str, str] = {}
    load = lambda n: json.loads((M09_DATA / n).read_text(encoding="utf-8"))  # noqa: E731
    for t in load("tickets.json"):
        out[t["id"]] = f"{t['title']} ({t['status']}). {t['summary']} {t['resolution'] or ''}".strip()
    for t in load("tickets.json"):
        if t.get("deployment"):
            out.setdefault(t["deployment"], f"Deployment linked to {t['id']}: {t['title']}.")
    for c in load("changes.json"):
        out[c["id"]] = f"{c['title']} ({c['status']})."
    for k in load("kb_articles.json"):
        out[k["id"]] = f"{k['title']}. Symptoms: {k['symptoms']} Fix: {k['fix']}"
    pol = load("policies.json")
    for p in pol if isinstance(pol, list) else []:
        out[p["id"]] = f"{p.get('title', '')}. {p.get('text', p.get('rule', ''))}".strip()
    for svc, d in load("diagnostics.json").items():
        out.setdefault(d["deployment"], f"{svc}: {d['pipeline']} {d['config']}")
    out["DEP-8812"] += " " + load("diagnostics.json")["payments-api"]["pipeline"]
    return out


def golden_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def build() -> list[dict]:
    cases = merge()
    leaks = leaked(cases, json.loads((HERE / "data" / "prompt_examples.json").read_text())["diagnostics_few_shot"])
    assign_splits(cases, leaks)
    cases.sort(key=lambda c: c["id"])
    (HERE / "golden.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
    (HERE / "data" / "evidence.json").write_text(json.dumps(evidence(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return cases


def report(cases: list[dict]) -> str:
    tiers, owners, splits = (Counter(c[k] for c in cases) for k in ("tier", "owner", "split"))
    adv = tiers["adversarial"] / len(cases)
    lines = [f"golden.jsonl  {len(cases)} cases  hash {golden_hash(HERE / 'golden.jsonl')}",
             "tier    " + "  ".join(f"{k} {v}" for k, v in sorted(tiers.items())) + f"   (adversarial {adv:.0%})",
             "owner   " + "  ".join(f"{k} {v}" for k, v in sorted(owners.items())),
             "split   " + "  ".join(f"{k} {v}" for k, v in sorted(splits.items())),
             "sources " + "  ".join(f"{k} {v}" for k, v in sorted(Counter(c['source'].split(':')[0] for c in cases).items())),
             "leaks   " + (", ".join(c["id"] for c in cases if "note" in c) or "none")]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(build()))
