"""Build the tuning dataset from the ticket history, and report what the build did (guide §4).

    python -m ticket_classifier.dataset            # from labs/module-07: writes outputs/tuning/ and data_report.json
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from .pii import find_pii, redact
from .taxonomy import CODES, DATA, OUTPUTS, RARE, SYSTEM_TUNED, ticket_prompt

HISTORY = DATA / "ticket_history.jsonl"
BACKLOG = DATA / "backlog.jsonl"
SPLIT = (0.7, 0.1, 0.2)         # per category, oldest to newest: train, validation, test


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def is_stub(t: dict) -> bool:
    """A description too short to teach anything: empty, 'pls fix', 'see title'."""
    return len(t["description"].strip()) < 20


def leaks_label(t: dict) -> bool:
    """The label typed into the input: the model would learn to read it, and there is nothing to read at triage time."""
    text = t["title"] + " " + t["description"]
    return any(code in text for code in CODES)


def merge_repeat_filings(tickets: list[dict]) -> tuple[list[dict], int, int]:
    """One incident filed several times becomes one example. A group with two labels is dropped whole.

    Returns (kept, merged_away, conflicting). Must run BEFORE the split, or one filing lands in train and its twin in test.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    kept, merged, conflicting = [], 0, 0
    for t in tickets:
        if t.get("group_id"):
            groups[t["group_id"]].append(t)
        else:
            kept.append(t)
    for items in groups.values():
        if len({x["category"] for x in items}) > 1:
            conflicting += len(items)
            continue
        kept.append(min(items, key=lambda x: x["created_at"]))
        merged += len(items) - 1
    return kept, merged, conflicting


def split_by_category(tickets: list[dict]) -> dict[str, list[dict]]:
    """Per category, oldest to newest: the test set is the future, as it will be in production."""
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for t in sorted(tickets, key=lambda x: x["created_at"]):
        by_cat[t["category"]].append(t)
    out: dict[str, list[dict]] = {"train": [], "validation": [], "test": []}
    for items in by_cat.values():
        n = len(items)
        n_test, n_val = max(1, round(n * SPLIT[2])), max(1, round(n * SPLIT[1]))
        out["train"] += items[: n - n_val - n_test]
        out["validation"] += items[n - n_val - n_test: n - n_test]
        out["test"] += items[n - n_test:]
    return out


def random_split(tickets: list[dict], seed: int = 0) -> dict[str, list[dict]]:
    """The tempting split, kept for the leakage demo in Lab 01 Part 4: shuffle everything, cut 70/10/20."""
    items = tickets[:]
    random.Random(seed).shuffle(items)
    a, b = int(len(items) * SPLIT[0]), int(len(items) * (SPLIT[0] + SPLIT[1]))
    return {"train": items[:a], "validation": items[a:b], "test": items[b:]}


def clean(history: list[dict]) -> tuple[list[dict], dict]:
    """Quality filters, then redaction. Every drop is counted: a filter that does not report is a filter you cannot audit."""
    dropped: Counter = Counter()
    pii: Counter = Counter()
    step = [t for t in history if t["category"] in CODES or dropped.update(["retired or unknown label"])]
    step = [t for t in step if not is_stub(t) or dropped.update(["empty or stub description"])]
    step = [t for t in step if not leaks_label(t) or dropped.update(["label written into the input"])]
    step, merged, conflicting = merge_repeat_filings(step)
    dropped["repeat filings merged"] += merged
    dropped["conflicting labels in one group"] += conflicting
    out = []
    for t in step:
        title, c1 = redact(t["title"])
        desc, c2 = redact(t["description"])
        pii.update(c1)
        pii.update(c2)
        out.append({**t, "title": title, "description": desc})
    return out, {"dropped": dict(dropped), "personal_data_redacted": dict(pii)}


def to_example(t: dict) -> dict:
    """One line of Vertex AI supervised-tuning JSONL: the same system instruction and prompt that serving will use (guide §4.5)."""
    return {"systemInstruction": {"parts": [{"text": SYSTEM_TUNED}]},
            "contents": [{"role": "user", "parts": [{"text": ticket_prompt(t)}]},
                         {"role": "model", "parts": [{"text": t["category"]}]}]}


def build(history_path: Path = HISTORY, out_dir: Path | None = OUTPUTS / "tuning") -> tuple[dict[str, list[dict]], dict]:
    """Return ``(splits, report)``; write the JSONL files and the report when ``out_dir`` is given."""
    history = read_jsonl(history_path)
    cleaned, report = clean(history)
    splits = split_by_category(cleaned)
    for name, items in splits.items():                              # the build fails if anything survived
        leftover = [(t["id"], find_pii(ticket_prompt(t))) for t in items if find_pii(ticket_prompt(t))]
        assert not leftover, f"personal data left in {name}: {leftover[:3]}"
    train_counts = Counter(t["category"] for t in splits["train"])
    train_text = {t["title"] + t["description"] for t in splits["train"]}
    report = {"read": len(history), **report,
              "examples": {k: len(v) for k, v in splits.items()},
              "categories_in_train": len(train_counts),
              "train_per_category_min": min(train_counts.values()),
              "train_per_category_max": max(train_counts.values()),
              "rare_categories": RARE,
              "rare_in_train": sum(train_counts[c] for c in RARE),
              "test_text_also_in_train": sum(1 for t in splits["test"] if t["title"] + t["description"] in train_text)}
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in ("train", "validation"):                        # the job reads these two; the test set never leaves the machine
            (out_dir / f"{name}.jsonl").write_text("".join(json.dumps(to_example(t)) + "\n" for t in splits[name]))
        (out_dir / "test_records.jsonl").write_text("".join(json.dumps(t) + "\n" for t in splits["test"]))
        (OUTPUTS / "data_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return splits, report


if __name__ == "__main__":
    _, rep = build()
    print(json.dumps(rep, indent=2))
