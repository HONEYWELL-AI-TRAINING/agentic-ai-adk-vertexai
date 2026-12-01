# eval_retrieval.py: hit rate and MRR for each retrieval setting (Module 3 guide §3.5, H3)
"""Score the knowledge base's hybrid search on the gold set R01-R10.

Usage, from labs/module-03 with the course venv active:

    python eval_retrieval.py                 # the five settings below
    RANKER_MODEL=semantic-ranker-default-005 python eval_retrieval.py   # with the ranking API on Gemini

Offline (AGENT_MODEL=offline-stand-in) the embeddings and the re-ranker are stand-ins, so
the numbers check your code, not retrieval quality.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from service_desk_agent import kb  # noqa: E402

GOLD = [json.loads(line) for line in (HERE / "data" / "retrieval_gold.jsonl").read_text().splitlines()]
K = 5

SETTINGS = {                       # name: keyword arguments for kb.hybrid_search
    "vector only":         dict(w_vec=1.0, w_kw=0.0),
    "keyword only":        dict(w_vec=0.0, w_kw=1.0),
    "hybrid 1:1":          dict(w_vec=1.0, w_kw=1.0),
    "hybrid 1:0.5":        dict(w_vec=1.0, w_kw=0.5),
    "hybrid 1:1 + rerank": dict(w_vec=1.0, w_kw=1.0, rerank_top=20),
}


def hit_rate_and_mrr(runs: list[tuple[list[str], set[str]]], k: int = K) -> tuple[float, float]:
    """Hit rate@k: share of queries with a gold document in the top k. MRR@k: mean of 1/rank of the first one."""
    hits = reciprocal_ranks = 0.0
    for ranked, gold in runs:
        for rank, doc_id in enumerate(ranked[:k], start=1):
            if doc_id in gold:
                hits += 1
                reciprocal_ranks += 1 / rank
                break
    return hits / len(runs), reciprocal_ranks / len(runs)


async def score(kwargs: dict, gold: list[dict] = GOLD) -> tuple[float, float, list[str]]:
    """(hit rate@K, MRR@K, IDs of the queries that missed) for one setting."""
    runs, misses = [], []
    for case in gold:
        rows = await kb.hybrid_search(case["query"], top=K, **kwargs)
        ranked = [r["doc_id"] for r in rows]
        runs.append((ranked, set(case["gold"])))
        if not set(ranked[:K]) & set(case["gold"]):
            misses.append(case["id"])
    hit_rate, mrr = hit_rate_and_mrr(runs)
    return hit_rate, mrr, misses


async def main() -> None:
    for name, kwargs in SETTINGS.items():
        hit_rate, mrr, misses = await score(kwargs)
        note = f"   misses {', '.join(misses)}" if misses else ""
        print(f"{name:<22} hit@{K} {hit_rate:.2f}   MRR@{K} {mrr:.2f}{note}")


if __name__ == "__main__":
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
    os.environ.setdefault("AGENT_MODEL", "offline-stand-in")
    if os.environ["AGENT_MODEL"].startswith("offline-") and not os.environ.get("RANKER_MODEL"):
        os.environ["RANKER_MODEL"] = "offline-ranker"       # so the + rerank row is not a no-op offline
    asyncio.run(main())
