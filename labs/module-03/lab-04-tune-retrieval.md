# Lab 04 — Tune retrieval: hybrid weighting and the re-ranker

| | |
| --- | --- |
| **Level** | Intermediate (extension) |
| **Duration** | ~25 minutes |
| **Covers** | H3 (tune hybrid-search weighting and the re-ranker; record hit rate and MRR) |
| **Guide sections** | §3.2 · §3.4 · §3.5 · §8.3 |
| **Notebook** | [`notebooks/lab-04-tune-retrieval.ipynb`](notebooks/lab-04-tune-retrieval.ipynb) · solution in [`solutions/`](solutions/lab-04-tune-retrieval.ipynb) |
| **You will need** | Lab 03's `RETRIEVAL.md`. On Gemini, `RANKER_MODEL` set to a pinned ranking model and the Discovery Engine API enabled; offline, the notebook uses a re-ranker stand-in. |

## Learning objectives

By the end of this lab you will be able to:

1. Score retrieval settings with hit rate@5 and MRR@5 on a gold set.
2. Break MRR down by query kind to see which half of hybrid search serves which questions.
3. Tune one parameter at a time, and tell a real difference from noise on ten queries.
4. Measure a re-ranker's lift against its cost per search.
5. Record a retrieval decision, with its evidence, in `RETRIEVAL.md`.

---

## Part 1 — The baseline table (5 min)

`eval_retrieval.py` runs each setting over R01–R10 through `kb.hybrid_search` (guide §3.5):

```python
# eval_retrieval.py (excerpt)
SETTINGS = {                       # name: keyword arguments for kb.hybrid_search
    "vector only":         dict(w_vec=1.0, w_kw=0.0),
    "keyword only":        dict(w_vec=0.0, w_kw=1.0),
    "hybrid 1:1":          dict(w_vec=1.0, w_kw=1.0),
    "hybrid 1:0.5":        dict(w_vec=1.0, w_kw=0.5),
    "hybrid 1:1 + rerank": dict(w_vec=1.0, w_kw=1.0, rerank_top=20),
}
```

**Expected (offline, in-memory knowledge base, offline re-ranker):**

```
vector only            hit@5 0.80   MRR@5 0.70   misses R02, R05
keyword only           hit@5 1.00   MRR@5 0.72   misses -
hybrid 1:1             hit@5 0.90   MRR@5 0.73   misses R02
hybrid 1:0.5           hit@5 0.80   MRR@5 0.68   misses R02, R05
hybrid 1:1 + rerank    hit@5 1.00   MRR@5 0.86   misses -
```

With `KB_DSN` (PostgreSQL full-text search), keyword only scores `0.80 / 0.65` and misses R03 and
R06, and `+ rerank` reaches `1.00 / 0.78`. Representative numbers with Gemini embeddings and the
ranking API are in guide §3.5: the same shape, with the vector half stronger on paraphrases.

Reciprocal Rank Fusion scores each document by rank, not by raw score, so you never normalise
cosine distances against `ts_rank_cd` values:

> RRF score(d) = Σ over rankings r of w_r / (k + rank_r(d)), with k = 60

## Part 2 — Where each half wins: MRR by query kind (TODO, 6 min)

Complete `mrr_by_kind`: group the queries by `kind`, and average 1 / rank of the first gold document
in the top k (0 when none is there).

```python
# (notebook) TODO
def mrr_by_kind(cases: list[dict], ranked: dict[str, list[str]], k: int = 5) -> dict[str, float]:
    """MRR@k for each query kind."""
    raise NotImplementedError("Lab 04 Part 2: implement mrr_by_kind()")
```

The check cell tests it on fixed data (`{"x": (1 + 1/3) / 2, "y": 0.0}`), then prints the table.

**Expected (offline):**

```
✅ Part 2 check passed

MRR@5 by kind   error code  identifier  paraphrase   procedure
vector only           1.00        0.00        0.88        0.83
keyword only          1.00        0.62        0.61        0.83
hybrid 1:1            1.00        0.25        0.83        0.83
```

| Reading | What it means |
| ------- | ------------- |
| Vector only scores 0.00 on identifiers | Embeddings blur short codes such as `POL-004` and `INC-1964` |
| Keyword only is weaker on paraphrases | "who do I call when checkout is down" shares few words with the escalation section |
| Hybrid keeps the paraphrase strength but halves the identifier score | Fusion averages ranks: a document that only one half finds is diluted by the other half's noise |

The per-kind view tells you what to fix: identifiers need either more keyword weight or a re-ranker,
not a better embedding model.

## Part 3 — One thing at a time (6 min)

Sweep the keyword weight, then the number of candidates per half, then `rrf_k`, holding the others at
their defaults (1 : 1, 20, 60). Record the rows in `templates/retrieval-tuning-worksheet.md`.

**Expected (offline):**

```
vector 1 : keyword 0.5   hit@5 0.80   MRR@5 0.68   misses R02, R05
vector 1 : keyword 1.0   hit@5 0.90   MRR@5 0.73   misses R02
vector 1 : keyword 1.5   hit@5 0.90   MRR@5 0.73   misses R02
vector 1 : keyword 2.0   hit@5 0.90   MRR@5 0.73   misses R02
candidates 5             hit@5 0.90   MRR@5 0.73   misses R02
candidates 40            hit@5 0.90   MRR@5 0.72   misses R02
rrf_k 10                 hit@5 0.90   MRR@5 0.73   misses R02
rrf_k 120                hit@5 0.90   MRR@5 0.73   misses R02
```

Below 1 : 1 the keyword half loses R05; above it, nothing changes on these ten queries. The other
parameters move MRR by at most 0.01 offline (on PostgreSQL, 5 candidates reached 0.83: one query
moved up two places). On ten queries a difference of one rank on one query is 0.05 or less of MRR.

> **Common trap:** Tuning on the gold set you report. Ten queries are enough to see that hybrid beats
> either half, and far too few to choose between 1:1.5 and 1:2. Hold some queries back, or treat small
> differences as ties (guide §8.3).

## Part 4 — The re-ranker: lift against cost (5 min)

A re-ranker reads the query and each candidate together, like a cross-encoder, so it runs on the top
20 and not the corpus (guide §3.4). On Google Cloud that is the ranking API:

```python
# service_desk_agent/kb.py (excerpt)
client = discoveryengine.RankServiceAsyncClient()
request = discoveryengine.RankRequest(
    ranking_config=client.ranking_config_path(project=..., location="global", ranking_config="default_ranking_config"),
    model=model, query=query, top_n=len(rows),
    records=[discoveryengine.RankingRecord(id=str(i), title=r["title"], content=r["body"]) for i, r in enumerate(rows)],
)
```

**Expected (offline; the times are the stand-in's, not the API's):**

```
hybrid 1:1                   hit@5 0.90   MRR@5 0.73      2.8 ms per search
hybrid 1:1 + rerank top 20   hit@5 1.00   MRR@5 0.86      5.5 ms per search
```

The re-ranker fixes R02: the policy's title is *Service desk automation is read-only*, and the
re-ranker reads each candidate whole, so the document that *is* POL-004 beats the ones that mention
it. On Gemini, time the real call: the ranking API's documentation describes its latency as under 100
ms, against 1–2 s for an LLM re-ranker.

| Ranking API fact | Value |
| ---------------- | ----- |
| Models | `semantic-ranker-default-005`, `semantic-ranker-fast-005`, the 004 pair, and `@latest` aliases |
| Records per request | Up to 1,000, each with `id`, `title` and `content` |
| Score | 0 to 1, higher is more relevant |
| Prerequisite | The Discovery Engine API on the project |

> **Production baseline:** Pin a versioned model in `RANKER_MODEL` for anything you measure, because
> `@latest` moves under you.

## Part 5 — Decide, and record it (TODO, 3 min)

```python
# (notebook) TODO
CHOSEN = None    # e.g. dict(w_vec=1.0, w_kw=1.0, rerank_top=20)
REASON = ""      # the numbers that justify it, and what it costs per search
```

The check cell scores `CHOSEN`, expects its MRR@5 to be at least hybrid 1:1's, and writes the fusion
and re-ranker rows, the table and your reason into `RETRIEVAL.md`.

**Expected (offline, the reference decision):**

```
✅ the chosen setting's MRR@5 (0.86) is at least hybrid 1:1's (0.73)

| Setting | hit@5 | MRR@5 |
| ------- | ----- | ----- |
| vector only | 0.80 | 0.70 |
| keyword only | 1.00 | 0.72 |
| hybrid 1:1 | 0.90 | 0.73 |
| hybrid 1:0.5 | 0.80 | 0.68 |
| hybrid 1:1 + rerank | 1.00 | 0.86 |
| **chosen** | **1.00** | **0.86** |

## Decision

Hybrid 1:1 beats either half on hit rate, and re-ranking the top 20 lifts MRR@5 the most of any single
change, for one ranking call per search. Weight changes moved MRR by less than the noise on ten
queries, so the weights stay at 1:1.
```

`RETRIEVAL.md` records the decision; the agent's `search_knowledge` still calls `hybrid_search` with
its defaults. To ship the decision, change those defaults in `kb.py`, then rerun Q01–Q05 and B01–B15
(Lab 03 Part 5): a retrieval change is a change to the agent.

---

## Checkpoint questions

<details>
<summary>1. Keyword only has a higher hit rate than hybrid 1:1 offline. Why not ship keyword only?</summary>

Because the offline embedding stand-in is weak on meaning, and the corpus is small and shares words
with the queries. On PostgreSQL full-text search, keyword only already misses two paraphrases (R03,
R06); with Gemini embeddings the vector half wins paraphrases outright (guide §3.5). Hybrid is the
setting that degrades least when either half is weak.
</details>

<details>
<summary>2. Why does RRF use ranks instead of scores?</summary>

Cosine distances and `ts_rank_cd` values live on different scales that change with the query and the
corpus. Ranks are comparable without normalisation, and k = 60 damps the difference between rank 1 and
rank 2 so that agreement between the halves matters more than one half's top hit.
</details>

<details>
<summary>3. MRR by kind showed hybrid at 0.25 on identifiers. Would you fix it with more keyword weight or the re-ranker?</summary>

The sweep shows weight does not move R02, because the keyword half itself ranks the policy fourth. The
re-ranker reads each candidate whole and fixes it. Another production option is routing: an exact ID
in the query can go straight to a lookup by ID, with no ranking at all.
</details>

<details>
<summary>4. The re-ranker doubled the time per search offline. How do you decide whether it is worth it on Gemini?</summary>

Measure the real call's latency and price per search, then weigh them against the MRR lift and what
a lower-ranked gold document costs you: here, a wrong answer for a policy question. A lift from 0.73
to 0.86 for one fast call per search is usually worth it; a 0.02 change on ten queries is noise.
</details>

<details>
<summary>5. What would you add to R01–R10 before trusting these numbers?</summary>

More queries, held out from tuning; queries per kind in proportion to real traffic; queries with no
answer in the corpus (to measure what the grader should drop); and the trainer's real embeddings. Module
10 turns R01–R10 into regression tests next to B01–B15.
</details>

---

## Clean up

Keep `RETRIEVAL.md` and `outputs/m03_retrieval.json`. Fill in the results record in the
[module README](README.md#results-record).

**Next:** [Lab 05 — Multimodal RAG: parent documents and figures](lab-05-multimodal-rag.md) *(stretch)*
