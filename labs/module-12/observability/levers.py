"""The cost levers of guide section 5, as switches (guide 8.1): a :class:`Config` is one reproducible configuration.

* routing        ``diagnostics_model``: Diagnostics moves to a cheaper model (Module 9 reads ``DIAGNOSTICS_MODEL``)
* answer cache   ``cache_threshold``: a semantic-style cache in front of the desk agent (guide 7.1), keyed by access scope
* iteration cap  ``max_llm_calls``: ADK ``RunConfig(max_llm_calls=...)``, a circuit breaker for loops
"""

from __future__ import annotations

import contextlib
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from .settings import cheap_model, desk_model, team_model

_STOP = {"the", "a", "an", "of", "to", "and", "is", "in", "on", "after", "for", "with", "it", "my", "this", "that", "how", "what",
         "do", "i", "are", "was", "should", "our", "we", "me", "can", "you", "does", "did", "please"}
_WORD = re.compile(r"[a-z0-9]+")
_ID = re.compile(r"\b(?:INC|KB|DEP|POL|CR)-\d{3,4}\b")


@dataclass(frozen=True)
class Config:
    """One configuration of the system under test. ``name`` becomes the Langfuse release and a tag.

    ``routed`` lists the specialists that move to the cheaper model, e.g. ``("diagnostics",)``.
    """

    name: str = "baseline"
    routed: tuple[str, ...] = ()
    cache_threshold: float | None = None
    cache_scope_ids: bool = True          # False removes the exact-ID guard: Lab 03 does it once, to see what the guard prevents
    max_llm_calls: int | None = None
    version: str = "1"

    @property
    def release(self) -> str:
        return f"m12-{self.name}"


BASELINE = Config("baseline")
ROUTED = Config("routed-diagnostics", routed=("diagnostics",))
ROUTED_CR = Config("routed-change-risk", routed=("change_risk",))
CACHED = Config("cached", cache_threshold=0.6)
CAPPED = Config("capped", max_llm_calls=14)


@contextlib.contextmanager
def applied(config: Config) -> Iterator[Config]:
    """Set the environment switches Modules 9 and 11 read, run the block, then restore them. Run variants one after another."""
    keys = {"AGENT_MODEL": team_model(), "DESK_MODEL": desk_model(),
            "DIAGNOSTICS_MODEL": cheap_model() if "diagnostics" in config.routed else team_model(),
            "CHANGE_RISK_MODEL": cheap_model() if "change_risk" in config.routed else team_model()}
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update(keys)
    try:
        yield config
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def content_words(text: str) -> frozenset[str]:
    return frozenset(w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 2)


def similarity(a: str, b: str) -> float:
    """Jaccard overlap of content words. A stand-in for an embedding similarity: same mechanics, no embedding call."""
    wa, wb = content_words(a), content_words(b)
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


@dataclass
class AnswerCache:
    """Answers keyed by the IDs the question names (the access scope here) and matched by wording above a threshold.

    Two safeguards from guide 7.1 are built in: an ID in the question must match EXACTLY (INC-2041 never answers INC-2055),
    and only answers that passed every check are stored (the caller decides; see ``runs.run_desk``).
    """

    threshold: float
    scope_ids: bool = True
    entries: list[tuple[str, frozenset[str], str, float]] = field(default_factory=list)   # question, ids, answer, cost of the run that produced it
    hits: int = 0
    misses: int = 0

    def lookup(self, question: str) -> tuple[str, float, float] | None:
        """``(answer, similarity, cost the original run paid)`` on a hit, else None."""
        ids = frozenset(_ID.findall(question)) if self.scope_ids else frozenset()
        best: tuple[float, str, float] | None = None
        for q, entry_ids, answer, cost in self.entries:
            if entry_ids != ids:
                continue
            score = similarity(question, q)
            if best is None or score > best[0]:
                best = (score, answer, cost)
        if best and best[0] >= self.threshold:
            self.hits += 1
            return best[1], best[0], best[2]
        self.misses += 1
        return None

    def store(self, question: str, answer: str, cost: float = 0.0) -> None:
        self.entries.append((question, frozenset(_ID.findall(question)) if self.scope_ids else frozenset(), answer, cost))
