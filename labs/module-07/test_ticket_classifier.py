"""Dataset, call-shape and arithmetic tests for Module 7. Plain asserts, no model, no network.

    python test_ticket_classifier.py        # from labs/module-07; also collected by pytest
"""

from __future__ import annotations

import numpy as np
from google.genai import types

from ticket_classifier import dataset, distill, evaluate, features, lora, loss_curves, pii, tuning
from ticket_classifier.classify import Prediction, parse_code
from ticket_classifier.taxonomy import CODES, RARE, SYSTEM_PROMPTED, SYSTEM_TUNED, estimate_tokens, ticket_prompt


def test_taxonomy_shape() -> None:
    assert len(CODES) == 44 and len(RARE) == 12
    assert estimate_tokens(SYSTEM_PROMPTED) > 20 * estimate_tokens(SYSTEM_TUNED)


def test_redaction_and_failing_build() -> None:
    text, counts = pii.redact("mail a.rao@example-corp.test, call +44 7890 746559, card 4123 4567 8901 2345, tok_live_00ff00ff00ff00ff")
    assert pii.find_pii(text) == [] and dict(counts) == {"EMAIL": 1, "CARD": 1, "TOKEN": 1, "PHONE": 1}, (text, counts)


def test_build_report_and_no_leakage() -> None:
    splits, report = dataset.build(out_dir=None)
    assert report["categories_in_train"] == 44
    ids = {k: {t["id"] for t in v} for k, v in splits.items()}
    assert not (ids["train"] & ids["test"]) and not (ids["train"] & ids["validation"])
    for name in ("train", "validation", "test"):                       # split cannot leak: newest tickets are in test
        assert all(not pii.find_pii(ticket_prompt(t)) for t in splits[name])
    for code in CODES:
        newest_train = max((t["created_at"] for t in splits["train"] if t["category"] == code), default="")
        oldest_test = min((t["created_at"] for t in splits["test"] if t["category"] == code), default="9")
        assert newest_train <= oldest_test, code
    groups = [t["group_id"] for v in splits.values() for t in v if t["group_id"]]
    assert len(groups) == len(set(groups)), "an incident filed twice must be one example"


def test_prompt_is_the_serving_prompt() -> None:
    t = dataset.read_jsonl(dataset.HISTORY)[0]
    line = dataset.to_example(t)
    assert line["contents"][0]["parts"][0]["text"] == ticket_prompt(t)
    assert "resolution" not in ticket_prompt(t) and line["contents"][1]["parts"][0]["text"] == t["category"]


def test_adapter_arithmetic() -> None:
    assert lora.adapter_param_count(4096, 44, None) == 4096 * 44
    assert lora.adapter_param_count(4096, 44, 8) == 8 * (4096 + 44)
    ad = lora.Adapter(np.zeros((features.DIM, lora.C), np.float32), rank=4)
    assert ad.params == 4 * (features.DIM + lora.C) and not ad.delta().any(), "B starts at zero: the adapter starts as the base"


def test_loss_curve_shapes() -> None:
    assert loss_curves.diagnose([12, 9, 7], [12, 9, 8])[0] == "data problem"
    assert loss_curves.diagnose([2.0, 1.2, 0.7, 0.4, 0.2], [2.1, 1.3, 1.0, 1.1, 1.3])[0] == "overfitting"
    assert loss_curves.diagnose([2.0, 1.6, 1.3, 1.1, 0.9], [2.1, 1.7, 1.4, 1.2, 1.0])[0] == "still learning"
    assert loss_curves.diagnose([2.0, 1.0, 0.6, 0.55, 0.55], [2.1, 1.1, 0.7, 0.68, 0.68])[0] == "converged"


def test_launch_call_shapes(monkeypatch=None) -> None:
    first = tuning.launch("job-a", dry_run=True)
    assert first["config"]["labels"]["technique"] == "sft_adapter" and "epoch_count" not in first["config"], "first job: defaults"
    b = tuning.launch("job-b", epochs=6, adapter_size=4, lr_multiplier=1.5, dry_run=True)["config"]
    assert (b["epoch_count"], b["adapter_size"], b["learning_rate_multiplier"]) == (6, "ADAPTER_SIZE_FOUR", 1.5)
    full = tuning.build_config("f", bucket="b", technique="sft_full")
    assert full.tuning_mode == types.TuningMode.TUNING_MODE_FULL and full.adapter_size is None
    d = tuning.build_distillation("d", bucket="b", teacher_model="gemini-3.5-flash")
    assert d.method == types.TuningMethod.DISTILLATION and d.base_teacher_model == "gemini-3.5-flash"


def test_parse_code_and_cost_arithmetic() -> None:
    assert parse_code("db.deadlock") == "db.deadlock" and parse_code('{"category": "net.egress"}') == "net.egress"
    assert parse_code("The category is image pull") is None
    lo, hi = evaluate.wilson(50, 100)
    assert 0.40 < lo < 0.41 and 0.59 < hi < 0.60
    s = {"in_tokens": 3358, "out_tokens": 9}
    assert round(evaluate.cost_per_1000(s, evaluate.price_for("gemini-3.5-flash", tuned_endpoint=False, region="global")), 2) == 5.12
    t = {"in_tokens": 74, "out_tokens": 5}
    assert round(evaluate.cost_per_1000(t, evaluate.price_for("gemini-3.5-flash-lite", tuned_endpoint=True, region="us")), 2) == 0.06
    assert round(evaluate.training_cost("gemini-3.5-flash-lite", 96_625, 5), 2) == 1.45


def test_distillation_keeps_only_stable_valid_labels() -> None:
    class Flaky:
        name, offline, n = "flaky", True, 0

        def classify(self, t: dict) -> Prediction:
            self.n += 1
            code = "db.deadlock" if t["id"] != "B" else CODES[self.n % 2]      # B changes its answer between calls
            return Prediction(code, code, None, 1, 1)

    base = {"service": "s", "title": "t", "description": "d" * 30}
    kept, rejected = distill.teacher_labelled([{**base, "id": "A"}, {**base, "id": "B"}], Flaky())
    assert [t["id"] for t in kept] == ["A"] and rejected == 1 and kept[0]["category"] == "db.deadlock"
    assert distill.to_jsonl(kept).count("\n") == 1


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"✅ {fn.__name__}")
    print(f"\n{len(tests)} tests passed")
