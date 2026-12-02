"""Distillation by hand: a teacher labels tickets nobody labelled, a student learns from the labels (guide §7.2)."""

from __future__ import annotations

import json

from .classify import Classifier
from .dataset import to_example


def teacher_labelled(tickets: list[dict], teacher: Classifier, votes: int = 3) -> tuple[list[dict], int]:
    """Keep a teacher label only when it is a valid code and stays the same across repeated calls.

    The agreement filter is a cheap proxy for the teacher's confidence, not a guarantee of correctness.
    Returns ``(labelled tickets, number rejected)``.
    """
    kept, rejected = [], 0
    for t in tickets:
        answers = {teacher.classify(t).code for _ in range(votes)}
        if len(answers) == 1 and None not in answers:
            kept.append(t | {"category": answers.pop()})
        else:
            rejected += 1
    return kept, rejected


def to_jsonl(labelled: list[dict]) -> str:
    """The same Vertex AI tuning lines as the human-labelled data, so a student job is just another job."""
    return "".join(json.dumps(to_example(t)) + "\n" for t in labelled)
