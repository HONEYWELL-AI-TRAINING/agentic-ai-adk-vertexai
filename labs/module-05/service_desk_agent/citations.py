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
    numbers = {int(n) for n in CITE.findall(answer)}
    texts = " ".join(e["ref"] + " " + e["text"] for e in ledger)
    problems = [f"[{n}] matches no evidence" for n in sorted(numbers) if not 1 <= n <= len(ledger)]
    problems += [f"{i} appears in no evidence" for i in dict.fromkeys(SOURCE_ID.findall(answer))
                 if i not in texts and i not in ALWAYS_CITABLE]
    if ledger and not numbers:
        problems.append("no claim cites evidence")
    return problems
