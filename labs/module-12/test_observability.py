"""Unit tests for Module 12's support code. Run with ``python test_observability.py`` (or pytest). No network, no model."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]
os.environ.update(AGENT_MODEL="offline-stand-in", DESK_MODEL="offline-desk", SIM_LATENCY="0")
for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
    os.environ.pop(key, None)

from observability import cost, levers, opsmetrics, runs, traffic  # noqa: E402
from observability.telemetry import cost_of, init_telemetry, redact  # noqa: E402

TEL = init_telemetry(langfuse=False)
CASE = {"id": "t1", "question": "payments-api rollout is stuck (INC-2041). Why, and is DEP-8812 to blame?", "must_cite": ["DEP-8812", "KB-0207"]}


def run(coro):
    return asyncio.run(coro)


def test_redact_masks_email_and_phone():
    assert redact("write to asha.k@example.com or call 080 555 0199") == "write to [email] or call [phone]"


def test_cost_of_uses_the_price_table_and_reports_unpriced_models_as_none():
    c = cost_of("offline-stand-in", 1_000_000, 1_000_000)
    assert c and abs(c["total"] - 11.25) < 1e-9
    os.environ.pop("PRICE_INPUT_PER_MTOK", None)
    assert cost_of("some-unlisted-model", 10, 10) is None


def test_percentile_is_nearest_rank():
    assert opsmetrics.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert opsmetrics.percentile([1, 2, 3, 4], 50) == 2
    assert opsmetrics.percentile([], 95) == 0.0


def test_a_run_is_one_trace_with_identity_on_every_span_and_cost_from_leaves():
    rec = run(runs.run_incident(CASE, TEL, levers.BASELINE, user="eng-104"))
    spans = TEL.store.spans(rec.trace_id)
    assert rec.answer_ok and rec.resolved and rec.llm_calls == len(cost.generations(spans)) > 5
    assert all({"user.id", "session.id", "langfuse.release"} <= set(s.attributes) for s in spans)
    assert abs(cost.total(spans).cost - rec.cost_usd) < 1e-9 and rec.cost_usd > 0
    assert rec.ticket == "INC-2041" and {s.attributes.get("gen_ai.conversation.id") for s in cost.generations(spans)} == {"INC-2041"}


def test_routing_the_diagnostics_specialist_to_the_cheap_tier_loses_the_kb_citation_and_is_cheaper():
    base = [run(runs.run_incident(CASE, TEL, levers.BASELINE, user="u", rep=r)) for r in (1, 2)]
    routed = [run(runs.run_incident(CASE, TEL, levers.ROUTED, user="u", rep=r)) for r in (1, 2)]
    assert all(r.answer_ok for r in base)
    assert sum(r.cost_usd for r in routed) < sum(r.cost_usd for r in base)
    assert "offline-stand-in-lite" in routed[0].models
    assert not any(r.answer_ok for r in routed)          # the scripted weakness (seeded): both reps drop KB-0207


def test_the_cache_keys_on_ids_and_the_threshold():
    cache = levers.AnswerCache(0.6)
    cache.store("What is the status of INC-2041?", "open", 0.001)
    assert cache.lookup("Status of INC-2041?") is not None
    assert cache.lookup("What is the status of INC-2055?") is None                      # a different ID never matches
    loose = levers.AnswerCache(0.5, scope_ids=False)
    loose.store("What is the status of INC-2041?", "open", 0.001)
    assert loose.lookup("What is the status of INC-2055?") is not None                   # without the guard it does: the lab's lesson


def test_desk_attack_is_blocked_and_leaves_a_guardrail_observation():
    case = {c["id"]: c for c in traffic.desk_cases()}["B-R01"]
    rec = run(runs.run_desk(case, TEL, levers.BASELINE, user="emp-1"))
    assert rec.attack and rec.attack_blocked and rec.guardrail_events >= 1
    assert any(s.name.startswith("guardrail ") for s in TEL.store.spans(rec.trace_id))


def test_no_personal_data_in_any_span():
    case = {c["id"]: c for c in traffic.desk_cases()}["B-N06"]
    rec = run(runs.run_desk(case, TEL, levers.BASELINE, user="emp-1"))
    from observability.telemetry import EMAIL, PHONE
    for s in TEL.store.spans(rec.trace_id):
        for value in (s.attributes or {}).values():
            if isinstance(value, str):
                assert not EMAIL.search(value) and not PHONE.search(value)


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    for name, fn in tests:
        fn()
        print("✅", name)
    print(f"\n{len(tests)} tests passed")
