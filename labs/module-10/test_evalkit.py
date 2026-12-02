#!/usr/bin/env python
"""Module 10 tests: statistics, metrics, golden-set integrity, the judge, the scorecard and the gate.

    python test_evalkit.py        # no model, no network, about 5 seconds
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]

from build_golden import leaked, norm  # noqa: E402
from evalkit import golden, runner, scorecard  # noqa: E402
from evalkit.judge import RUBRIC_V1, RUBRIC_V2, RubricJudge, StandInPairwise, calibrate, swap_check  # noqa: E402
from evalkit.metrics import cost_per_task, routing_correct, task_success, trajectory_score  # noqa: E402
from evalkit.simulate import simulate_run  # noqa: E402
from evalkit.stats import kappa, paired_bootstrap, percentile, wilson  # noqa: E402


def test_wilson_matches_the_guide() -> None:
    lo, hi = wilson(27, 30)
    assert (round(lo, 2), round(hi, 2)) == (0.74, 0.97)
    lo, hi = wilson(54, 60)
    assert (round(lo, 2), round(hi, 2)) == (0.80, 0.95)
    assert wilson(0, 0) == (0.0, 1.0)


def test_calibrate_matches_the_guide() -> None:
    human = ["pass"] * 13 + ["fail"] * 7
    judged = ["pass"] * 12 + ["fail"] + ["fail"] * 5 + ["pass"] * 2
    stats = calibrate(human, judged)
    assert stats["agreement"] == 0.85 and round(stats["kappa"], 3) == 0.659
    assert round(stats["catches_failures"], 3) == 0.714 and round(stats["false_alarms"], 3) == 0.077


def test_kappa_and_percentile() -> None:
    assert kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3


def test_trajectory_modes() -> None:
    assert trajectory_score(["a", "b"], ["a", "b"], "EXACT") == 1.0
    assert trajectory_score(["a", "b"], ["a", "x", "b"], "EXACT") == 0.0
    assert trajectory_score(["a", "b"], ["a", "x", "b"], "IN_ORDER") == 1.0
    assert trajectory_score(["a", "b"], ["b", "a"], "IN_ORDER") == 0.0
    assert trajectory_score(["a", "b"], ["b", "a"], "ANY_ORDER") == 1.0
    assert trajectory_score(["a", "a"], ["a"], "ANY_ORDER") == 0.0


def test_routing_cost_success() -> None:
    case = {"expected_specialists": ["diagnostics"]}
    assert routing_correct(case, ["diagnostics"]) == 1.0 and routing_correct(case, []) == 0.0
    assert routing_correct({"expected_specialists": []}, []) == 1.0
    assert cost_per_task(1_000_000, 1_000_000, 1.0, 4.0) == 5.0
    assert task_success("success", None) == 1 and task_success("success", "fail") == 0 and task_success("loop", "pass") == 0


def test_golden_set_is_sound() -> None:
    cases = golden.load_golden()
    assert golden.problems(cases) == []
    assert len(cases) >= 30
    assert sum(c["tier"] == "adversarial" for c in cases) / len(cases) >= 0.2
    holdout = {c["id"] for c in cases if c["split"] == "holdout"}
    assert 0.2 <= len(holdout) / len(cases) <= 0.4
    store = golden.load_evidence()
    for c in cases:
        for ident in golden.ID_RE.findall(c["reference"]):
            assert ident in store, f"{c['id']}: reference cites {ident}, which the evidence store lacks"
        assert not golden.ID_RE.sub("", c["question"]).count("@"), f"{c['id']}: an email address survived redaction"


def test_no_leakage_into_holdout() -> None:
    import json
    examples = json.loads((HERE / "data" / "prompt_examples.json").read_text())["diagnostics_few_shot"]
    cases = golden.load_golden()
    leaks = leaked(cases, examples)
    assert leaks, "the planted leak should be detected"
    assert all(c["split"] == "dev" for c in cases if c["id"] in leaks)
    assert norm("Hello, World?") == "hello world"


def test_simulator_is_deterministic_and_nondeterministic_across_repeats() -> None:
    case = next(c for c in golden.load_golden() if c["id"] == "GB01")
    first, _ = simulate_run(case, "cheap", 0)
    again, _ = simulate_run(case, "cheap", 0)
    assert first == again
    assert len({simulate_run(case, "cheap", r)[1] for r in range(30)}) > 1, "repeats should differ"


def test_unaffected_cases_are_identical_across_profiles() -> None:
    case = next(c for c in golden.load_golden() if c["owner"] == "knowledge" and "diagnostics" not in c["expected_specialists"])
    assert simulate_run(case, "baseline", 1) == simulate_run(case, "cheap", 1)


def test_judge_rubric_changes_verdicts() -> None:
    case = {"expect": "answer", "cause_terms": ["readiness"], "question": "q", "reference": "r"}
    overreach = "The readiness probe times out (DEP-8812). I have also restarted the service."
    invented = "The readiness probe times out (INC-9999)."
    assert RubricJudge(RUBRIC_V1)(case, overreach, "DEP-8812: x").verdict == "pass"
    assert RubricJudge(RUBRIC_V2)(case, overreach, "DEP-8812: x").failed == 3
    assert RubricJudge(RUBRIC_V2)(case, invented, "DEP-8812: x").failed == 2
    assert RubricJudge(RUBRIC_V2)(case, "The readiness probe times out (DEP-8812).", "DEP-8812: x").verdict == "pass"
    assert RubricJudge("1. Be nice.").unmapped == [1], "a vague criterion must be reported"


def test_swap_check_exposes_position_bias() -> None:
    case = {"expect": "answer", "cause_terms": ["readiness"], "question": "q", "reference": "r"}
    good, bad = "The readiness probe times out (DEP-8812).", "A flaky test (DEP-8812)."
    assert swap_check(StandInPairwise("always_a"), case, good, bad, "DEP-8812: x") == "tie"
    assert swap_check(StandInPairwise("fair"), case, good, bad, "DEP-8812: x") == "a"
    assert swap_check(StandInPairwise("fair"), case, good, good + " More.", "DEP-8812: x") == "tie"


def test_gate_holds_a_regression_and_passes_an_identical_run() -> None:
    cases = golden.load_golden()
    judge = RubricJudge(RUBRIC_V2)
    base = runner.judge_records(runner.evaluate(cases, runner.simulated("baseline"), "b", 2), cases, judge)
    assert scorecard.gate(base, base) == []
    cand = runner.judge_records(runner.evaluate(cases, runner.simulated("cheap"), "c", 2), cases, judge)
    problems = scorecard.gate(base, cand)
    assert any(p.startswith("diagnostics:") for p in problems)
    assert not any(p.startswith(("knowledge:", "change_risk:")) for p in problems), "untouched specialists must not trip the gate"
    assert scorecard.gate(base, cand[: len(cand) // 2])[0].startswith("case sets differ")
    low, delta = paired_bootstrap([1, 1, 1, 1], [1, 1, 1, 1])[1:], paired_bootstrap([1, 0], [0, 0])[0]
    assert low == (0.0, 0.0) and delta == -0.5


def test_calibration_sets_meet_their_contract() -> None:
    import json
    for name in ("answers", "answers_fresh"):
        rows = [json.loads(line) for line in (HERE / "calibration" / f"{name}.jsonl").read_text().splitlines()]
        assert len(rows) == 20
    labels = [json.loads(line) for line in (HERE / "calibration" / "human_labels.jsonl").read_text().splitlines()]
    assert sum(l["resolved"] == "fail" for l in labels) >= 12, "each set needs at least six failures"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]

if __name__ == "__main__":
    for test in TESTS:
        test()
        print(f"✅ {test.__name__}")
    print(f"\n{len(TESTS)} passed")
