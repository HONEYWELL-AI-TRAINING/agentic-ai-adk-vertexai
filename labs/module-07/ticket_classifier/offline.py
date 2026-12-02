"""Offline stand-ins for the contenders, so every lab runs without a model or a network (guide §6.1).

They are **not Gemini** and their accuracy is not a forecast. They exist so that the harness, the cost arithmetic and the
shape of the comparison can be demonstrated anywhere. Each plays one role:

* ``ZeroShotStandIn``: the prompted model. Matches the ticket against the category definitions, examples and two crisp
  house rules, because that is all a prompt can hold. Its token count is the real length of ``SYSTEM_PROMPTED``.
* ``FewShotStandIn``: a prompt that retrieves the k most similar past tickets as examples (in-context learning).
* ``AdapterClassifier``: a tuned model: the NumPy adapter from ``lora.py`` behind the short prompt.
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np

from . import features
from .classify import Prediction, count_tokens
from .lora import Adapter
from .taxonomy import CATEGORIES, CODES, SYSTEM_PROMPTED, SYSTEM_TUNED, ticket_prompt


class ZeroShotStandIn:
    name = "prompted, zero-shot (stand-in)"
    offline = True

    def __init__(self) -> None:
        docs = {c["code"]: set(features.tokens(" ".join([c["definition"], c["example"], c["code"].replace(".", " ").replace("_", " ")])))
                for c in CATEGORIES}
        df = Counter(tok for toks in docs.values() for tok in toks)
        self.idf = {tok: math.log(1 + len(docs) / n) for tok, n in df.items()}
        self.docs = docs

    def classify(self, ticket: dict) -> Prediction:
        text = (ticket["title"] + " " + ticket["description"]).lower()
        toks = set(features.tokens(text))
        scores = {code: sum(self.idf[t] for t in toks & doc) / math.sqrt(len(doc)) for code, doc in self.docs.items()}
        if any(k in text for k in ("rolls out", "rollout", "rolling out", "mid-rollout")) and "stuck" not in ticket["title"].lower():
            scores["deploy.rollout_stuck"] += 5                           # house rule R1, as a prompt can state it
        if ("disk" in text or "volume" in text) and "database" in text:
            scores["db.storage_full"] += 5                                # house rule R5
        code = max(scores, key=scores.get)
        i, o = count_tokens(SYSTEM_PROMPTED, ticket, code)
        return Prediction(code, code, None, i, o)


class FewShotStandIn:
    """k nearest past tickets as in-context examples; the label is their similarity-weighted vote."""

    offline = True

    def __init__(self, pool: list[dict], k: int = 5) -> None:
        self.k, self.pool = k, pool
        self.name = f"prompted, {k} retrieved examples (stand-in)"
        self.x = features.vectorise([ticket_prompt(t) for t in pool])

    def classify(self, ticket: dict) -> Prediction:
        sims = self.x @ features.vectorise([ticket_prompt(ticket)])[0]
        top = np.argsort(-sims)[: self.k]
        votes: Counter = Counter()
        for i in top:
            votes[self.pool[i]["category"]] += float(sims[i])
        code = votes.most_common(1)[0][0]
        shots = "".join(f"{ticket_prompt(self.pool[i])}\nCategory: {self.pool[i]['category']}\n\n" for i in top)
        i_tok, o_tok = count_tokens(SYSTEM_TUNED, ticket, code, shots)
        return Prediction(code, code, None, i_tok, o_tok)


class AdapterClassifier:
    """A tuned stand-in: the adapter behind the short system prompt the tuned Gemini model is trained on."""

    offline = True

    def __init__(self, name: str, adapter: Adapter) -> None:
        self.name, self.adapter = name, adapter

    def classify(self, ticket: dict) -> Prediction:
        code = CODES[int(self.adapter.predict(features.vectorise([ticket_prompt(ticket)]))[0])]
        i, o = count_tokens(SYSTEM_TUNED, ticket, code)
        return Prediction(code, code, None, i, o)


class NoisyTeacher:
    """A teacher that samples: with probability ``flip`` it answers with a neighbouring category, as a model at temperature > 0 can.

    Wrapping a stand-in with this is what gives the three-vote agreement filter in ``distill.py`` something to reject.
    """

    offline = True

    def __init__(self, base, flip: float = 0.08, seed: int = 0) -> None:
        import random

        self.base, self.flip, self.rng = base, flip, random.Random(seed)
        self.name = f"{base.name}, sampled"

    def classify(self, ticket: dict) -> Prediction:
        p = self.base.classify(ticket)
        if p.code and self.rng.random() < self.flip:
            siblings = [c for c in CODES if c.split(".")[0] == p.code.split(".")[0] and c != p.code]
            if siblings:
                code = self.rng.choice(siblings)
                return Prediction(code, code, None, p.input_tokens, p.output_tokens)
        return p
