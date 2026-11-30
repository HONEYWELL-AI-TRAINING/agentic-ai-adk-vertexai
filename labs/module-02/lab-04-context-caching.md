# Lab 04 — Measure context caching on and off

| | |
| --- | --- |
| **Level** | Intermediate (extension) |
| **Duration** | ~20 minutes |
| **Covers** | H3 (measure Vertex AI context caching on and off for cost and latency) |
| **Guide sections** | §4.1 (cost formula) · §7.5 · §8.1 · §9.3 |
| **Notebook** | [`notebooks/lab-04-context-caching.ipynb`](notebooks/lab-04-context-caching.ipynb) · solution in [`solutions/`](solutions/lab-04-context-caching.ipynb) |
| **You will need** | Labs 01–03 (`CONTEXT_POLICY.md` from Lab 03 Part 5); Gemini for Part 3 (offline prints representative output) |

## Learning objectives

By the end of this lab you will be able to:

1. Size the prefix ADK can put in an explicit cache, and compare it with the model's minimum.
2. Measure cached tokens, cost and latency with `ContextCacheConfig` off and on.
3. Explain why caching makes the naive agent cheaper but not better.
4. Compute how many reuses pay for an explicit cache's storage.
5. Record a caching decision, with evidence, in the context policy.

---

## Part 1 — What a cache could hold (5 min)

Caching does not shrink the context: it lowers the price, and usually the latency, of re-sending an
**identical prefix** (guide §7.5). ADK's explicit cache holds the system instruction, the tool
declarations and every content before the last run of user contents. Gemini 3 and 4 models will not
cache fewer than 4,096 tokens.

```python
# (notebook)
def cacheable_prefix(request) -> int:
    """Tokens ADK would put in an explicit cache (a private ADK method, used here only to look)."""
    count = GeminiContextCacheManager._find_count_of_contents_to_cache(None, request.contents)
    return measure.breakdown(request.model_copy(update={"contents": request.contents[:count]}))["total"]
```

**Expected output (offline):**

```
A_naive      request 61,348 tokens; cacheable prefix 61,338 (above the 4,096-token minimum)
C_compacted  request  4,650 tokens; cacheable prefix  4,498 (above the 4,096-token minimum)
```

The naive request is almost all stable prefix: the thread only grows at the end. The compacted request
is small, and only just above the minimum.

```mermaid
flowchart TD
    Q1{"Large part of every<br/>request identical?"} -->|no| NO["Caching cannot help:<br/>compress first"]
    Q1 -->|yes| Q2{"Prefix above the model's<br/>minimum (4,096 tokens)?"}
    Q2 -->|no| NO
    Q2 -->|yes| Q3{"Gemini 4 model?"}
    Q3 -->|yes| IMP["Implicit caching only:<br/>stable prefix first"]
    Q3 -->|no| Q4{"Reused enough<br/>within the TTL?"}
    Q4 -->|yes| EXP["Explicit cache:<br/>ContextCacheConfig"]
    Q4 -->|no| IMP

    style Q1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q3 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q4 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style NO fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style IMP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style EXP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

## Part 2 — Caching on and off in ADK (8 min)

`build_app(..., cache=True)` sets `context_cache_config=caching`, which is
`ContextCacheConfig(min_tokens=4096, ttl_seconds=900, cache_intervals=10)`. ADK compares `min_tokens`
with the **previous** request's prompt tokens, so the first call of a session is never cached. It
creates the cache on a later call and reuses it while the prefix's fingerprint matches, for up to 10
invocations.

| | Implicit caching | Explicit caching |
| - | ---------------- | ---------------- |
| Enabled | By default, every project | When a cache is created (here, by ADK) |
| Discount on cached input | 90% | 90% on Gemini 2.5 and later |
| Storage charge | None | Yes, for the cache's lifetime |
| Gemini 4 models | Yes | **Not supported**: `ContextCacheConfig` has no effect |

**Expected output (offline):**

```
A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755  latency 2.3s  failed C03,C04,C05
C_compacted       correct 5/5  prompt tokens   83,551  largest request 47,270  cost $0.0857  latency 0.7s
A_naive+cache     correct 2/5  prompt tokens  474,309  cached  342,860  ...  cost $0.1669  latency 1.0s  failed C03,C04,C05
C_compacted+cache correct 5/5  prompt tokens   83,551  cached   25,038  ...  cost $0.0631  latency 0.6s

arm                cached share  relative cost  probes
A_naive                      0%            100     2/5
C_compacted                  0%             18     5/5
A_naive+cache               72%             35     2/5
C_compacted+cache           30%             13     5/5
```

| Observation | Why |
| ----------- | --- |
| A + cache: 35% of the cost, same 2/5 probes | The model still reads 60,000 tokens per call; only the price changed |
| C without cache already costs 18% | Compression removed tokens, and quality went up |
| C + cache saves a little more | Its prefix is just above the minimum and is reused between compactions |
| Latency falls with cached tokens | Offline the stand-in sleeps per uncached token; on Gemini, measure it |

On Gemini, the *off* rows may show cached tokens too, because implicit caching is on by default.
On a Gemini 4 model the *+cache* rows match the *off* rows: explicit caching is not supported.

> **Engineering takeaway:** Caching made the naive agent cheaper but not better. Compression made it
> cheaper *and* better. Caching is a pricing tool for context you have decided to keep.

> **Common trap:** Expecting caching and compression savings to add up. Each compaction replaces the
> start of the history, which changes the prefix, so the cache misses and is rebuilt. Masking older
> results changes it too, which is why `enforce_budget` masks only when the request is over budget.

## Part 3 — An explicit cache with the raw SDK (4 min)

`cache_check.py` (guide §9.3) caches the payments-api runbook, asks two questions against it, and
deletes the cache, because storage is billed until it expires or is deleted. It needs Gemini; offline,
the cell prints representative output instead.

```bash
# (terminal) - from labs/module-02, on Gemini
python cache_check.py
```

**Representative output on `gemini-3.5-flash`:**

```
prompt=7,1xx cached=7,0xx  'The runbook says to raise the readiness timeout ...'
prompt=7,1xx cached=7,0xx  'A rollback is a change: the release manager runs ...'
```

`prompt_token_count` **includes** the cached tokens; `cached_content_token_count` is the part served
from the cache (guide §4.2).

## Part 4 — Decide, and record the decision (3 min)

An explicit cache pays for itself only if enough calls read it within its TTL. Implement the
break-even:

```python
# (notebook) TODO
def reuses_to_break_even(prefix_tokens: int, price_in_per_mtok: float, storage_per_mtok_hour: float,
                         ttl_hours: float, discount: float = 0.90) -> float:
    """How many calls must read a cached prefix within one TTL to pay for storing it."""
    # TODO: return the storage cost divided by the saving per reuse
    raise NotImplementedError("Lab 04 Part 4: implement reuses_to_break_even()")
```

The check cell tests it on fixed numbers. Set `STORAGE_PER_MTOK_HOUR` from the pricing page (the
value in the notebook is a placeholder).

**Expected output (offline, placeholder prices):**

```
A cache pays for itself after 0.28 reuses within its 15-minute TTL. Both costs grow with the prefix, so its size cancels out.

A_naive+cache       7 model calls read the cache (pays); prompt tokens 474,309
C_compacted+cache   6 model calls read the cache (pays); prompt tokens 83,551
```

The last cell writes the caching row of `CONTEXT_POLICY.md` from your numbers. **Expected output
(offline):**

```
| Caching | On (min_tokens 4,096, TTL 900 s): the engineered agent's prefix is just above the minimum and is reused between compactions; each compaction forces a new cache, so re-measure after policy changes | Lab 04: arm A cost 35% with caching, same probes (2/5); arm C cost 74% with caching, cached share 30% |
```

If arm C's saving is under 10%, the cell records *Off* instead. On a Gemini 4 model it will be *Off*,
which is correct: rely on implicit caching and keep the prefix stable.

---

## Checkpoint questions

<details>
<summary>1. Why is the first model call of a session never served from ADK's explicit cache?</summary>

ADK compares `min_tokens` with the previous request's prompt token count, and the first call has no
previous request. It creates the cache once a later call confirms the prefix is stable and large enough.
</details>

<details>
<summary>2. The naive agent with caching costs less than the compacted agent without it in some setups. Would you ship it?</summary>

No. It still fails the middle probes, because the model reads the same 60,000 tokens: caching changes
the price, not what the model attends to. Ship the compacted agent, and cache it if its prefix is large
and stable enough.
</details>

<details>
<summary>3. Why does the break-even not depend on the prefix size?</summary>

Both the storage cost and the saving per reuse are proportional to the number of cached tokens, so the
size cancels out. What matters is the ratio of storage price times TTL to the discounted input price,
and how often the prefix is actually reused within the TTL.
</details>

<details>
<summary>4. Your model moves to Gemini 4. What changes in the policy?</summary>

Explicit caching is not supported, so `ContextCacheConfig` has no effect (ADK logs that once). Only
implicit caching applies: keep the static instruction and tools first and unchanged, put dynamic
content last, and measure `cached_content_token_count` to confirm hits.
</details>

<details>
<summary>5. What would make caching clearly worth it for the Service Desk Agent?</summary>

A large, stable reference in the prefix, reused across many calls: for example, a pack of core
runbooks of tens of thousands of tokens cached in front of a compacted conversation (guide §8.1).
Measure C03 and C04 with and without it: a cached document is cheap, but it still costs attention.
</details>

---

## Clean up

`cache_check.py` deletes its cache. ADK's caches expire after their TTL (15 minutes here). Keep
`outputs/m02_caching.jsonl` with the other outputs for Module 12.

**Next module:** *Module 3 — Agentic RAG*, which turns `search_runbook`'s keyword match into a retrieval
tool the agent chooses to call. It routes questions across the knowledge base, tickets and live tools,
grades what it retrieves, and measures hit rate and MRR against plain RAG.
