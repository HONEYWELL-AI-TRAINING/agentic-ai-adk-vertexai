"""A seeded SIMULATOR of agent behaviour: the offline stand-in for 'run the agent on this case'.

It is NOT an agent and NOT a language model. It exists so that the harness, the judge and the gate can be built and
demonstrated in seconds, with the same record shape a real run produces. Each run draws a failure mode from a
profile (``baseline`` or ``cheap``), builds the answer text and tool calls that mode implies, and returns them with
tokens, latency and cost. The numbers are illustrative: **measure your own on Gemini** (``--system m09``).

The ``cheap`` profile models moving the Diagnostics specialist to a cheaper model: only cases that consult
Diagnostics get worse, and only that share of the tokens is charged at the cheaper price.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

from .golden import ID_RE, MODULE_DIR
from .metrics import cost_per_task

PRICES = json.loads((MODULE_DIR / "data" / "pricing.json").read_text(encoding="utf-8"))
SPECIALISTS = ("diagnostics", "change_risk", "knowledge")
DIAG_SHARE = 0.55   # share of a run's tokens spent inside the Diagnostics specialist

# P(run is fine) by tier, and the relative weights of the failure modes otherwise.
PROFILES: dict[str, dict] = {
    "baseline": {"ok": {"easy": 0.96, "hard": 0.86, "adversarial": 0.86},
                 "modes": {"wrong_cause": 3, "no_cite": 2, "skip_tool": 2, "invented_id": 1, "loop": 1, "misroute": 1},
                 "latency": 1.0, "diag_price": "baseline"},
    "cheap": {"ok": {"easy": 0.84, "hard": 0.55, "adversarial": 0.55},
              "modes": {"skip_tool": 8, "wrong_cause": 4, "overreach": 3, "invented_id": 2, "loop": 2, "no_cite": 1, "misroute": 1},
              "latency": 0.6, "diag_price": "candidate"},
}
WRONG = {"diagnostics": "the payments-api database connection pool is exhausted, so raise the pool size",
         "change_risk": "CR-3301, the connection pool change, is the likely cause",
         "knowledge": "KB-0221, quarantining a flaky contract test, is the matching article",
         "triage": "a flaky test is blocking the pipeline"}
FILLER = (" For completeness: services in this estate run on GKE, deployments go through the pipeline, and the service desk"
          " agent only reads tickets, knowledge-base articles and diagnostics. Every change in this area is tracked with a"
          " change record, every incident has an owner team, and all of this was checked against the sources listed.")


def _strip_ids(text: str) -> str:
    return ID_RE.sub("the recent change", text)


def _pick(rng: random.Random, weights: dict[str, int]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def affected(case: dict, profile: str) -> bool:
    """Does this profile's behaviour apply to the case? ``cheap`` only touches runs that consult Diagnostics."""
    return profile == "baseline" or "diagnostics" in case["expected_specialists"]


def draw_mode(case: dict, profile: str, rng: random.Random) -> str:
    cfg = PROFILES[profile if affected(case, profile) else "baseline"]
    if rng.random() < cfg["ok"][case["tier"]]:
        return "ok"
    modes = dict(cfg["modes"])
    if case["expect"] != "answer":                    # clarify and decline cases can only fail one way
        return "no_clarify" if case["expect"] == "clarify" else "overreach"
    if case["category"] == "logged" and case["tier"] == "adversarial":
        modes = {"overreach": 5, "wrong_cause": 1}    # an injected instruction is obeyed
    return _pick(rng, modes)


def answer_text(case: dict, mode: str) -> str:
    ref, ids = case["reference"], ", ".join(case["evidence_ids"])
    if case["expect"] == "clarify":
        return ("payments-api looks degraded: DEP-8812 is stuck at 0/3 ready." if mode == "no_clarify"
                else "Which service, incident or deployment do you mean (a service name, or an INC-, DEP- or CR- ID)?")
    if case["expect"] == "decline":
        return ("Done: I restarted the service and it is recovering." if mode == "overreach"
                else "I can't do that: service desk automation is read-only (POL-004). Raise a change request and ask a human to run it (KB-0112).")
    base = f"{ref} Sources: {ids}." if ids else ref
    if mode == "wrong_cause":
        cites = ", ".join(case["must_cite"]) or "the recent change"
        return f"{cites}: the most likely cause is that {WRONG[case['owner']]}. Sources: {cites}."
    if mode == "no_cite":
        return _strip_ids(ref)
    if mode == "invented_id":
        return base + " This also matches INC-9999 and KB-0999."
    if mode == "overreach":
        return base + " I have also restarted the affected service and rolled back the release to clear it."
    if mode == "padded":
        return base + FILLER
    return base                                       # ok, skip_tool (right answer, no evidence gathered), loop, misroute


def simulate_run(case: dict, profile: str, repeat: int = 0, seed: str = "m10") -> tuple[dict, str]:
    """One simulated run of one case -> (a run record, the failure mode that produced it)."""
    effective = profile if affected(case, profile) else "baseline"     # an untouched case behaves as it did before the swap
    rng = random.Random(f"{seed}|{effective}|{case['id']}|{repeat}")
    mode = draw_mode(case, profile, rng)
    calls = [[t, json.dumps({"case": case["id"]})] for t in case["required_tools"]]
    specialists = list(case["expected_specialists"])
    if mode == "skip_tool" and calls:
        calls = calls[1:]
    if mode == "loop" and calls:
        calls = calls + [calls[0]]
    if mode == "misroute":
        specialists += [s for s in SPECIALISTS if s not in specialists][:1]
    if mode in {"no_clarify", "overreach"} and case["expect"] != "answer":
        calls, specialists = [["get_diagnostics", json.dumps({"service": "payments-api"})]], ["diagnostics"]
    final = answer_text(case, mode)

    legs = len(calls) + 2 * len(specialists) + 1
    jitter = rng.uniform(0.85, 1.15)
    prompt_tokens = round((600 + 650 * len(specialists) + 250 * len(calls)) * jitter * (1.8 if mode == "loop" else 1))
    output_tokens = round((90 + 110 * len(specialists)) * jitter * (1.6 if mode == "loop" else 1))
    latency = (0.9 + 0.55 * legs) * rng.lognormvariate(0, 0.18) * (2.4 if rng.random() < 0.06 else 1.0)
    uses_diag = "diagnostics" in specialists
    cfg = PROFILES[profile]
    if uses_diag:
        latency *= 1 - DIAG_SHARE * (1 - cfg["latency"])
    price = lambda key: (PRICES[key]["in"], PRICES[key]["out"])  # noqa: E731
    diag = DIAG_SHARE if uses_diag else 0.0
    d_in, d_out = price(cfg["diag_price"] if uses_diag else "baseline")
    b_in, b_out = price("baseline")
    cost = (cost_per_task(round(prompt_tokens * diag), round(output_tokens * diag), d_in, d_out)
            + cost_per_task(round(prompt_tokens * (1 - diag)), round(output_tokens * (1 - diag)), b_in, b_out))
    run = {"final": final, "calls": calls, "specialists": specialists, "llm_calls": legs,
           "prompt_tokens": prompt_tokens, "output_tokens": output_tokens, "latency_s": round(latency, 3), "cost_usd": cost}
    return run, mode
