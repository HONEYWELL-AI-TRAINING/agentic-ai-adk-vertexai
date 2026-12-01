# Lab 01 — Plain RAG baseline: the use case and the knowledge base

| | |
| --- | --- |
| **Level** | Beginner |
| **Duration** | ~25 minutes |
| **Covers** | H1 (use case) · H2 (the pre-built knowledge base) |
| **Guide sections** | §1 · §2.1 · §2.3 · §3.1–§3.2 · §3.5 · §8.1 · §8.2 Step 1 |
| **Notebook** | [`notebooks/lab-01-plain-rag-baseline.ipynb`](notebooks/lab-01-plain-rag-baseline.ipynb) · solution in [`solutions/`](solutions/lab-01-plain-rag-baseline.ipynb) |
| **You will need** | The Module 2 labs (or its `solutions/`), the course venv with the Module 3 packages, a repo-root `.env`. `KB_DSN` is optional: without it the knowledge base is an in-memory copy. |

## Learning objectives

By the end of this lab you will be able to:

1. Record a regression baseline before you change an agent.
2. Explain why a RAG chain fails on a question that needs change records and live state.
3. Describe what the pre-built knowledge base holds, and why change records are not embedded.
4. Show the AND trap in full-text search, and why hybrid search uses the OR form.
5. Read hit rate@5 and MRR@5, and name the kind of query each search half misses.

---

## Part 1 — Carry the Module 2 Solution Build forward (4 min)

This folder starts from the Module 2 reference package and adds the Module 3 files. The first cell
compares the two packages:

```python
# (notebook)
files = sorted(p.name for p in PKG.glob("*.py"))
new = [f for f in files if not (M02 / f).exists()]
changed = [f for f in files if (M02 / f).exists() and not filecmp.cmp(PKG / f, M02 / f, shallow=False)]
```

**Expected:**

```
Carried forward unchanged: 9 files
Changed: __init__.py, _offline.py
New in Module 3: _offline_rag.py, agent_m03.py, citations.py, figures.py, grading.py, kb.py, plain_rag.py, rag_tools.py
```

`__init__.py` now exposes `agent_m03.app`, so `adk web` serves the Module 3 agent. `_offline.py`
gained the Module 3 stand-in rules. Everything else is Module 2's code, unchanged.

Then record the regression baseline: the frozen B01–B15 on the Module 2 memory agent.

```bash
# (notebook) - the cell runs this from labs/module-03
python run_benchmark.py --agent memory --label m02
```

**Expected (offline):**

```
Running 15 cases on offline-stand-in with the memory agent (your package)
success 15/15   {'success': 15}
Wrote outputs/m03_bench_m02.jsonl
```

Lab 03 compares the Solution Build with this file. A regression there is a blocker.

## Part 2 — The use case through a RAG chain (6 min)

The chain is your code deciding that every turn retrieves, with the user's words, from one index
(guide §2.1):

```python
# service_desk_agent/plain_rag.py (excerpt)
async def plain_rag(question: str, k: int = 5) -> dict:
    rows = await kb.hybrid_search(question, top=k)              # the raw question, one source, no filters
    context = "\n\n".join(f"[{r['doc_id']}] {r['body'][:1200]}" for r in rows)
    llm = LLMRegistry.new_llm(os.environ["AGENT_MODEL"])
    ...
```

`LLMRegistry.new_llm` resolves `AGENT_MODEL` the way an agent does, so the chain runs on Gemini or
on the offline stand-in without a code change. Run the use case's five questions (`data/rag_questions.jsonl`)
through it:

```python
# (notebook)
chain = [await rag_eval.run_plain(q) for q in QUESTIONS]
rag_eval.print_rows(chain)
```

**Expected (offline):**

```
Q01 plain    ❌ calls=1+0g tokens= 1,291  tools=hybrid_search
    payments-api authorises and settles card payments for checkout and for the month-end [RB:payments-api#service-
Q02 plain    ✅ calls=1+0g tokens=   944  tools=hybrid_search
    Fix: add a startupProbe that covers the measured start-up time, or raise readinessProbe timeoutSeconds and ini
Q03 plain    ❌ calls=1+0g tokens= 1,162  tools=hybrid_search
Q04 plain    ❌ calls=1+0g tokens=   922  tools=hybrid_search
Q05 plain    ❌ calls=1+0g tokens= 1,161  tools=hybrid_search
    The context does not contain the answer.

Q01 retrieved: RB:payments-api#service-overview, RB:payments-api#rollback, RB:payments-api#deployments-and-rollout, RB:payments-api#dashboards-and-alerts, RB:payments-api#cache-warm-up
```

A row is ✅ when the answer mentions the expected IDs, the right tools ran (none for Q05), and the
citations hold.

| ID | Question | Why the chain fails, or does not |
| -- | -------- | -------------------------------- |
| Q01 | Is the payments outage related to last night's change? | Five runbook sections about payments-api, none with a time; "last night" is not something an index matches |
| Q02 | What does KB-0207 recommend for readiness probe timeouts? | ✅ One document answers it, in one call |
| Q03 | Is payments-api healthy right now? | Live state is not a document |
| Q04 | Who approved the fix for INC-2041? | The truth is a change record (CR-3318, waiting for CAB approval); the chain quotes a fix instead |
| Q05 | Thanks, that's all for now. | It retrieves anyway |

Now the trainer's demo, run from your notebook: the same questions through the **reference**
Solution Build in `solutions/`.

```bash
# (notebook) - the cell runs this from labs/module-03
python run_rag_benchmark.py --mode agentic --solution
```

**Expected (offline):**

```
Q01 agentic  ✅ calls=5+2g tokens=10,858  tools=search_changes,run_diagnostic,search_knowledge
    Very likely yes: DEP-8812 (payments-api release (cache warm-up, ledger schema migration)) started at 00:40, an
Q02 agentic  ✅ calls=2+1g tokens= 5,024  tools=search_knowledge
Q03 agentic  ✅ calls=2+0g tokens= 3,127  tools=run_diagnostic
Q04 agentic  ✅ calls=2+1g tokens= 3,475  tools=search_changes
Q05 agentic  ✅ calls=1+0g tokens= 1,520  tools=no tools
agentic: {'correct': 5, 'of': 5, 'model_calls': 16, 'prompt_tokens': 24004}  -> outputs/m03_rag_agentic.jsonl
```

`5+2g` means five agent model calls plus two grader calls. The agent is right more often, and it
costs more: 16 model calls for the five questions against the chain's 5. Q02 costs three calls for
the same answer the chain gave in one. Labs 02–03 build this agent; guide §7.1 routes the cheap
questions away.

```mermaid
flowchart LR
    Q["Q01"] --> C["Chain:<br/>embed the question,<br/>top 5 from one index"]
    C --> A1["Runbook sections<br/>no times, no state"]
    Q --> AG["Agent: route each fact"]
    AG --> CH["search_changes<br/>last night's window"]
    AG --> LV["run_diagnostic<br/>state now"]
    AG --> KN["search_knowledge<br/>probe keywords"]
    CH --> ANS["DEP-8812, not CR-3309<br/>or CR-3318, with sources"]
    LV --> ANS
    KN --> ANS

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style A1 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style CH fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LV fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style KN fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style ANS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

> **Common trap:** Assuming retrieval prevents hallucination. Retrieval only changes what the model
> reads. When nothing relevant comes back, the chain still answers, now with a citation that makes the
> answer look grounded (guide §2.1).

## Part 3 — The pre-built knowledge base (5 min)

With `KB_DSN` set, the knowledge base is PostgreSQL with pgvector: a `kb_chunks` table with a
768-dimension `embedding`, a generated `tsvector` and the metadata filters use, plus a
`change_records` table that is filtered, never embedded (guide §3.1). The trainer loads it once with
`python load_kb.py`. Without `KB_DSN`, `kb.py` builds the same chunks in memory.

```python
# (notebook)
docs, chunks = await kb.chunk_count()
print(f"{docs} documents as {chunks} chunks:", dict(Counter(d["source"] for d in corpus)))
```

**Expected:**

```
18 documents as 42 chunks: {'runbook': 8, 'kb': 5, 'postmortem': 2, 'policy': 3}

KB-0207's first chunk, as indexed:
Readiness probe timeouts on cold start
Article KB-0207. Symptoms: pods never become Ready after a rollout. ...

Change records (filtered, not embedded):
  CR-3301  payments-api      20 Nov 21:00  completed
  DEP-8807 orders-api        26 Nov 14:00  completed
  CR-3309  postgres-payments 27 Nov 22:10  completed
  DEP-8812 payments-api      28 Nov 00:40  stalled at 0/3 ready since 00:55
  CR-3318  payments-api      28 Nov 03:05  waiting for CAB approval
```

| Decision | Choice | Why |
| -------- | ------ | --- |
| Chunking | Split at blank lines, about 1,200 characters, title on every chunk | A chunk such as a settings table is meaningless without its section |
| Embeddings | `EMBED_MODEL` (`gemini-embedding-001`), 768 dimensions, document and query task types | Below HNSW's 2,000-dimension limit; asymmetric retrieval |
| Change records | Not embedded | Exact times and statuses matter more than meaning: "waiting for CAB approval" is not live |
| Two back ends | pgvector with `KB_DSN`, in-memory without it | The same chunks and fusion; offline labs need no database |

> **Common trap:** Calling `register_vector_async` on a database without the extension. psycopg
> raises `ProgrammingError: vector type not found in the database`. `load_kb.py` creates the schema
> over a plain connection first, and on Cloud SQL the trainer creates the extension once.

## Part 4 — Three queries, and the AND trap (5 min)

Search with a paraphrase, an identifier and the raw use-case question, and count how many chunks
the keyword half matches when the words are ANDed or ORed (guide §3.2):

```python
# (notebook)
for kind, query in QUERIES.items():
    rows = await kb.hybrid_search(query, top=5)
    and_n, or_n = await kb.keyword_matches(query, or_terms=False), await kb.keyword_matches(query)
```

**Expected (offline, in-memory knowledge base):**

```
paraphrase: "pods won't come up after we ship"   keyword matches: AND 0, OR 26 of 42
   0.0328  KB-0207
   0.0313  RB:payments-api#readiness-and-startup-probes
   ...
identifier: 'POL-004'   keyword matches: AND 4, OR 6 of 42
   0.0318  POL-007
   0.0315  POL-011
   0.0164  KB-0207
   0.0164  KB-0112
   0.0159  RB:payments-api#rollback
raw question: "Is the payments outage related to last night's change?"   keyword matches: AND 0, OR 38 of 42
   0.0325  RB:payments-api#service-overview
   0.0323  RB:payments-api#rollback
   ...
```

With `KB_DSN` (real PostgreSQL full-text search) the OR counts are 11 and 39 and the order shifts
slightly; the AND counts are the same.

| What you see | Why |
| ------------ | --- |
| The raw question matches **0** chunks with AND | `plainto_tsquery` ANDs every word: `'payment' & 'outag' & 'relat' & 'last' & 'night' & 'chang'` |
| The OR form matches nearly everything | Ranking does the work, so the keyword half contributes again |
| The paraphrase finds KB-0207 first | The vector half matches meaning ("won't come up" ≈ "never become Ready") |
| POL-004 itself is missing from the top five | Vectors blur identifiers, and keyword search ranks the documents that *mention* POL-004 most. Lab 04's re-ranker fixes it |

> **Common trap:** Feeding the whole question to `plainto_tsquery`. The keyword half of hybrid
> search silently contributes nothing, and nobody notices because the vector half still returns
> something. Better still, have the agent search with keywords (Lab 02).

## Part 5 — Hit rate and MRR, a fast recap (5 min)

Score the retriever on its own on the gold set `data/retrieval_gold.jsonl` (R01–R10), with
`eval_retrieval.py` (guide §3.5):

| Metric | Definition | Reads as |
| ------ | ---------- | -------- |
| Hit rate@5 | Share of queries with a gold document in the top 5 | Did the answer reach the prompt at all? |
| MRR@5 | Mean of 1 / rank of the first gold document (0 if none) | How high did it rank? |

**Expected (offline, in-memory knowledge base):**

```
vector only    hit@5 0.80   MRR@5 0.70   misses R02, R05
keyword only   hit@5 1.00   MRR@5 0.72   misses -
hybrid 1:1     hit@5 0.90   MRR@5 0.73   misses R02

Query kinds: R01=paraphrase, R02=identifier, R03=procedure, R04=error code, R05=identifier, ...
```

With `KB_DSN`, keyword only scores `0.80 / 0.65` and misses R03 and R06, two paraphrases: the
textbook pattern. The vector half misses the identifier queries R02 (`POL-004`) and R05
(`INC-1964`). Offline, the embedding stand-in drops identifiers on purpose, as real embedding models
blur them. Representative results with Gemini embeddings are in guide §3.5.

> **Production baseline:** Measure retrieval separately from answers. A wrong answer with a hit
> rate of 1.0 is a generation problem; with a hit rate of 0.6 it is a retrieval problem, and no
> prompt will fix it.

---

## Checkpoint questions

<details>
<summary>1. The chain answered Q01 with a citation. Why is that worse than "I don't know"?</summary>

The citation makes an unsupported answer look grounded. The chain retrieved five runbook sections
about payments-api, none of which says what changed last night, and the prompt told the model to
answer from the context. A reader sees `[RB:payments-api#service-overview]` and trusts it.
</details>

<details>
<summary>2. Why are change records a table you filter instead of chunks you embed?</summary>

Their value is in exact fields: start time, end time and status. Similarity ignores all three, so a
vector search would return CR-3318 for "last night's change" although it is waiting for approval and
not live. A time window and a status check answer the question exactly.
</details>

<details>
<summary>3. The raw question matched 0 chunks in keyword search. Why did hybrid search still return five?</summary>

The vector half always returns its nearest neighbours, so the fused list is just the vector list.
The failure is silent: hybrid search degrades to vector-only, which is why the lab's SQL ORs the
terms and why the agent should search with keywords.
</details>

<details>
<summary>4. Vector only misses R02 and R05. What do those queries have in common, and what fixes them?</summary>

Both are identifiers (`POL-004`, `INC-1964`). Embedding models treat short codes as near-noise, while
keyword search matches them exactly. Hybrid search recovers R05 here; R02 still needs the re-ranker
(Lab 04), because the documents that mention POL-004 outrank the policy itself.
</details>

<details>
<summary>5. The agent costs 16 model calls for the five questions against the chain's 5. When is the chain the right choice?</summary>

When questions are lookups in one corpus, like Q02, and traffic must be predictable in cost and
latency. Use the agent when answers need several sources, live state or a follow-up search, and
route between the two by question complexity (guide §7.1).
</details>

---

## Clean up

Keep `outputs/m03_bench_m02.jsonl`: Lab 03 compares the Solution Build with it. Nothing else to do.

**Next:** [Lab 02 — Route across sources: retrieval as tools](lab-02-route-across-sources.md)
