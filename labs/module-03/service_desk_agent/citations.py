# service_desk_agent/citations.py: citation checks for the self-check step (Module 3 guide §5.3)
"""Deterministic answer verification: cheap enough to run on every answer.

It catches invented citation numbers and source IDs. It cannot tell whether [2] really
supports the sentence it follows: that is what the check grounding API is for (§5.3).
"""

from __future__ import annotations

import re

CITE = re.compile(r"\[(\d+)\]")
SOURCE_ID = re.compile(r"\b(?:INC|KB|PM|CR|DEP|POL)-\d+\b")
ALWAYS_CITABLE = {"POL-004"}            # stated in the instruction itself


def citation_problems(answer: str, ledger: list[dict]) -> list[str]:
    """Numbers that point at no evidence, and IDs that no evidence mentions."""
    # TODO (Lab 03 Part 3): return a list of problem strings, in this order:
    #   1. f"[{n}] matches no evidence" for each number n cited in the answer (CITE) that is
    #      outside 1..len(ledger), in ascending order.
    #   2. f"{i} appears in no evidence" for each source ID in the answer (SOURCE_ID), once each,
    #      in order of first mention, that appears in no ledger entry's "ref" or "text" and is
    #      not in ALWAYS_CITABLE.
    #   3. "no claim cites evidence" when the ledger is not empty and the answer cites no number.
    return []
