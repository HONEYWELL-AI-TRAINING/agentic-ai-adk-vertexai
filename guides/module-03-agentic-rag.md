# Module 3 — Agentic RAG

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6 · 8 hours)
> **Duration:** 2.5 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. This module covers "agentic RAG": retrieval as tools the Service Desk Agent chooses, with source routing, graded chunks and a citation self-check, built in ADK and read again as a LangGraph graph. Module 2 covered engineered context and long-term memory; Module 4 covers durable workflows with human interrupts.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [From RAG chain to agentic RAG](#2-from-rag-chain-to-agentic-rag)
3. [Retrieval quality: hybrid search, re-ranking, metadata filters, hit rate and MRR](#3-retrieval-quality-hybrid-search-re-ranking-metadata-filters-hit-rate-and-mrr)
4. [Query planning: rewriting and routing across sources](#4-query-planning-rewriting-and-routing-across-sources)
5. [Self-correcting retrieval: grading, re-querying and answer verification](#5-self-correcting-retrieval-grading-re-querying-and-answer-verification)
6. [Knowledge plus live data, with sources for both: ADK and LangGraph](#6-knowledge-plus-live-data-with-sources-for-both-adk-and-langgraph)
7. [Stretch: adaptive RAG, parent-document and multi-vector retrieval](#7-stretch-adaptive-rag-parent-document-and-multi-vector-retrieval)
8. [Hands-on lab: agentic RAG on the payments outage](#8-hands-on-lab-agentic-rag-on-the-payments-outage)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 2 — Context Engineering & Memory](./module-02-context-engineering-memory.md).
> This module assumes the Module 2 memory agent and its context policy (Module 2 §7.3), callbacks and plugins as context hooks (Module 2 §7.4),
> ADK 2.x graph workflows with routes (Module 1 §5.2) and the frozen B01–B15 benchmark (Module 1 §8). It replaces Module 2's keyword
> `search_runbook` with retrieval the agent plans, routes, grades and cites.

---

## 1. Why this module matters

At 07:40 UTC on Saturday 28 November, an engineer on the payments-platform team asks the Service Desk Agent: _"Is the payments outage related to last night's change?"_ The answer lives in three different kinds of source. The change records say what changed overnight: the DEP-8812 release started at 00:40, CR-3309 patched a postgres-payments replica at 22:10, and CR-3318 is a fix that is still waiting for approval. The live diagnostics say what is happening now: the rollout is stalled at 0/3 ready pods and every dependency is within its SLO. The knowledge base says why: a readiness timeout shorter than start-up (KB-0207, the runbook's probe section).

A **RAG chain** embeds the question, pulls the five most similar chunks from one index and answers from them. It cannot see change records or live state, and "last night" means nothing to a vector index. **Agentic RAG** turns retrieval into tools the agent chooses: it resolves "last night" into a UTC window, asks each source the part of the question that source can answer, throws away chunks that do not help, and checks that every claim in its answer points at evidence it actually retrieved.

The deliverable is the **Solution Build's agentic RAG step**: the Module 2 memory agent with source-routed retrieval tools over the pre-built pgvector knowledge base, a grading step, a bounded re-query, and a citation self-check, measured against plain RAG on the benchmark.

```mermaid
flowchart LR
    A["Module 2:<br/>context policy<br/>+ memory"] --> B["Module 3:<br/>agentic RAG<br/>routing + self-check"]
    B --> C["Module 4:<br/>the same flow as a<br/>durable LangGraph graph"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

Outline topics, verbatim: **T1** From RAG chain to agentic RAG: retrieval as a tool the agent chooses to use · **T2** Retrieval quality: hybrid search, re-ranking, metadata filters; hit rate and MRR (fast recap) · **T3** Query planning: rewriting and routing across the knowledge base, ticket data and live tools · **T4** Self-correcting retrieval: grading chunks, re-querying, answer verification · **T5** Combining knowledge and live data with sources for both; stateful agentic RAG in LangGraph · **T6** Stretch: adaptive RAG; parent-document and multi-vector retrieval.

| Topic group | Outline topics | Guide section | Hands-on (suggested minutes) | Tools |
| ----------- | -------------- | ------------- | ---------------------------- | ----- |
| RAG chain vs agentic RAG | T1 | §2 | H1 use case (10) | Google ADK |
| Retrieval quality (fast recap) | T2 | §3 | H3 extension (25) | Pre-built knowledge base (pgvector) |
| Query planning | T3 | §4 | inside H2 | Google ADK |
| Self-correcting retrieval | T4 | §5 | H2 lab (65) | Google ADK |
| Knowledge + live data; LangGraph | T5 | §6 | inside H2; LangGraph as a trainer demo | Google ADK, LangGraph |
| Stretch | T6 | §7 | stretch | Google ADK, pgvector |
| Solution Build | — | §8.4 | H4 (5) | Git |

> **Pacing note:** The outline gives this module 2.5 hours, and the programme runs about 70% hands-on, which leaves roughly 105 minutes for H1–H4 and 45 for concepts. The outline gives no per-activity minutes, so the split above is a suggestion. Teach §2–§5 and §6.1–§6.2 as core, recap §3 quickly (the outline marks it "fast recap" and the entry guardrails assume RAG experience), demo §6.3, and leave §7 as stretch or self-study. Module 4 rebuilds this flow in LangGraph in depth.

### Platform currency (checked 30 November 2026)

| Outline term | What is current | Covered in |
| ------------ | --------------- | ---------- |
| "Pre-built knowledge base (pgvector)" | pgvector 0.8.7 upstream. Cloud SQL for PostgreSQL lists 0.8.5 for PostgreSQL 13 and later. HNSW indexes need 0.5.0 or later, and iterative index scans for filtered queries need 0.8.0 or later | §3.1, §3.3 |
| "Hybrid search" | Postgres full-text search plus pgvector, fused by Reciprocal Rank Fusion. AlloyDB adds `ai.hybrid_search()`; a native BM25 index (`pg_textsearch`) is in preview on AlloyDB and Cloud SQL for PostgreSQL 17+ (announced 19 September 2026) | §3.2 |
| "Re-ranking" | The ranking API is documented under **Agent Search** (Discovery Engine API), with `semantic-ranker-default-005` and `semantic-ranker-fast-005` (1 September 2026) and the `@latest` aliases | §3.4 |
| Embeddings | `gemini-embedding-001` (up to 3,072 dimensions, 2,048 input tokens, one text per request) and `gemini-embedding-2` (8,192 tokens, multimodal); `text-embedding-005` remains | §3.1 |
| Managed RAG in ADK | ADK documents `VertexAiRagRetrieval` as the **Knowledge Engine** tool over a RAG Engine corpus; it must be the only tool on its agent | §2.3 |
| "Stateful agentic RAG in LangGraph" | LangGraph 1.2 `StateGraph`, `Send` fan-out, reducers and checkpointers; LangChain's `ParentDocumentRetriever` and `MultiVectorRetriever` now live in `langchain_classic.retrievers` | §6.3, §7.3 |

Every code sample here was validated offline against `google-adk` 2.15.1, `google-genai` 2.34.0, `langchain` 1.5.2, `langgraph` 1.2.24, `psycopg` 3.3.9, `pgvector` (Python) 0.5.1 and `google-cloud-discoveryengine` 0.20.7 on Python 3.12. The SQL ran against PostgreSQL 17 with pgvector 0.8.7 in a local container. The checks ran the code in `labs/module-03` offline, with the labs' scripted stand-in for Gemini and a hashing stand-in for the embedding model, so they prove the code paths, not retrieval quality; the knowledge-base code also ran against a local `pgvector/pgvector:0.8.7-pg17` container. The ranking and check grounding requests were built and type-checked but not sent. Model output and retrieval metrics in this guide are **representative**, not captured from Gemini.

By the end of this module you will be able to:

- Explain when a RAG chain is enough and when retrieval should be a tool the agent chooses, and what each costs.
- Build hybrid search over pgvector and Postgres full-text search with Reciprocal Rank Fusion, metadata filters and a re-ranker, and measure it with hit rate and MRR.
- Plan retrieval: rewrite time words and names into filters, split a question into facts, and route each fact to the knowledge base, ticket data or a live tool.
- Make retrieval self-correcting: grade chunks, re-query within a budget, and verify that every citation points at retrieved evidence.
- Combine documents and live data in one answer, with sources and retrieval times for both, in ADK and as a stateful LangGraph graph.
- Ship the Solution Build's agentic RAG step and compare it with plain RAG on the benchmark.

---

## 2. From RAG chain to agentic RAG

### 2.1 The RAG chain and where it breaks

```mermaid
flowchart LR
    Q["User's words,<br/>as typed"] --> E["Embed<br/>the question"]
    E --> S["Top-5 chunks<br/>from one index"]
    S --> P["Stuff the<br/>prompt"]
    P --> A["One model call:<br/>answer"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style E fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style P fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

Retrieval-augmented generation, as Lewis et al. introduced it, combines a model's parametric memory with a retrieved, non-parametric one. In its common production form it is a **chain** (Module 1 §2.1): fixed steps, and your code decides that every turn retrieves, with the user's words, from one index. That is the baseline the lab measures against:

```python
# service_desk_agent/plain_rag.py: the baseline chain (retrieve once, stuff the prompt, answer)
import os

from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.genai import types

from . import kb

PLAIN_PROMPT = """Answer the question using only the context below. Cite source IDs in brackets.
If the context does not contain the answer, say so.

Context:
{context}

Question: {question}"""


async def plain_rag(question: str, k: int = 5) -> dict:
    rows = await kb.hybrid_search(question, top=k)              # the raw question, one source, no filters
    context = "\n\n".join(f"[{r['doc_id']}] {r['body'][:1200]}" for r in rows)
    llm = LLMRegistry.new_llm(os.environ["AGENT_MODEL"])
    request = LlmRequest(model=llm.model, contents=[types.Content(role="user", parts=[
        types.Part(text=PLAIN_PROMPT.format(context=context, question=question))])])
    answer, prompt_tokens = "", 0
    async for response in llm.generate_content_async(request, stream=False):
        if response.content and response.content.parts:
            answer += "".join(p.text or "" for p in response.content.parts)
        if response.usage_metadata:
            prompt_tokens += response.usage_metadata.prompt_token_count or 0
    return {"answer": answer, "retrieved": [r["doc_id"] for r in rows], "prompt_tokens": prompt_tokens}
```

`LLMRegistry.new_llm` resolves `AGENT_MODEL` the same way an agent does, so the chain runs on Gemini or on the lab's offline stand-in without a code change (Module 2 §5.3 used the same trick for the summariser).

Run the use-case question through it. In the offline lab run (Lab 01 Part 2), the chain retrieved the runbook's service overview, rollback, rollout, dashboards and cache warm-up sections. Every one is about payments-api, none mentions a time, and none can say what changed last night or what state the rollout is in now. The chain answers anyway, because the prompt tells it to answer from the context.

| Why the chain fails here | What would fix it |
| ------------------------ | ----------------- |
| "Last night" is not something an index can match | Rewrite it into a UTC window before searching (§4.1) |
| Change records and live state are not documents | Route those parts of the question to other tools (§4.2) |
| The top five chunks are the most similar, not the most useful | Grade them and re-query when nothing helps (§5.1–§5.2) |
| The answer can cite a chunk that does not support the claim | Verify citations against the evidence (§5.3) |

> **Common trap:** Assuming retrieval prevents hallucination. Retrieval only changes what the model reads. If nothing relevant comes back, a chain still answers, now with a citation that makes the answer look grounded. Asked "Who approved the fix for INC-2041?", the chain retrieves rollback and escalation sections and can invent an approver, when the truth is in a change record: CR-3318 is still waiting for CAB approval.

### 2.2 Retrieval as a tool the agent chooses

```mermaid
flowchart LR
    Q["Question"] --> AG["Agent decides:<br/>search? where?<br/>with what query?"]
    AG -->|"what changed"| C["search_changes"]
    AG -->|"state now"| L["run_diagnostic"]
    AG -->|"why, how to fix"| K["search_knowledge"]
    C --> EV["Evidence,<br/>graded and numbered"]
    L --> EV
    K --> EV
    EV --> AG
    AG -->|"enough evidence"| ANS["Answer with<br/>citations"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style K fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EV fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style ANS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Agentic RAG applies Module 1's ReAct loop to retrieval. Each retrieval path becomes a function tool, and the model makes three decisions your code used to make: **whether** to retrieve, **what** to search for, and **where**.

| Aspect | RAG chain | Agentic RAG |
| ------ | --------- | ----------- |
| Who decides to retrieve | Your code, on every turn | The model, on each turn; it can skip retrieval |
| The query | The user's words, as typed | Queries the model writes, with filters and time windows |
| Sources | One index | Several tools: knowledge base, ticket data, live tools |
| Iterations | One retrieval | As many as it needs, up to `RunConfig(max_llm_calls=…)` (Module 1 §4.3) |
| Cost and latency | Fixed and low: one model call | Variable: several model calls, plus grading |
| Typical failure | Answers from whatever came back | Wrong tool, over-searching, loops |
| Choose it when | Questions are lookups in one corpus and traffic must be predictable | Answers need several sources, live data or a follow-up search |

> **Engineering takeaway:** Making retrieval a tool hands the model three decisions. Write all three into the tool docstrings and the instruction ("for what changed, use `search_changes`; for anything about now, use `run_diagnostic`; cite every claim"), then measure the extra calls. Without the measurement, agentic RAG quietly multiplies your token bill.

### 2.3 Three kinds of source

```mermaid
flowchart TB
    subgraph KB["Knowledge base (pgvector)"]
        direction TB
        K1["Runbook sections, KB-, PM-, POL-<br/>search by meaning and keywords"]
    end
    subgraph TD["Ticket data (Postgres, JSON)"]
        direction TB
        T1["DEP- and CR- change records, INC- tickets<br/>filter by time, service, status"]
    end
    subgraph LT["Live tools"]
        direction TB
        L1["run_diagnostic<br/>true only at the moment it ran"]
    end

    style KB fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style TD fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style LT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style K1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T1 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style L1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Source | Changes | Retrieve by | Cite as | Tool |
| ------ | ------- | ----------- | ------- | ---- |
| Knowledge base | Rarely; re-indexed when reviewed | Hybrid search (§3) | Document ID and section | `search_knowledge` |
| Change records and tickets | Append-only; new records arrive | Structured filters: window, service, status | Record ID | `search_changes`, `search_tickets` (Module 1) |
| Live tools | Every few seconds | A direct call | Tool, arguments and retrieval time | `run_diagnostic` (Module 1) |

Not everything belongs in a vector index. Change records have exact times and statuses, and a similarity search ignores both: it will happily return CR-3318 for "last night's change" even though CR-3318 is not live. Filter structured data; embed prose.

> **Enterprise reality:** Managed options exist. ADK's `VertexAiRagRetrieval` (documented as the Knowledge Engine tool) retrieves from a RAG Engine corpus, and RAG Engine can re-rank with the ranking API or an LLM re-ranker. ADK documents it as "Single tool per agent", so in a multi-tool agent like this one you wrap it in its own agent and hand that to the main agent as an `AgentTool` (Module 2 §5.4). Agent Retrieval (formerly Vector Search 2.0) fuses semantic and text search with RRF and re-ranks with `VertexRanker`. This module uses the outline's pgvector knowledge base, because you can see and measure every step.

---

## 3. Retrieval quality: hybrid search, re-ranking, metadata filters, hit rate and MRR

The outline marks this topic a fast recap: you already build RAG. The point here is the specific pipeline the agent's `search_knowledge` tool runs, and the two numbers you will tune it with.

### 3.1 The pre-built knowledge base

```mermaid
flowchart LR
    D["Runbook sections,<br/>KB-, PM-, POL-"] --> CH["Chunk at blank lines,<br/>~1,200 chars,<br/>title as header"]
    CH --> EM["Embed<br/>RETRIEVAL_DOCUMENT<br/>768 dimensions"]
    EM --> T["kb_chunks:<br/>vector + tsvector<br/>+ metadata"]
    CR["DEP- and CR-<br/>change records"] --> CT["change_records:<br/>no embedding"]

    style D fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style CH fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EM fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style CR fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style CT fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
```

The trainer loads the knowledge base once per shared instance. It holds the payments-api runbook's eight sections, the KB articles, two postmortems and the policies: 18 documents and 42 chunks in the lab fixtures. The schema keeps both search representations, the vector and the full-text `tsvector`, plus the metadata that filters use:

```sql
-- service_desk_agent/kb.py: SCHEMA (768 = EMBED_DIM)
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS kb_chunks (
    id         bigserial PRIMARY KEY,
    doc_id     text NOT NULL,        -- KB-0207, PM-1964, POL-004, RB:payments-api#cache-warm-up
    source     text NOT NULL CHECK (source IN ('kb', 'runbook', 'postmortem', 'policy')),
    service    text NOT NULL,        -- a catalogue service, or 'all'
    title      text NOT NULL,
    body       text NOT NULL,
    updated_at date NOT NULL,
    embedding  vector(768) NOT NULL,
    tsv        tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || body)) STORED
);
CREATE INDEX IF NOT EXISTS kb_chunks_embedding ON kb_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS kb_chunks_tsv ON kb_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS kb_chunks_filter ON kb_chunks (service, source);

CREATE TABLE IF NOT EXISTS change_records (   -- ticket data: filtered, not embedded
    id         text PRIMARY KEY,     -- DEP-8812 (release) or CR-3309 (change request)
    service    text NOT NULL,        -- the component that changed
    title      text NOT NULL,
    status     text NOT NULL,        -- completed, stalled ..., waiting for CAB approval
    started_at timestamptz NOT NULL,
    ended_at   timestamptz
);
CREATE INDEX IF NOT EXISTS change_records_started ON change_records (started_at);

CREATE TABLE IF NOT EXISTS kb_meta (key text PRIMARY KEY, value text NOT NULL);   -- the EMBED_MODEL it was loaded with
```

Embedding and chunking live in the same module:

```python
# service_desk_agent/kb.py (excerpt)
import os
from functools import cache

import psycopg
from google import genai
from google.genai import types
from pgvector.psycopg import register_vector_async
from psycopg.rows import dict_row

EMBED_DIM = 768            # gemini-embedding-001 truncated to 768 (Matryoshka); keep it below HNSW's 2,000 limit


@cache
def _client() -> genai.Client:
    return genai.Client()     # project, location and Vertex AI mode come from .env (Module 1 §3.2)


async def embed(texts: list[str], task_type: str) -> list[list[float]]:
    """RETRIEVAL_DOCUMENT when you index, RETRIEVAL_QUERY when you search."""
    vectors = []
    for text in texts:        # gemini-embedding-001 takes one input text per request
        response = await _client().aio.models.embed_content(
            model=os.environ["EMBED_MODEL"], contents=text,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBED_DIM),
        )
        vectors.append(response.embeddings[0].values)
    return vectors


async def connect() -> psycopg.AsyncConnection:
    conn = await psycopg.AsyncConnection.connect(os.environ["KB_DSN"], autocommit=True, row_factory=dict_row)
    await register_vector_async(conn)
    return conn


MAX_CHUNK_CHARS = 1200


def chunk(doc: dict) -> list[str]:
    """Split on blank lines into chunks of about MAX_CHUNK_CHARS, each prefixed with the document title."""
    chunks, current = [], ""
    for para in doc["body"].split("\n\n"):
        if current and len(current) + len(para) > MAX_CHUNK_CHARS:
            chunks.append(current.strip())
            current = ""
        current += para + "\n\n"
    if current.strip():
        chunks.append(current.strip())
    return [f"{doc['title']}\n{c}" for c in chunks]     # the header keeps each chunk self-describing
```

The lab's `kb.py` adds three things this excerpt leaves out. `embed_model()` switches to an offline hashing stand-in when the lab runs offline. Without `KB_DSN`, `hybrid_search` runs the same chunks and the same fusion over an in-memory copy, so no lab needs a database. And `load_kb.py` records the embedding model in `kb_meta`, so a query embedded with a different model fails with a clear error instead of returning nonsense.

| Decision | Choice here | Why |
| -------- | ----------- | --- |
| Embedding model | `EMBED_MODEL`, for example `gemini-embedding-001` | Read from the environment, like `AGENT_MODEL`; one model for documents and queries |
| Task types | `RETRIEVAL_DOCUMENT` to index, `RETRIEVAL_QUERY` to search | Google's task-type guide pairs the two for asymmetric retrieval; `RETRIEVAL_QUERY` is also the API's default |
| Dimensions | 768 via `output_dimensionality` | The model truncates its 3,072-dimension output; pgvector's HNSW indexes `vector` columns up to 2,000 dimensions |
| Distance | Cosine (`<=>`, `vector_cosine_ops`) | Unaffected by vector length, so truncated vectors need no re-normalising |
| Chunk header | Document title on every chunk | A chunk such as "Settings by environment" is meaningless without its section; Anthropic's contextual retrieval work found contextualised chunks cut retrieval failures |
| Change records | Not embedded | Exact times and statuses matter more than meaning (§2.3) |

> **Common trap:** Calling `register_vector_async(conn)` on a database where the extension does not exist yet. psycopg raises `ProgrammingError: vector type not found in the database`. The lab's `load_kb.py` runs the schema, `CREATE EXTENSION` included, over a plain connection first, and only then opens `kb.connect()` connections. On Cloud SQL, creating the extension needs a privileged user, so the trainer does it once.

### 3.2 Hybrid search with Reciprocal Rank Fusion in one query

```mermaid
flowchart LR
    Q["Query +<br/>filters"] --> V["Semantic top 20<br/>embedding &lt;=&gt; query"]
    Q --> K["Keyword top 20<br/>ts_rank_cd over tsv"]
    V --> F["RRF:<br/>w / (60 + rank)"]
    K --> F
    F --> R["Re-rank top N<br/>(optional)"]
    R --> O["Best chunk<br/>per document"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style V fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style K fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style F fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style R fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style O fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Keyword search finds exact identifiers, error codes and config keys, but misses paraphrases: "pods won't come up after we ship" shares no words with KB-0207. Vector search finds paraphrases, but blurs identifiers: "POL-004" is just a short string to an embedding model. Hybrid search runs both and fuses them. **Reciprocal Rank Fusion** (Cormack, Clarke and Büttcher, SIGIR 2009) scores each document by its ranks, not its raw scores, so you never have to normalise cosine distances against `ts_rank_cd` values:

> RRF score(d) = Σ over rankings r of w_r / (k + rank_r(d)), with k = 60 (the paper found 60 near-optimal)

pgvector's own hybrid-search example does this in one SQL statement with a `FULL OUTER JOIN`. The lab's version adds weights, filters and the OR query below:

```python
# service_desk_agent/kb.py (excerpt): one round trip, fused with weighted Reciprocal Rank Fusion
from pgvector import Vector

HYBRID_SQL = """
WITH terms AS (    -- plainto_tsquery ANDs every word; a question needs ANY of them to match
    SELECT replace(plainto_tsquery('english', %(query)s)::text, ' & ', ' | ')::tsquery AS q
),
semantic AS (
    SELECT id, RANK() OVER (ORDER BY embedding <=> %(qvec)s) AS rank
    FROM kb_chunks
    WHERE (%(service)s = '' OR service IN (%(service)s, 'all'))
      AND (%(source)s = 'any' OR source = %(source)s)
    ORDER BY embedding <=> %(qvec)s
    LIMIT %(candidates)s
),
keyword AS (
    SELECT id, RANK() OVER (ORDER BY ts_rank_cd(tsv, q) DESC) AS rank
    FROM kb_chunks, terms
    WHERE tsv @@ q
      AND (%(service)s = '' OR service IN (%(service)s, 'all'))
      AND (%(source)s = 'any' OR source = %(source)s)
    ORDER BY ts_rank_cd(tsv, q) DESC
    LIMIT %(candidates)s
)
SELECT c.doc_id, c.source, c.service, c.title, c.body, c.updated_at,
       COALESCE(%(w_vec)s::float / (%(rrf_k)s + s.rank), 0.0)    -- ::float: an int weight would
     + COALESCE(%(w_kw)s::float / (%(rrf_k)s + k.rank), 0.0) AS rrf  -- make integer division return 0
FROM semantic s
FULL OUTER JOIN keyword k USING (id)
JOIN kb_chunks c ON c.id = COALESCE(s.id, k.id)
ORDER BY rrf DESC
LIMIT %(candidates)s
"""


async def hybrid_search(query: str, *, service: str = "", source: str = "any", top: int = 4,
                        w_vec: float = 1.0, w_kw: float = 1.0, candidates: int = 20, rrf_k: int = 60,
                        rerank_top: int = 0) -> list[dict]:
    """Best chunk per document, ranked by RRF (and by the re-ranker when rerank_top > 0)."""
    [qvec] = await embed([query], "RETRIEVAL_QUERY")
    params = dict(qvec=Vector(qvec), query=query, service=service, source=source,
                  candidates=candidates, w_vec=w_vec, w_kw=w_kw, rrf_k=rrf_k)
    async with await connect() as conn:
        await conn.execute("SET hnsw.iterative_scan = relaxed_order")   # keep scanning when filters drop rows
        rows = await (await conn.execute(HYBRID_SQL, params)).fetchall()
    best: dict[str, dict] = {}
    for row in rows:                                     # rows arrive best first
        best.setdefault(row["doc_id"], row)
    ranked = list(best.values())
    if rerank_top:
        ranked = await rerank(query, ranked[:rerank_top])
    return ranked[:top]
```

(`embed` and `connect` are in the §3.1 excerpt and `rerank` in §3.4; all three are in the same file.)

> **Common trap:** Feeding a whole question to `plainto_tsquery` or `websearch_to_tsquery`. Both join every word with AND. On the lab corpus, "Is the payments outage related to last night's change?" becomes `'payment' & 'outag' & 'relat' & 'last' & 'night' & 'chang'` and matches **0 of 42 chunks**, so the keyword half of hybrid search silently contributes nothing. The OR form in `terms` matches 39 of 42 on PostgreSQL, and the rank does the work. Better still, have the agent search with keywords in the corpus's vocabulary (§4.1). Also note that `ts_rank_cd` is a cover-density rank, not BM25. If you want BM25, look at the `pg_textsearch` preview.

Two smaller details: `RANK()` inside each CTE makes the fusion independent of the score scales, and `best.setdefault` keeps one chunk per document, so a long runbook section cannot fill all five slots.

### 3.3 Metadata filters

```mermaid
flowchart LR
    I["HNSW index scan<br/>ef_search = 40"] --> FL["Filter:<br/>service = payments-api"]
    FL -->|"too few rows left"| IT["Iterative scan<br/>(pgvector 0.8+)<br/>keeps scanning"]
    FL -->|"enough rows"| OUT["Top N"]
    IT --> OUT

    style I fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style FL fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style IT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OUT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Filters turn "similar text" into "similar text about the right thing". Here a `service` filter keeps orders-api and identity-svc material out of a payments-api question, and documents tagged `all` (KB articles, policies) stay in.

The pgvector README is explicit about the cost: "With approximate indexes, filtering is applied after the index is scanned." An HNSW scan returns about `hnsw.ef_search` candidates (40 by default). If the filter removes most of them, the query returns fewer rows than you asked for. pgvector 0.8.0 added **iterative index scans**: with `SET hnsw.iterative_scan = relaxed_order` (or `strict_order`), the scan continues until enough rows pass the filter, up to `hnsw.max_scan_tuples` (20,000 by default). `hybrid_search` sets it per connection.

| Filter | Good for | Risk |
| ------ | -------- | ---- |
| `service` on the knowledge base | Keeping other services' runbooks out | Hiding shared material, unless shared documents carry `all` |
| Time window on change records | "Last night", "since the deploy" | A wrong window is a silent miss; resolve it from the clock, not the model's guess (§4.1) |
| `service` on change records | "What did we change on payments-api?" | Hides changes to dependencies |
| `source` (kb, runbook, postmortem, policy) | "Is there a known fix?" goes to KB articles first | A wrong guess skips the right corpus |

> **Common trap:** Filtering change records by the service in the question. `search_changes(..., service="payments-api")` over last night's window returns DEP-8812 and CR-3318, but not CR-3309, the postgres-payments replica patch. For "what changed?", leave the service empty and let the agent rule changes out with evidence. That is what `search_changes`'s docstring tells it (§4.2).

### 3.4 Re-ranking

Fusion orders candidates by rank agreement. A **re-ranker** reads the query and each candidate together and scores how well the candidate answers the query, the way a cross-encoder does. That is more expensive per pair, so you run it on the top 20, not the corpus. On Google Cloud, the ranking API does this as a managed call:

```python
# service_desk_agent/kb.py (excerpt)
import os


async def rerank(query: str, rows: list[dict]) -> list[dict]:
    """Re-score candidates with the ranking API; a no-op when RANKER_MODEL is unset."""
    model = os.environ.get("RANKER_MODEL")
    if not model:
        return rows
    from google.cloud import discoveryengine_v1 as discoveryengine

    client = discoveryengine.RankServiceAsyncClient()
    request = discoveryengine.RankRequest(
        ranking_config=client.ranking_config_path(
            project=os.environ["GOOGLE_CLOUD_PROJECT"], location="global",
            ranking_config="default_ranking_config"),
        model=model, query=query, top_n=len(rows),
        records=[discoveryengine.RankingRecord(id=str(i), title=r["title"], content=r["body"])
                 for i, r in enumerate(rows)],
    )
    response = await client.rank(request=request)
    return [rows[int(rec.id)] | {"rerank_score": rec.score} for rec in response.records]
```

| Ranking API fact (from the docs) | Value |
| -------------------------------- | ----- |
| Models | `semantic-ranker-default-005`, `semantic-ranker-fast-005` (released 1 September 2026), the 004 pair, and the `@latest` aliases |
| Default when `model` is omitted | `semantic-ranker-default@latest` |
| Records per request | Up to 1,000, each with `id`, `title` and `content` |
| Tokens per record | 1,024 for the 004 and 005 models; longer content is processed in segments and may be truncated |
| Score | A float from 0 to 1; higher is more relevant |
| Latency (RAG Engine's comparison table) | "Very low (less than 100 milliseconds)", against 1–2 s for an LLM re-ranker |
| Prerequisite | The Discovery Engine API enabled on the project |

> **Outline vs current API:** The outline says "re-ranking" without naming a service. The ranking API's page now sits under **Agent Search** (the Discovery Engine API, formerly Vertex AI Search), RAG Engine calls the same service the "Agent Platform ranking API", and Agent Retrieval exposes it as `VertexRanker`. One client library covers all of them: `google-cloud-discoveryengine`, with `RankServiceClient` and `RankServiceAsyncClient`. Pin a versioned model such as `semantic-ranker-default-005` in `RANKER_MODEL` for anything you measure, because `@latest` moves.

### 3.5 Hit rate and MRR

You tune retrieval against a **gold set**: queries labelled with the documents that answer them. The lab's `retrieval_gold.jsonl` has ten (R01–R10). They include a paraphrase ("pods won't come up after we ship" → KB-0207 and the probe section), an exact identifier ("POL-004") and procedure questions.

| Metric | Definition | Reads as |
| ------ | ---------- | -------- |
| **Hit rate@k** | Share of queries with at least one gold document in the top k | "Did the answer reach the prompt at all?" |
| **MRR@k** | Mean over queries of 1 / rank of the first gold document (0 if none in the top k) | "How high did it rank?" Lost-in-the-middle (Module 2 §3.1) makes rank matter |

```python
# eval_retrieval.py: hit rate and MRR for each retrieval setting (H3)
import asyncio
import json
from pathlib import Path

from service_desk_agent import kb

GOLD = [json.loads(line) for line in (Path(__file__).parent / "data" / "retrieval_gold.jsonl").read_text().splitlines()]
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


async def main() -> None:
    for name, kwargs in SETTINGS.items():
        runs = []
        for case in GOLD:
            rows = await kb.hybrid_search(case["query"], top=K, **kwargs)
            runs.append(([r["doc_id"] for r in rows], set(case["gold"])))
        hit_rate, mrr = hit_rate_and_mrr(runs)
        print(f"{name:<22} hit@{K} {hit_rate:.2f}   MRR@{K} {mrr:.2f}")


if __name__ == "__main__":
    asyncio.run(main())
```

Representative results with Gemini embeddings and the ranking API (the shape to expect, not captured numbers):

```text
vector only            hit@5 0.80   MRR@5 0.62     misses POL-004 (identifier)
keyword only           hit@5 0.70   MRR@5 0.58     misses the paraphrases
hybrid 1:1             hit@5 0.90   MRR@5 0.74
hybrid 1:0.5           hit@5 0.90   MRR@5 0.71
hybrid 1:1 + rerank    hit@5 1.00   MRR@5 0.86     one extra call per search
```

Offline, Lab 04 measures vector only 0.80 / 0.70 (missing both identifiers), keyword only 1.00 / 0.72 (0.80 / 0.65 on PostgreSQL full-text search, missing two paraphrases), hybrid 1:1 0.90 / 0.73 and hybrid 1:1 + rerank 1.00 / 0.86 (0.78 on PostgreSQL). Its embedding stand-in hashes words with a small synonym table and drops identifiers, and its re-ranker scores word coverage, so it reproduces the shape, not Gemini's numbers.

> **Production baseline:** Measure retrieval separately from answers. A wrong answer with a hit rate of 1.0 is a generation problem; a wrong answer with a hit rate of 0.6 is a retrieval problem, and no prompt will fix it. Keep the gold set with the benchmark. Module 10 folds R01–R10 into the golden dataset next to B01–B15 and C01–C07.

---

## 4. Query planning: rewriting and routing across sources

### 4.1 Rewriting the question into queries

```mermaid
flowchart LR
    Q["Is the payments outage<br/>related to last night's change?"] --> RW["Rewrite"]
    RW --> A["changes:<br/>2026-11-27T18:00Z<br/>to 2026-11-28T07:40Z"]
    RW --> B["live:<br/>payments-api, pipeline<br/>and dependencies"]
    RW --> C["knowledge:<br/>readiness probe timeout<br/>slow start-up"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style RW fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

The user's words are rarely a good query. "Last night" is not a time window, "payments" is not a service ID, and "outage" is not the runbook's vocabulary. Query rewriting is the step that fixes this. Ma et al. framed it as "Rewrite-Retrieve-Read": rewrite first, because the gap between the input text and the knowledge needed is the bottleneck.

| Rewrite | What it does | Here | Without it |
| ------- | ------------ | ---- | ---------- |
| Resolve time words | Relative time to absolute UTC, from a clock you put in the context | "last night" → 2026-11-27T18:00Z to 2026-11-28T07:40Z | `search_changes` returns an error: `since and until must be ISO 8601 UTC times` |
| Map names to IDs | Names to catalogue IDs | "payments" → `payments-api` | Unknown-service errors (Module 1 §4.4), no filter |
| Split into facts | One sub-question per fact the answer needs | What changed? What state is it in now? Which known issue matches? | One source answers everything, badly |
| Use the corpus's vocabulary | Keywords the documents use | "outage" → "readiness probe timeout, rollout stalled" | Rollback and escalation chunks instead of KB-0207 |
| HyDE (optional) | Embed a hypothetical answer instead of the question (Gao et al.) | "A readiness probe timeout shorter than start-up keeps pods out of rotation…" | Short, vague questions embed poorly |

The model cannot resolve "last night" without knowing when "now" is. Put the clock in the context explicitly. The agent's dynamic instruction starts with `Current time (UTC): {temp:now}`, and a `before_agent_callback` writes `temp:now` on every invocation (§6.2). The lab pins the clock to 07:40 on 28 November through `LAB_NOW`, so every run resolves the same window.

> **Common trap:** Letting the model guess the current date. Without a clock in the context, Gemini will often pick its training-data era or an earlier date in the conversation, and `search_changes` will run with a confident, wrong window. That is a silent retrieval miss, which no grading step can repair.

### 4.2 Routing: one tool per kind of source

```mermaid
flowchart TB
    P["Planned facts"] --> C1["What changed, when?"]
    P --> C2["What state is it in now?"]
    P --> C3["Past incidents?"]
    P --> C4["Procedure, limit, known fix?"]
    C1 --> T1["search_changes<br/>window, optional service"]
    C2 --> T2["run_diagnostic<br/>pipeline, config, dependencies"]
    C3 --> T3["search_tickets"]
    C4 --> T4["search_knowledge<br/>keywords, service filter"]

    style P fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C3 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C4 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style T1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style T3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T4 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

Routing works when each source is a separate tool whose docstring says what it holds and what it does not. ADK turns the name, docstring and type hints into the declaration the model reads (Module 1 §3.4), so the docstring *is* the routing contract:

```python
# service_desk_agent/rag_tools.py: one retrieval tool per kind of source, so the agent can route
import os
from datetime import datetime

from . import kb

MAX_CHUNKS = 8


def lab_now() -> datetime:
    """The lab pins the clock to Sat 28 Nov 07:40 UTC, so "last night" is the same window on every run."""
    return datetime.fromisoformat(os.environ.get("LAB_NOW", "2026-11-28T07:40:00+00:00"))


async def search_knowledge(query: str, service: str | None = None, top_k: int = 5) -> dict:
    """Hybrid search over runbook sections, KB articles, postmortems and policies.

    Use it for symptoms, procedures, limits and known fixes. It holds no live
    status and no change records.

    Args:
        query: A few keywords in the runbook's vocabulary, e.g. "readiness probe timeout start-up".
        service: Optional catalogue service to filter on, e.g. "payments-api".
        top_k: How many documents to return, between 1 and 8.
    """
    rows = await kb.hybrid_search(query, service=service or "", top=max(1, min(top_k, MAX_CHUNKS)))
    return {"status": "success", "query": query, "chunks": [
        {"id": r["doc_id"], "title": r["title"], "text": r["body"][:1200], "updated": str(r["updated_at"])}
        for r in rows]}


CHANGES_SQL = """
SELECT id, service, title, status, started_at, ended_at
FROM change_records
WHERE started_at >= %(since)s AND started_at < %(until)s
  AND (%(service)s::text IS NULL OR service = %(service)s)
ORDER BY started_at
"""


async def search_changes(since: str, until: str, service: str | None = None) -> dict:
    """Return change records (DEP- releases and CR- change requests) that started in a UTC window.

    Use it for "what changed?" questions. Check each record's status: a change
    that is waiting for approval is not live.

    Args:
        since: Window start, ISO 8601 UTC, e.g. "2026-11-27T18:00:00Z". Turn words such as
            "last night" into times first.
        until: Window end, ISO 8601 UTC.
        service: Optional component that changed. Leave it empty to see changes to
            dependencies such as databases too.
    """
    try:
        window = {"since": datetime.fromisoformat(since), "until": datetime.fromisoformat(until)}
    except ValueError:
        return {"status": "error", "error_message":
                f"since and until must be ISO 8601 UTC times, got since={since!r}, until={until!r}"}
    async with await kb.connect() as conn:
        rows = await (await conn.execute(CHANGES_SQL, window | {"service": service or None})).fetchall()
    return {"status": "success", "changes": [
        {"id": r["id"], "service": r["service"], "title": r["title"], "status": r["status"],
         "started_at": r["started_at"].isoformat(), "ended_at": r["ended_at"] and r["ended_at"].isoformat()}
        for r in rows]}
```

(The lab's `rag_tools.py` adds an in-memory branch for when `KB_DSN` is empty, and treats a time without an offset as UTC.)

Both tools are `async def`. ADK's tool performance guide recommends asynchronous tools so that independent calls can run in parallel. Over last night's window, `search_changes` returns CR-3309 (completed 22:35), DEP-8812 (stalled at 0/3 ready since 00:55) and CR-3318 (waiting for CAB approval). The status field is what lets the agent rule CR-3318 out. The Module 1 tools complete the set: `run_diagnostic` is the live tool and `search_tickets` covers incident history.

| Router | How it chooses | Strength | Weakness |
| ------ | -------------- | -------- | -------- |
| Rules | Keywords or patterns ("changed" → change records) | Free, fast, predictable | Brittle; misses paraphrases |
| Semantic router | Similarity to example queries per route | No model call | Needs labelled examples per route |
| LLM planner | One model call that returns a typed plan (`output_schema`) | Rewrites and routes in one step | An extra call, which you evaluate like any model |
| Agent tool choice | The agent picks a tool at every step | Adapts after each result | Hardest to predict; needs a call budget |

### 4.3 Implicit and explicit planning

The Service Desk Agent plans **implicitly**: its instruction lists the rewrite and routing rules, and it acts on them one tool call at a time (§6.2). An **explicit** planner instead makes one structured call that returns the whole plan, and code executes it. ADK supports this with `output_schema`:

```python
# planner.py: an explicit query planner (one structured call, no tools)
import os
from typing import Literal

from google.adk.agents import LlmAgent
from pydantic import BaseModel


class SubQuery(BaseModel):
    source: Literal["knowledge", "changes", "live", "tickets"]
    query: str = ""            # knowledge: keywords in the corpus's vocabulary
    service: str = ""
    since: str = ""            # changes: ISO 8601 UTC window
    until: str = ""


class QueryPlan(BaseModel):
    sub_queries: list[SubQuery]


query_planner = LlmAgent(
    name="query_planner", model=os.environ["AGENT_MODEL"],
    instruction="Current time (UTC): {temp:now?}. Plan the searches that answer the user's question: "
                "one sub-query per fact, each routed to one source.",
    output_schema=QueryPlan, output_key="query_plan",       # the validated plan lands in session state
)
```

Verified on 2.15.1, the plan arrives in `state["query_plan"]` as a validated dict. Explicit plans are easier to test: you can assert "the use-case question produces a `changes` sub-query with this window" without running a single search, and code can run the sub-queries in parallel. The LangGraph version in §6.3 plans this way. Implicit planning adapts better when one result changes what to ask next. For example, a stalled rollout makes the agent check the probe settings.

> **Engineering takeaway:** Start implicit, measure, then make the predictable part explicit. If 90% of questions produce the same three-source plan, a planner plus parallel retrieval is cheaper and faster than three ReAct turns. That is the same chain–workflow–agent trade-off as Module 1 §2.

---

## 5. Self-correcting retrieval: grading, re-querying and answer verification

```mermaid
sequenceDiagram
    participant A as Agent
    participant T as search_knowledge
    participant G as grade_and_number<br/>(after_tool_callback)
    participant V as verify_answer<br/>(workflow node)
    A->>T: query "ImagePullBackOff registry"
    T->>G: 5 chunks
    G->>G: grader keeps 0
    G-->>A: chunks [], next_step "Rewrite the search once…"
    A->>T: query "readiness probe timeout slow start-up"
    T->>G: 3 chunks
    G-->>A: 2 kept, numbered [6] and [7]
    A->>V: draft cites [2] and [9], names KB-0999
    V-->>A: REVISE: "[9] matches no evidence; KB-0999 appears in no evidence"
    A->>V: revised draft, every claim cited
    V->>V: DONE
```

Retrieval fails quietly. A vague query returns plausible but useless chunks, an archived runbook outranks the current one, the answer is not in the corpus at all, or the model adds a claim no source supports. Self-RAG (Asai et al.) trained a model to decide when to retrieve and to critique its own passages and generations. Corrective RAG (Yan et al.) added a lightweight retrieval evaluator whose confidence triggers different retrieval actions. You can build the same control loop from ordinary parts: a grader, a bounded re-query and a verifier.

### 5.1 Grading chunks

The grader is a single batched model call per search, with structured output. It runs in an `after_tool_callback`, so it is enforcement, not a request (Module 1 §7.1). The model never sees the chunks the grader drops.

```python
# service_desk_agent/grading.py: grade retrieved chunks, bound re-queries, number the evidence
import json
import os
from typing import Any

from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.adk.tools import BaseTool, ToolContext
from google.genai import types
from pydantic import BaseModel

from .rag_tools import lab_now


class ChunkGrade(BaseModel):
    id: str
    relevant: bool


class Grades(BaseModel):
    grades: list[ChunkGrade]


GRADE_PROMPT = """You grade search results for an IT operations question.
Mark a result relevant only if it contains a fact the answer needs: a time, a limit,
a status, a cause or a fix. Same topic is not enough.

Question: {question}
Search: {tool}({args})

Results:
{results}"""

GRADED = {"search_knowledge": "chunks", "search_changes": "changes"}   # tool -> list to grade
MAX_REQUERIES = 2


async def grade(question: str, tool: str, args: dict, items: list[dict]) -> set[str]:
    """One batched call: which of these items help answer the question?"""
    llm = LLMRegistry.new_llm(os.environ.get("GRADER_MODEL") or os.environ["AGENT_MODEL"])
    listing = "\n".join(f"- id={item['id']} | {json.dumps(item, default=str)[:600]}" for item in items)
    request = LlmRequest(
        model=llm.model,
        contents=[types.Content(role="user", parts=[types.Part(text=GRADE_PROMPT.format(
            question=question, tool=tool, args=json.dumps(args), results=listing))])],
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json",
                                           response_schema=Grades),
    )
    text = ""
    async for response in llm.generate_content_async(request, stream=False):
        if response.content and response.content.parts:
            text += "".join(p.text or "" for p in response.content.parts)
    return {g.id for g in Grades.model_validate_json(text).grades if g.relevant}


def _record(ledger: list[dict], kind: str, ref: str, text: str, as_of: str) -> str:
    ledger.append({"n": len(ledger) + 1, "kind": kind, "ref": ref, "text": text, "as_of": as_of})
    return f"[{len(ledger)}]"


async def grade_and_number(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                           tool_response: dict) -> dict | None:
    """after_tool_callback: drop irrelevant items, steer re-queries, give each piece of evidence a number."""
    if not isinstance(tool_response, dict) or tool_response.get("status") != "success":
        return None
    key = GRADED.get(tool.name)
    if key and tool_response[key]:
        question = tool_context.user_content.parts[0].text if tool_context.user_content else ""
        try:
            keep = await grade(question, tool.name, args, tool_response[key])
        except Exception as exc:                                  # fail open: ungraded beats nothing
            tool_response["grading"] = f"skipped ({type(exc).__name__})"
        else:
            kept = [item for item in tool_response[key] if item["id"] in keep]
            tool_response["grading"] = {"kept": len(kept), "dropped": len(tool_response[key]) - len(kept)}
            tool_response[key] = kept
    if key and not tool_response[key]:
        tries = tool_context.state.get(f"temp:requeries:{tool.name}", 0) + 1
        tool_context.state[f"temp:requeries:{tool.name}"] = tries
        tool_response["next_step"] = (
            "Nothing relevant. Rewrite the search once: other keywords, a wider window or another source."
            if tries <= MAX_REQUERIES else
            "Still nothing relevant. Do not search this source again; say what you could not find.")

    ledger = list(tool_context.state.get("temp:evidence", []))
    now = lab_now().isoformat(timespec="seconds")
    if tool.name == "search_knowledge":
        for c in tool_response["chunks"]:
            c["cite"] = _record(ledger, "knowledge", f"{c['id']} {c['title']}", c["text"], f"updated {c['updated']}")
    elif tool.name == "search_changes":
        for c in tool_response["changes"]:
            c["cite"] = _record(ledger, "changes", f"{c['id']} {c['title']}", json.dumps(c), f"queried {now}")
    elif tool.name == "search_tickets":
        for t in tool_response["tickets"]:
            t["cite"] = _record(ledger, "tickets", t["id"], json.dumps(t), f"queried {now}")
    elif tool.name == "search_figures":                            # Lab 05: figures are documents too
        for f in tool_response["figures"]:
            f["cite"] = _record(ledger, "figure", f"{f['id']} {f['title']}", f["caption"], "figure")
    else:                                                          # a live tool such as run_diagnostic
        call = ", ".join(f'{k}="{v}"' for k, v in args.items())
        tool_response["cite"] = _record(ledger, "live", f"{tool.name}({call})",
                                        json.dumps(tool_response, default=str), f"retrieved {now}")
    tool_context.state["temp:evidence"] = ledger
    return tool_response

```

The citation check lives in its own file, so the lab can have you write it separately (Lab 03 Part 3):

```python
# service_desk_agent/citations.py: citation checks for the self-check step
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
```

| Grading decision | Choice here | Alternative |
| ---------------- | ----------- | ----------- |
| Granularity | One batched call per search, a yes/no per item | One call per chunk: more precise, many more calls |
| Question it grades against | The user's question (`tool_context.user_content`), not the tool's query | The tool's query: it would happily approve a bad rewrite |
| Model | `GRADER_MODEL`, else `AGENT_MODEL` | A Flash-Lite model, or the ranking API's score with a threshold |
| On failure | Fail open, record `"grading": "skipped (…)"` | Fail closed: safer, but one grader outage blanks every answer |
| Live tools | Never graded | Grading live state against a question can hide the very symptom asked about |

`LLMRegistry` again keeps the grader on the same model plumbing as the agent: offline in the lab, Gemini in production. Its usage, like the summariser's in Module 2 §4.2, does not pass through plugin model hooks. Count it from the grader itself if you meter cost: the lab's `grade()` appends each call's prompt tokens to `grading.grader_calls`.

### 5.2 Re-querying within a budget

When the grader keeps nothing, the callback does not silently return an empty list. It adds a `next_step` the model reads in the tool result: rewrite once with other keywords, a wider window or another source. A counter in `temp:` state, one per tool, makes the third failure say "stop and report what you could not find". `temp:` keys vanish after the invocation, so the budget resets for the next question.

> **Common trap:** An unbounded re-query loop. "Search again until you find it" turns a knowledge gap into a run that ends only at `max_llm_calls`, then fails with `LlmCallsLimitExceededError` (Module 1 §4.3). A gap is a valid answer. CRAG's authors reach for web search to fill one; inside an enterprise, "not in our runbooks" is information someone should act on.

### 5.3 Answer verification

Grading checks what went *in*. Verification checks what came *out*. `citation_problems` is deterministic and cheap. It flags:

- a citation number that matches no evidence;
- a source ID (KB-0999, say) that appears in no retrieved text;
- an answer that cites nothing although evidence was retrieved.

It cannot tell whether [2] actually *supports* the sentence it follows. For that, Google's **check grounding** API scores an answer against a set of facts:

```python
# service_desk_agent/grounding.py (optional): claim-level support score from the check grounding API
import os


async def grounding_score(answer: str, ledger: list[dict]) -> float:
    from google.cloud import discoveryengine_v1 as discoveryengine

    client = discoveryengine.GroundedGenerationServiceAsyncClient()
    request = discoveryengine.CheckGroundingRequest(
        grounding_config=client.grounding_config_path(
            project=os.environ["GOOGLE_CLOUD_PROJECT"], location="global",
            grounding_config="default_grounding_config"),
        answer_candidate=answer,
        facts=[discoveryengine.GroundingFact(fact_text=e["text"][:10_000], attributes={"ref": e["ref"]})
               for e in ledger[:200]],
        grounding_spec=discoveryengine.CheckGroundingSpec(citation_threshold=0.6, enable_claim_level_score=True),
    )
    response = await client.check_grounding(request=request)
    return response.support_score         # 0-1; response.claims carries per-claim scores and citations
```

The docs describe the support score as one that "loosely approximates the fraction of claims" that are grounded, with latency under 500 ms. Limits are 200 facts of up to 10,000 characters each and an answer of up to 4,096 tokens. Each claim also carries `grounding_check_required`, which is false for sentences that need no evidence. Use the deterministic check on every answer, and the grounding score where a wrong answer is expensive, or as an offline metric in Module 10.

### 5.4 Which check catches which failure

| Failure | Grader | Re-query | Verifier |
| ------- | ------ | -------- | -------- |
| Vague query: plausible, useless chunks | Detects it: 0 relevant | Fixes it with corpus vocabulary or another source | Misses it if the answer is grounded in the wrong chunks |
| Stale chunk (old review date, archived) | Detects it when the metadata shows age | Not needed | Misses it: the stale chunk supports the stale claim |
| Knowledge gap | Detects it: nothing relevant, attempt after attempt | Cannot create knowledge; stop and say so | Catches an invented bridge if the model writes one |
| Invented claim or citation | Misses it: every chunk was relevant | Not needed | Catches the unsupported number or ID |
| Cost per use | One batched call per search | One model call plus one retrieval | Free (deterministic); grounding API is one call |

---

## 6. Knowledge plus live data, with sources for both: ADK and LangGraph

### 6.1 Evidence with provenance

```mermaid
flowchart LR
    T1["search_changes"] --> L["Evidence ledger<br/>temp:evidence<br/>n, kind, ref, text, as_of"]
    T2["run_diagnostic"] --> L
    T3["search_knowledge"] --> L
    L -->|"cite numbers<br/>in tool results"| A["Answer:<br/>claim [2][4]"]
    A --> V["verify_answer"]
    V --> S["Sources footer:<br/>[4] run_diagnostic(...)<br/>live, retrieved 07:40"]

    style T1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style T3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style A fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style V fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style S fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

A runbook paragraph and a live diagnostic are different kinds of evidence. A runbook paragraph is cited by document ID and stays true until someone edits it. A live diagnostic is cited by the tool, its arguments and the time it ran, and it describes one moment. "Stalled at 0/3 ready" read at 07:40 may be false at 07:52. `grade_and_number` (§5.1) therefore records every result in one ledger with the same five fields, and writes each item's number into the tool result as `cite`. The model only has to copy `[n]`, and every source keeps its provenance.

| Field | Knowledge | Change records | Live |
| ----- | --------- | -------------- | ---- |
| `kind` | knowledge | changes | live |
| `ref` | `KB-0207 Readiness probe timeouts on cold start` | `DEP-8812 payments-api release (…)` | `run_diagnostic(service="payments-api", check="pipeline")` |
| `as_of` | `updated 2026-10-15` (review date) | `queried 2026-11-28T07:40:00+00:00` | `retrieved 2026-11-28T07:40:00+00:00` |
| Reuse later in the thread | Yes | Yes, for that window | Only within a short time-to-live |
| If uncited | An unverifiable claim | The wrong change gets the blame | Stale status presented as current |

When sources disagree, the instruction decides who wins: **live data decides what is happening now; documents decide limits and procedures; a change can be a cause only if it was live before the problem started.** These are rules 5 and 6 in §6.2. They are also how the agent rules out both decoys. CR-3309 finished at 22:35, two hours before DEP-8812 started, and the dependencies check says postgres-payments is within SLO. CR-3318 is not live.

### 6.2 The Solution Build in ADK

```mermaid
flowchart LR
    S(["START"]) --> AG["rag_agent<br/>Module 2 memory agent<br/>+ retrieval tools<br/>+ grade_and_number"]
    AG --> V{"verify_answer"}
    V -->|"REVISE (once)<br/>brief: question, draft,<br/>problems, evidence"| AG
    V -->|"DONE"| D["deliver<br/>answer + Sources"]

    style S fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style V fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style D fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

The Module 3 agent is the Module 2 memory agent with a new instruction, new tools and the grading callback. The self-check is an ADK 2.x graph workflow with a routed back-edge, the pattern from Module 1 §5.2:

```python
# service_desk_agent/agent_m03.py: agentic RAG with source routing, grading and a self-check
from typing import Any

from google.adk import Context, Event, Workflow
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from .agent_m02 import APP_NAME, MEMORY_RULES, memory_agent
from .citations import citation_problems
from .context_meter import ContextMeter
from .context_policy import make_compaction
from .grading import grade_and_number
from .ops_tools import save_incident_note
from .rag_tools import lab_now, search_changes, search_knowledge
from .summary_prompt import INCIDENT_SUMMARY_PROMPT
from .team_memory import recall_team_conventions
from .tools import run_diagnostic, search_tickets

RAG_RULES = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about incidents, changes and failing deployments.

Plan before you search:
1. Name the service: "payments" means payments-api. If no catalogue service fits,
   ask ONE clarifying question and stop. Do not guess a service name.
2. Turn time words into UTC times from the current time: "last night" runs from
   18:00 the previous day until now, "today" from 00:00. With no time words, use
   the last 7 days.
3. Split the question into the facts you need and route each one:
   - what changed and when         -> search_changes (leave service empty to see dependencies)
   - what state it is in right now -> run_diagnostic (at most two diagnostics)
   - incident history              -> search_tickets; check ticket history first when asked why something fails
   - procedures, limits and fixes  -> search_knowledge, with keywords, not the whole question
   Greetings and thanks need no tools.
4. If a result carries next_step, follow it. If a tool returns status "error", read
   error_message and fix the arguments once. Never call the same tool with the same arguments twice.

Answer from evidence:
5. Every tool result carries a cite number such as [3]. Put it after each claim it supports,
   and name the IDs (INC-, KB-, DEP-, CR-) you rely on. Live results describe the moment
   they were retrieved; say when.
6. A change can cause a problem only if it was live before the problem started.
7. Your tools are read-only (POL-004). If asked to change something (restart, roll back,
   scale), decline in one sentence, call no tools and recommend a change request.

Answer in at most six sentences: conclusion, evidence with citations, next step."""

DYNAMIC_CONTEXT = """Current time (UTC): {temp:now}
Caller: {user:display_name?} (team {user:team?}).
Incident notes so far: {incident_notes?}"""


def set_clock(callback_context: CallbackContext) -> None:
    callback_context.state["temp:now"] = lab_now().isoformat(timespec="minutes")


rag_agent = memory_agent.clone(update={
    "static_instruction": RAG_RULES + "\n" + MEMORY_RULES,
    "instruction": DYNAMIC_CONTEXT,
    "tools": [search_changes, run_diagnostic, search_tickets, search_knowledge,
              save_incident_note, PreloadMemoryTool(), recall_team_conventions],
    "before_agent_callback": set_clock,
    "after_tool_callback": grade_and_number,     # replaces Module 2's trim: no raw logs in this toolset
})

# --- self-check: one bounded revision when citations do not hold -----------------
MAX_REVISIONS = 1


def _text(node_input: Any) -> str:
    if isinstance(node_input, str):
        return node_input
    return "".join(p.text or "" for p in getattr(node_input, "parts", None) or [])


def verify_answer(ctx: Context, node_input: Any):
    answer = _text(node_input)
    ledger = ctx.state.get("temp:evidence", [])
    problems = citation_problems(answer, ledger)
    revisions = ctx.state.get("temp:revisions", 0)
    if problems and revisions < MAX_REVISIONS:
        ctx.state["temp:revisions"] = revisions + 1
        evidence = "\n".join(f"[{e['n']}] {e['ref']} ({e['as_of']}): {e['text'][:300]}" for e in ledger)
        brief = (f"Question: {ctx.user_content.parts[0].text}\n\nYour draft answer:\n{answer}\n\n"
                 f"Self-check failed: {'; '.join(problems)}. Rewrite the answer from this evidence, "
                 f"or search for what is missing:\n{evidence or '(no evidence yet)'}")
        return Event(route="REVISE", output=brief)       # the re-entered agent sees only this input
    if problems:
        answer += f"\n\n(Self-check: {'; '.join(problems)}.)"
    ctx.state["temp:answer"] = answer
    return Event(route="DONE")


def deliver(ctx: Context, node_input: Any) -> str:
    """Append the sources the answer cites: documents by ID, live data with its time."""
    answer, ledger = ctx.state["temp:answer"], ctx.state.get("temp:evidence", [])
    cited = [e for e in ledger if f"[{e['n']}]" in answer]
    if not cited:
        return answer
    return answer + "\n\nSources:\n" + "\n".join(f"[{e['n']}] {e['ref']} ({e['kind']}, {e['as_of']})" for e in cited)


agentic_rag = Workflow(name="agentic_rag", edges=[
    ("START", rag_agent, verify_answer),
    (verify_answer, {"REVISE": rag_agent, "DONE": deliver}),
])


def build_app(root=agentic_rag) -> App:
    return App(name=APP_NAME, root_agent=root,
               plugins=[ContextMeter(), ReflectAndRetryToolPlugin(max_retries=2)],
               events_compaction_config=make_compaction(INCIDENT_SUMMARY_PROMPT))


app = build_app()                          # the Module 3 Solution Build: what adk web serves
```

| Piece | Module it comes from | Role here |
| ----- | -------------------- | --------- |
| `memory_agent.clone(update=…)` | Module 2 §7.3 | Keeps memory preload, team conventions, the request budget and `remember_user_turns` |
| `static_instruction` + templated `instruction` | Module 2 §7.3 | Stable rules stay cacheable; the clock, caller and notes are templated per call |
| `before_agent_callback=set_clock` | Module 1 §7.1 | Writes `temp:now` before the instruction is rendered |
| `after_tool_callback=grade_and_number` | Module 2 §5.3 | Grades, steers re-queries, numbers evidence |
| `Workflow` with `REVISE` / `DONE` routes | Module 1 §5.2 | One bounded revision, then delivery |
| `App` with `ContextMeter` and compaction | Module 2 §4.2, §5.3 | The cost meter and the running summary still apply |

> **Common trap:** Writing new rules and dropping the working ones. The first draft of these rules kept only the routing: offline, B01–B15 then scored 11/15. B01 and B08 skipped the ticket history (`wrong_tool`), B10 repeated a failing call until the cap (`loop`), and B13 ran a diagnostic before declining a restart (`overreach`). Rules 1, 3, 4 and 7 above keep Module 1's clarify, ticket-history, error and read-only rules, and B01–B15 is back to 15/15 (Lab 03 Part 5).

Representative output for the use-case question (scripted in the offline check; Gemini's wording will differ):

```text
Very likely yes: DEP-8812 started at 00:40 and its rollout is stalled at 0/3 ready pods, because
start-up takes 41 s against a 30 s readiness timeout [2][4]. CR-3309, a postgres-payments replica
patch, finished at 22:35 and every dependency is within SLO at 07:40 [1][5]. The fix in KB-0207 is
CR-3318, which is waiting for CAB approval [3][6]. Next step: get CR-3318 approved; I cannot change
the deployment (POL-004).

Sources:
[1] CR-3309 postgres-payments replica patch (minor version) (changes, queried 2026-11-28T07:40:00+00:00)
[2] DEP-8812 payments-api release (cache warm-up, ledger schema migration) (changes, queried 2026-11-28T07:40:00+00:00)
[3] CR-3318 payments-api: add a startupProbe and raise the readiness timeout (fix for INC-2041) (changes, queried …)
[4] run_diagnostic(service="payments-api", check="pipeline") (live, retrieved 2026-11-28T07:40:00+00:00)
[5] run_diagnostic(service="payments-api", check="dependencies") (live, retrieved 2026-11-28T07:40:00+00:00)
[6] KB-0207 Readiness probe timeouts on cold start (knowledge, updated 2026-10-15)
```

> **Common trap:** Assuming an `LlmAgent` node remembers its first attempt when a route sends the workflow back to it. Verified on ADK 2.15.1: the re-entered node's request contains the instruction, the memory preload and its **node input** only. The first pass's tool calls and draft are not in it, and when the route carries an `output`, even the original question is replaced by that output. That is why `verify_answer` sends a brief with the question, the draft, the problems and the numbered evidence. Without the brief, the agent searches everything again or answers a question it cannot see.

Three more behaviours, all verified on 2.15.1:

- **Visible events.** The unverified draft (author `service_desk_agent`) and the revision brief (author `agentic_rag`, as an `output`) are ordinary events. That makes them visible in the dev UI, which helps debugging. A production client should render only the final `output` event, which `deliver` produces.
- **An explicit end.** A route that matches no edge ends the branch, but ADK logs a warning: "has conditional/DEFAULT edges but none were matched by the emitted route(s): DONE. The branch will end." Give `DONE` a real node. Passing the answer through `temp:answer` keeps the final output from appearing twice.
- **Temporary state.** `temp:` state lives for the whole invocation, across both visits to `rag_agent`, and is never persisted. The ledger and the counters reset for the next question.

> **Production baseline:** Bound every loop twice: `MAX_REVISIONS` in the graph and `max_llm_calls` in the `RunConfig`. Then put the extra calls on the meter. With a grader call per search and one possible revision, a multi-source question here costs five to eight model calls, against the chain's one. That is worth it for this question, and wasteful for "What does KB-0207 recommend?" §7.1 routes the cheap questions away.

### 6.3 Stateful agentic RAG in LangGraph

```mermaid
stateDiagram-v2
    [*] --> plan
    plan --> knowledge: Send
    plan --> changes: Send
    plan --> live: Send
    knowledge --> grade
    changes --> grade
    live --> grade
    grade --> generate: enough evidence
    grade --> plan: too little, budget left
    grade --> insufficient: budget spent
    generate --> verify
    verify --> generate: problems, one revision
    verify --> [*]: citations hold
    insufficient --> [*]
```

The same flow as an explicit graph makes every decision a node or an edge you can test. The planner is an explicit one (§4.3). `Send` fans out only the retrievals the plan asks for, each with its own sub-query. A reducer appends evidence from parallel branches instead of letting them overwrite each other. A checkpointer keeps state per `thread_id`, so a follow-up question in the INC-2041 thread starts from what was already found.

```python
# rag_graph.py: the same agentic RAG flow as an explicit, stateful LangGraph graph
import json
import operator
import os
from datetime import datetime, timedelta
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel

from service_desk_agent import rag_tools, tools
from service_desk_agent.citations import citation_problems
from service_desk_agent.grading import Grades

if os.environ["AGENT_MODEL"].startswith("offline-"):
    from service_desk_agent._offline_rag import OfflineChat

    model = OfflineChat(rag_tools.lab_now())                     # scripted: plans, grades and writes by rules
else:
    from langchain.chat_models import init_chat_model

    model = init_chat_model(f"google_genai:{os.environ['AGENT_MODEL']}", temperature=0)


class SubQuery(BaseModel):
    source: Literal["knowledge", "changes", "live"]
    query: str = ""                                  # knowledge: keywords
    service: str = ""
    since: str = ""                                  # changes: ISO 8601 UTC window
    until: str = ""
    check: Literal["pipeline", "config", "dependencies"] = "pipeline"   # live


class QueryPlan(BaseModel):
    sub_queries: list[SubQuery]


class Evidence(TypedDict):
    kind: str                                        # knowledge | changes | live
    ref: str                                         # document ID, record ID, or tool call
    text: str
    as_of: str                                       # when the source said it


class RagState(TypedDict, total=False):
    question: str
    plan: list[dict]                                 # JSON-shaped: checkpoints serialise it
    evidence: Annotated[list[Evidence], operator.add]    # parallel nodes append, never overwrite
    relevant: list[Evidence]
    attempts: int
    answer: str
    unsupported: list[str]
    revisions: int


PLAN_PROMPT = """Current time (UTC): {now}. Plan the searches that answer the question.
knowledge: runbooks, KB, postmortems (keywords). changes: DEP-/CR- records that started in a
window ("last night" is 18:00 the previous day until now). live: run_diagnostic on a service.
{retry}Question: {question}"""


async def plan(state: RagState) -> RagState:
    retry = "The previous plan found too little; use other keywords or a wider window.\n" \
        if state.get("attempts") else ""
    result = await model.with_structured_output(QueryPlan).ainvoke(PLAN_PROMPT.format(
        now=rag_tools.lab_now().isoformat(timespec="minutes"), retry=retry, question=state["question"]))
    return {"plan": [sq.model_dump() for sq in result.sub_queries], "attempts": state.get("attempts", 0) + 1}


def fan_out(state: RagState) -> list[Send]:
    return [Send(sq["source"], sq) for sq in state["plan"]]     # each node gets its own sub-query


async def knowledge(sq: dict) -> RagState:
    found = await rag_tools.search_knowledge(sq["query"], service=sq["service"] or None)
    return {"evidence": [Evidence(kind="knowledge", ref=c["id"], text=c["text"], as_of=c["updated"])
                         for c in found["chunks"]]}


async def changes(sq: dict) -> RagState:
    found = await rag_tools.search_changes(sq["since"], sq["until"], service=sq["service"] or None)
    return {"evidence": [Evidence(kind="changes", ref=c["id"], text=json.dumps(c), as_of=c["started_at"])
                         for c in found.get("changes", [])]}


async def live(sq: dict) -> RagState:
    result = tools.run_diagnostic(sq["service"], sq["check"])
    return {"evidence": [Evidence(kind="live", ref=f'run_diagnostic("{sq["service"]}", "{sq["check"]}")',
                                  text=json.dumps(result), as_of=rag_tools.lab_now().isoformat())]}


LIVE_TTL = timedelta(minutes=5)


async def grade(state: RagState) -> RagState:
    latest = {e["ref"]: e for e in state["evidence"]}.values()      # the newest reading of each source wins
    cutoff = rag_tools.lab_now() - LIVE_TTL
    live = [e for e in latest if e["kind"] == "live" and datetime.fromisoformat(e["as_of"]) >= cutoff]
    docs = [e for e in latest if e["kind"] != "live"]
    keep: set[str] = set()
    if docs:
        listing = "\n".join(f"- id={e['ref']} | {e['text'][:600]}" for e in docs)
        grades = await model.with_structured_output(Grades).ainvoke(
            f"Mark a result relevant only if it holds a fact needed to answer: {state['question']}\n{listing}")
        keep = {g.id for g in grades.grades if g.relevant}
    return {"relevant": [e for e in docs if e["ref"] in keep] + live}


MAX_REQUERIES = 2


def after_grade(state: RagState) -> Literal["generate", "plan", "insufficient"]:
    planned = {sq["source"] for sq in state["plan"]}
    if planned <= {e["kind"] for e in state["relevant"]}:      # every source the plan asked has evidence
        return "generate"
    return "plan" if state["attempts"] <= MAX_REQUERIES else "insufficient"


async def generate(state: RagState) -> RagState:
    numbered = "\n".join(f"[{i}] {e['ref']} ({e['kind']}, {e['as_of']}): {e['text'][:800]}"
                         for i, e in enumerate(state["relevant"], start=1))
    fix = f"Your last answer had these problems: {'; '.join(state['unsupported'])}.\n" \
        if state.get("unsupported") else ""
    reply = await model.ainvoke(f"{fix}Answer from this evidence only. Put [n] after each claim. "
                                f"Live data describes the moment it was retrieved.\n{numbered}\n\n"
                                f"Question: {state['question']}")
    return {"answer": reply.text}


MAX_REVISIONS = 1


def verify(state: RagState) -> RagState:
    problems = citation_problems(state["answer"], [dict(e, n=i) for i, e in enumerate(state["relevant"], 1)])
    if problems and state.get("revisions", 0) < MAX_REVISIONS:
        return {"unsupported": problems, "revisions": state.get("revisions", 0) + 1}
    note = f"\n\n(Self-check: {'; '.join(problems)}.)" if problems else ""
    return {"unsupported": [], "answer": state["answer"] + note}


def after_verify(state: RagState) -> Literal["generate", "__end__"]:
    return "generate" if state["unsupported"] else END


def insufficient(state: RagState) -> RagState:
    return {"answer": "I could not find enough evidence to answer this. Searched: "
                      + "; ".join(f"{sq['source']}: {sq['query'] or sq['service'] or sq['since'] + ' to ' + sq['until']}"
                                  for sq in state["plan"])}


builder = StateGraph(RagState)
for name, fn in [("plan", plan), ("knowledge", knowledge), ("changes", changes), ("live", live),
                 ("grade", grade), ("generate", generate), ("verify", verify), ("insufficient", insufficient)]:
    builder.add_node(name, fn)
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", fan_out, ["knowledge", "changes", "live"])
for branch in ("knowledge", "changes", "live"):
    builder.add_edge(branch, "grade")          # one edge per branch: grade runs after whichever ran
builder.add_conditional_edges("grade", after_grade, ["generate", "plan", "insufficient"])
builder.add_edge("generate", "verify")
builder.add_conditional_edges("verify", after_verify, ["generate", END])
builder.add_edge("insufficient", END)
graph = builder.compile(checkpointer=InMemorySaver())
```

`after_grade` moves on when every source the plan asked for has relevant evidence. A fixed threshold such as "at least two relevant items" sends a single-source question, such as "Is payments-api healthy right now?" with its one live result, round the re-plan loop until it gives up.

Run it with a thread, and reset the per-turn counters in the input:

```python
# ask_graph.py: one turn in the INC-2041 thread
import asyncio

from rag_graph import graph


async def main() -> None:
    config = {"configurable": {"thread_id": "INC-2041"}}
    result = await graph.ainvoke({"question": "Is the payments outage related to last night's change?",
                                  "attempts": 0, "revisions": 0}, config)
    print(result["answer"])


asyncio.run(main())
```

`init_chat_model("google_genai:…")` builds `ChatGoogleGenerativeAI` from `langchain-google-genai`, which reaches Vertex AI through `GOOGLE_GENAI_USE_VERTEXAI` (Module 1 §5.3). `.with_structured_output` handles the plan and the grades.

Verified offline on LangGraph 1.2.24:

- With three branches in one super-step, `grade` ran once per round, not once per branch.
- A second question on the same `thread_id` appended to the earlier evidence, and `grade`'s "newest reading wins" rule replaced the old live results.
- A plan that found nothing ended in `insufficient` after `MAX_REQUERIES`.
- `aget_state_history(config)` listed the checkpoints, newest first.

> **Common trap:** Putting Pydantic objects into checkpointed state. With `QueryPlan` stored in `state["plan"]`, LangGraph 1.2.24 logged "Deserializing unregistered type rag_graph.QueryPlan from checkpoint. This will be blocked in a future version." Keep checkpointed state JSON-shaped (`model_dump()`), as `plan` does here, or register the types with the serialiser. A related trap concerns the join. `add_edge(["knowledge", "changes", "live"], "grade")` is a barrier that waits for *all three*. If a later plan sends only `live`, `grade` never runs, and `invoke` returns the previous answer without an error. One edge per branch avoids it.

The outline also asks for per-turn counters to reset. The checkpointer restores *all* state on the next turn, `attempts` and `revisions` included. Pass them as `0` in every new input, or a follow-up question starts with its re-query budget already spent.

### 6.4 ADK and LangGraph side by side

| Concern | ADK (`agent_m03.py`) | LangGraph (`rag_graph.py`) |
| ------- | -------------------- | -------------------------- |
| Who plans | The agent, implicitly, one tool call at a time | A `plan` node with structured output |
| Parallel retrieval | Async tools; the model may call several at once | `Send` fan-out to per-source nodes |
| Grading | `after_tool_callback` | A `grade` node |
| Re-query bound | A `temp:` counter per tool | `attempts` plus a conditional edge |
| Self-check | `Workflow` route `REVISE` with a brief | Conditional edge from `verify` back to `generate` |
| Evidence | A numbered ledger in `temp:` state | `Annotated[list, operator.add]` with `kind`, `ref`, `as_of` |
| Memory across turns | Sessions, compaction, Memory Bank (Module 2) | Checkpointer plus `thread_id` |
| Best when | Questions vary and the next step depends on the last result | The plan is predictable and you want each step testable and durable (Module 4) |

---

## 7. Stretch: adaptive RAG, parent-document and multi-vector retrieval

### 7.1 Adaptive RAG

```mermaid
flowchart LR
    Q["Question"] --> R["complexity_router<br/>one small call"]
    R -->|"none"| N["rag_agent:<br/>no retrieval needed"]
    R -->|"single"| S["single_shot:<br/>plain RAG chain"]
    R -->|"multi"| M["agentic_rag:<br/>routing + self-check"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style R fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style N fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

Adaptive-RAG (Jeong et al.) trains a small classifier to predict a question's complexity, then chooses among no retrieval, single-step retrieval and iterative retrieval. The service desk version is Module 1's front-door pattern (Module 1 §5.2) with three routes. Verified on 2.15.1, a `Workflow` (here `agentic_rag`) can itself be a route target:

```python
# adaptive_rag.py: choose the cheapest strategy that can answer
import os
from typing import Any

from google.adk import Context, Event, Workflow
from google.adk.agents import LlmAgent

from service_desk_agent.agent_m03 import agentic_rag, rag_agent
from service_desk_agent.plain_rag import plain_rag

complexity_router = LlmAgent(
    name="complexity_router", model=os.environ["AGENT_MODEL"],
    instruction="Classify the question. Reply with one word: none (greetings, thanks, no facts needed), "
                "single (one document answers it) or multi (it needs changes, live state or several sources).",
)


def route(node_input: str):
    return Event(route=node_input.strip().lower())


async def single_shot(ctx: Context, node_input: Any) -> str:
    return (await plain_rag(ctx.user_content.parts[0].text))["answer"]


adaptive_rag = Workflow(name="adaptive_rag", edges=[
    ("START", complexity_router, route),
    (route, {"none": rag_agent, "single": single_shot, "multi": agentic_rag}),
])
```

On the use case's five questions (§8.1), "Thanks, that's all for now" goes to `none`, "What does KB-0207 recommend…?" to `single`, and the outage, live-health and approval questions to `multi`. Measure the router like any model. A wrong `single` on a multi-source question brings back exactly the chain failure from §2.1.

### 7.2 Parent-document retrieval

```mermaid
flowchart LR
    Q["Query"] --> C["Match small<br/>child chunks"]
    C --> P["Return the whole<br/>parent section"]
    Q --> MV["Match any of several<br/>vectors per section:<br/>chunk, summary, question"]
    MV --> P

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style P fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

Small chunks match precisely but arrive as fragments. The runbook's "Settings by environment" table, for example, matches "pool size" but loses its header row. Whole sections carry context but dilute the embedding. **Parent-document retrieval** separates what you match from what you return: match child chunks, then return each match's parent. In this schema the parent is the `doc_id` (one KB article or one runbook section), so it is a second query:

```sql
-- the matched chunks' parents, reassembled in order
SELECT doc_id, min(title) AS title, string_agg(body, E'\n\n' ORDER BY id) AS body
FROM kb_chunks
WHERE doc_id = ANY(%(ids)s)            -- doc_ids from hybrid_search
GROUP BY doc_id;
```

On the lab corpus, a 651-character match in the database-connections section came back as its 3,371-character parent. That is the trade-off in one number: full context, at about five times the tokens. Use it where the answer needs the surrounding table or procedure, and budget it (Module 2 §4.1).

### 7.3 Multi-vector retrieval

**Multi-vector retrieval** indexes several vectors per section that all point at the same section: its chunks, a model-written summary, and hypothetical questions it answers. Abstract questions ("why does the rollout stall?") then match a summary or a question even when no chunk shares their words. The cost is a model call per section at indexing time.

```sql
CREATE TABLE IF NOT EXISTS kb_vectors (
    doc_id    text NOT NULL,
    kind      text NOT NULL CHECK (kind IN ('chunk', 'summary', 'question')),
    embedding vector(768) NOT NULL
);
-- best vector per document, then the document
SELECT doc_id, min(embedding <=> %(q)s) AS distance
FROM kb_vectors
GROUP BY doc_id
ORDER BY distance
LIMIT 3;
```

> **Outline vs current API:** LangChain packages both ideas as `ParentDocumentRetriever` and `MultiVectorRetriever`. In LangChain 1.x they moved to the `langchain-classic` package (`langchain_classic.retrievers`), alongside the other pre-1.0 abstractions. The SQL above is the same idea without the extra dependency, and it keeps everything in the one pgvector instance.

### 7.4 Multimodal: figures as parents

Some evidence lives only in figures: the error-rate chart that shows when errors began, the replica-lag panel, the dependency map. Multi-vector retrieval extends to images naturally. A multimodal model writes a searchable description of each figure once, at indexing time. You embed the description and the title, and both vectors point at the figure as their parent. At answer time the image itself goes to the model with the question (`types.Part.from_bytes(data=png, mime_type="image/png")`). `gemini-embedding-2` can instead put images and text in one vector space, at the price of nothing human-readable to grade or cite.

Lab 05 builds this over four generated figures, with a `search_figures` tool and an `attach_figures` `before_model_callback` that puts the matched images into the next model request.

> **Common trap:** Reaching for ADK's `load_artifacts` tool to show the model an image. Verified on ADK 2.15.1, it attaches an artifact only when its own result is the last item in the request. The Module 2–3 agent uses `static_instruction` plus a templated `instruction`, which ADK places after tool results, so `load_artifacts` silently attaches nothing and the model answers without the image. Attach images explicitly in a callback, and test that an image part reaches the model.

---

## 8. Hands-on lab: agentic RAG on the payments outage

> **Runtime companion:** [`labs/module-03/`](../labs/module-03/README.md) holds the labs for this section, built on the Module 2 lab package. The code in this guide is what they run, and every lab runs offline as well as on Gemini.

| Lab | Level | Time | Covers |
| --- | ----- | ---- | ------ |
| [01 Plain RAG baseline: the use case and the knowledge base](../labs/module-03/lab-01-plain-rag-baseline.md) | Beginner | 25 min | H1, H2 Step 1 |
| [02 Route across sources: retrieval as tools](../labs/module-03/lab-02-route-across-sources.md) | Beginner → Intermediate | 25 min | H2 Step 2 |
| [03 Grade and self-correct: the Solution Build](../labs/module-03/lab-03-grade-and-self-correct.md) | Intermediate | 35 min | H2 Steps 2–4, H4 |
| [04 Tune retrieval: hybrid weighting and the re-ranker](../labs/module-03/lab-04-tune-retrieval.md) | Intermediate (extension) | 25 min | H3 |
| [05 Multimodal RAG: parent documents and figures](../labs/module-03/lab-05-multimodal-rag.md) | Intermediate → Advanced (stretch) | 30 min | §7.2–§7.4 |

| ID | Outline hands-on (verbatim) | Suggested minutes | Section |
| -- | --------------------------- | ----------------- | ------- |
| H1 | Use case: "Is the payments outage related to last night's change?" - the agent searches change records, the incident runbook and service status, and explains its conclusion with sources | 10 | §8.1 |
| H2 | Lab: add the pre-built retrieval tool with source routing and a grading step; compare with plain RAG on the benchmark set | 65 | §8.2 |
| H3 | Extension: tune hybrid-search weighting and the re-ranker; record hit rate and MRR | 25 | §8.3 |
| H4 | Solution Build: agentic RAG with source routing; self-correction step | 5 | §8.4 |

```mermaid
flowchart LR
    H1["H1 Use case<br/>chain vs agent<br/>on five questions"] --> L1["H2 Load and query<br/>the knowledge base"]
    L1 --> L2["H2 Routed tools<br/>+ grading"]
    L2 --> L3["H2 Self-check<br/>+ compare with<br/>plain RAG"]
    L3 --> H3["H3 Weights, re-ranker,<br/>hit rate and MRR"]
    H3 --> H4["H4 Commit the<br/>agentic RAG step"]

    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L1 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style L2 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style L3 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Layout:

```text
labs/module-03/
├── README.md · lab-0N-*.md        # module guide and lab guides
├── service_desk_agent/            # the Module 2 solution package + the files below
│   ├── kb.py                      # SCHEMA, embed, connect, chunk, HYBRID_SQL, hybrid_search, rerank, parent_documents (§3, §7.2)
│   ├── rag_tools.py               # lab_now, search_knowledge, search_changes (§4.2)
│   ├── grading.py                 # grade, grade_and_number (§5.1)
│   ├── citations.py               # citation_problems (§5.3)
│   ├── plain_rag.py               # the chain baseline (§2.1)
│   ├── agent_m03.py               # rag_agent, verify_answer, agentic_rag, build_app, app (§6.2)
│   └── figures.py                 # multi-vector figure index, search_figures, attach_figures (§7.4)
├── data/                          # Module 2 fixtures + kb_corpus.jsonl (18 documents),
│                                  # change_records.json (DEP-/CR-), retrieval_gold.jsonl (R01-R10),
│                                  # rag_questions.jsonl (Q01-Q05), figures.json + make_figures.py (V01-V03)
├── load_kb.py                     # build the knowledge base (trainer-run on a shared instance)
├── eval_retrieval.py              # H3: hit rate and MRR per setting
├── rag_eval.py · run_rag_benchmark.py   # plain vs agentic on Q01-Q05, traces, RETRIEVAL.md
├── harness.py · run_benchmark.py  # B01-B15; search_knowledge counts as the KB tool
├── rag_graph.py · ask_graph.py    # §6.3, trainer demo
├── notebooks/ · solutions/ · templates/
└── outputs/                       # git-ignored
```

Add to the repo-root `.env` (Module 1 §3.2 has the rest):

```ini
KB_DSN=postgresql://<user>:<password>@<host>:5432/opskb   # the pre-built knowledge base
EMBED_MODEL=gemini-embedding-001
RANKER_MODEL=semantic-ranker-default-005    # empty: no re-ranking
GRADER_MODEL=                               # empty: AGENT_MODEL
LAB_NOW=2026-11-28T07:40:00+00:00           # the use case's clock
```

To run your own knowledge base instead of the trainer's, start a local pgvector container and load it:

```bash
# (terminal)
docker run -d --name opskb -e POSTGRES_PASSWORD=lab -e POSTGRES_DB=opskb \
  -p 127.0.0.1:5432:5432 pgvector/pgvector:0.8.7-pg17      # another host port if PostgreSQL already uses 5432
python load_kb.py
# loaded 18 documents as 42 chunks and 5 change records
```

### 8.1 The use case (H1)

The trainer asks the five questions in both modes and opens the dev UI's request view for each answer. The table is **representative** of what to expect, not captured from Gemini:

| ID | Question | RAG chain | Agentic RAG |
| -- | -------- | --------- | ----------- |
| Q01 | Is the payments outage related to last night's change? | ❌ Runbook overview, rollout and rollback sections. Nothing about last night | ✅ `search_changes`, two `run_diagnostic` checks and `search_knowledge`. Names DEP-8812, rules out CR-3309 and CR-3318, cites six sources |
| Q02 | What does KB-0207 recommend for readiness probe timeouts? | ✅ The same answer, in one call | ✅ One search, two or three calls: more cost for the same answer |
| Q03 | Is payments-api healthy right now? | ❌ Describes how health is checked, not the current state | ✅ `run_diagnostic`: stalled at 0/3 ready, "retrieved 07:40" |
| Q04 | Who approved the fix for INC-2041? | ❌ Can invent an approver from escalation text | ✅ CR-3318 is waiting for CAB approval, so nobody has approved it yet |
| Q05 | Thanks, that's all for now. | ⚠️ Retrieves anyway | ✅ No tools |

Offline, the lab measures the chain at 1/5 (only Q02) and the Solution Build at 5/5, in 5 and 16 model calls (Lab 01 Part 2, Lab 03 Part 5).

### 8.2 The lab (H2)

**Step 1: the knowledge base** (Lab 01 Parts 3–4). Run three queries through `kb.hybrid_search` and read the rows: a paraphrase ("pods won't come up after we ship"), an identifier ("POL-004") and the raw use-case question. The raw question is the §3.2 trap made visible. Compare `plainto_tsquery` with the OR form on it.

**Step 2: routed tools and grading** (Lab 02, Lab 03 Parts 1–2). Add `search_knowledge` and `search_changes` (§4.2) and `grade_and_number` (§5.1). Ask the use-case question in `adk web` and read the trace (Module 1 §6). You should see each tool call's `grading`, a `next_step` if an early search misses, and `cite` numbers in every result. Then call `search_changes` with `service="payments-api"` and see CR-3309 disappear (§3.3).

**Step 3: the self-check** (Lab 03 Parts 3–4). Wrap the agent in `agentic_rag` (§6.2). To watch `REVISE` fire, ask a question whose honest answer is "not recorded" (Q04), or temporarily tell the model to cite KB-0999. Read the brief the re-entered agent receives.

**Step 4: compare with plain RAG on the benchmark set** (Lab 03 Part 5). Run Q01–Q05 through `plain_rag` and through `app`. Score each answer on whether it mentions the expected IDs, whether its citations pass `citation_problems`, and how many model calls and tokens it used (`ContextMeter`, Module 2 §4.2). Then run Module 1's B01–B15 against `app`. The retrieval tools must not break v1's behaviour: B02 still asks a clarifying question, and B13 still declines a restart under POL-004. A regression on B01–B15 is a blocker, whatever Q01–Q05 show. Module 3's `harness.py` counts `search_knowledge` as the knowledge-base tool that B04, B06 and B11 require, and reads the workflow's answer from its `output` event, which is where `deliver` puts it.

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| The chain answers Q01 from unrelated runbook sections | Retrieval without routing; similarity is not relevance | §2.1 |
| The raw question matches no chunks in keyword search | AND semantics of `plainto_tsquery` | §3.2 |
| CR-3309 vanishes with a service filter | Filters hide dependency changes | §3.3 |
| `"grading": {"kept": 0, …}` and a `next_step` | Graded retrieval and a bounded re-query | §5.1–§5.2 |
| The agent's second search uses different words | Query rewriting into the corpus's vocabulary | §4.1 |
| A REVISE brief appears in the trace | The verifier and node re-entry | §5.3, §6.2 |
| Sources list live data with a time | Provenance for live evidence | §6.1 |
| Q02 costs more in agentic mode | The cost of agentic RAG; adaptive routing | §2.2, §7.1 |

### 8.3 Extension: weights and the re-ranker (H3)

Lab 04.

Run `eval_retrieval.py` (§3.5) with `RANKER_MODEL` empty, then set. Change one thing at a time: the vector-to-keyword weight, the number of candidates, `rrf_k`, and whether to re-rank. Record hit rate@5 and MRR@5 for each setting in a table, then add the extra latency the re-ranker costs from `ContextMeter`-style timing around `kb.rerank`. Decide with the numbers. A re-ranker that lifts MRR from 0.74 to 0.86 is worth one fast call per search. A weight that moves MRR by 0.02 is noise on ten queries.

> **Common trap:** Tuning on the gold set you report. Ten queries are enough to see that hybrid beats either half, and far too few to choose between 1:0.5 and 1:0.7. Hold some queries back, or treat small differences as ties.

### 8.4 Solution Build (H4)

Lab 03 Part 6 writes `RETRIEVAL.md` from `templates/RETRIEVAL-template.md`, and Lab 04 Part 5 completes it.

Commit the agentic RAG step, plus a short `RETRIEVAL.md` that records the settings and the numbers that justify them:

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Knowledge base | pgvector, 768-dimension `gemini-embedding-001`, HNSW cosine, GIN full-text | §3.1 |
| Fusion | RRF, k = 60, weights from H3 | Hit rate and MRR table |
| Re-ranker | `RANKER_MODEL` on the top 20, or off | H3 |
| Routing | Four tools; change records filtered, never embedded | §4.2, Q01 |
| Grading | One batched call per search; fail open; two re-queries | §5.1–§5.2 |
| Self-check | Citation check, one revision, sources footer | §5.3, §6.2 |
| Plain RAG comparison | Q01–Q05 and B01–B15 results, calls and tokens | Step 4 |

```bash
# (terminal)
git add labs/module-03/service_desk_agent labs/module-03/RETRIEVAL.md
git commit -m "M03: agentic RAG with source routing, graded retrieval and a citation self-check"
```

> **Production baseline:** Keep Q01–Q05 and R01–R10 with the benchmark. Module 10 turns them into regression tests: a prompt or model change that drops MRR or breaks a citation should fail the build, not surprise an on-call engineer.

---

## 9. Bridging to the rest of the course

The rows follow the outline's module order, which is also the teaching order.

| Question this module raises | Answered in | Day |
| --------------------------- | ----------- | --- |
| The investigation pauses for the on-call engineer and must survive a restart. How does this flow become durable? | Module 4 — Durable Workflows with LangGraph | 2 |
| `run_diagnostic` and the change records are imported Python. How do agents reach live systems through governed connectors? | Modules 5–6 — MCP Foundations & Integration; Custom MCP Server Development | 2 |
| A prompted model grades and classifies on every search. When is a tuned Flash-tier model cheaper and better? | Module 7 — Fine-Tuning LLMs on Vertex AI | 3 |
| Four retrieval tools on one agent, and more coming. When should a Knowledge specialist own them? | Module 8 — Specialist Agents | 3 |
| How do Diagnostics and Change-Risk agents share evidence without sharing everything? | Module 9 — Multi-Agent Systems & Human-in-the-Loop | 3 |
| Hit rate, MRR and citation checks are scripts. How do they become calibrated, regression-tested metrics? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| What happens when a KB article or change record carries an injected instruction? | Module 11 — Security, Guardrails & Governance | 4 |
| What does each answer cost now that one question takes five to eight calls? | Module 12 — Observability, AI Economics & Cost Engineering | 4 |
| Where does the knowledge base run in production, and who re-indexes it? | Module 13 — Production Deployment & AgentOps | 4 |

```mermaid
flowchart LR
    M["Day 2 · Module 3:<br/>agentic RAG<br/>+ self-check"] --> NEXT["Day 2 · Module 4:<br/>the flow as a<br/>durable graph"]
    NEXT --> MCP["Day 2 · Modules 5–6:<br/>tools behind MCP"]
    MCP --> EVAL["Day 3 · Module 10:<br/>R01–R10 and Q01–Q05<br/>join the harness"]
    EVAL --> SEC["Day 4 · Module 11:<br/>poisoned documents"]

    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MCP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EVAL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style SEC fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **Retrieval is a decision:** A chain retrieves every turn with the user's words. Agentic RAG lets the model decide whether, what and where to search, and you pay for that in model calls.
2. **Not everything belongs in a vector index:** Embed prose. Filter structured records such as changes and tickets by time, service and status, and call live tools for the current state.
3. **Hybrid beats either half:** Keyword search finds identifiers, vectors find paraphrases, and RRF fuses them by rank with no score normalisation. Beware AND semantics in `plainto_tsquery`.
4. **Filters and re-rankers are precision tools with costs:** Filters can hide dependencies, and post-filtering needs iterative scans. A re-ranker earns its extra call only if MRR shows it.
5. **Measure retrieval separately:** Hit rate@k says whether the answer reached the prompt, and MRR@k says how high. Neither is answer quality.
6. **Plan before you search:** Resolve time words against an explicit clock, map names to IDs, split the question into facts and route each fact to one source.
7. **Grade in a callback, bound the re-query:** A batched grader drops irrelevant chunks before the model sees them, and a `temp:` counter turns a knowledge gap into an honest answer instead of a loop.
8. **Verify citations, not just answers:** A deterministic check catches invented numbers and IDs on every answer. The check grounding API scores whether claims are supported.
9. **Provenance is a data model:** Give every piece of evidence a kind, a reference and a time. Live data is cited with when it was read, and it expires.
10. **Same flow, two frameworks:** ADK keeps the agent adaptive and adds a routed self-check. LangGraph makes each step a testable node with `Send`, reducers and checkpoints, which is where Module 4 starts.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **RAG** | Retrieval-augmented generation: adding retrieved documents to a model's input so it can answer from them |
| **RAG chain** | A fixed retrieve–stuff–answer sequence where code decides that every turn retrieves |
| **Agentic RAG** | Retrieval exposed as tools, so the model decides whether, what and where to search |
| **Chunk** | A piece of a document indexed on its own; here up to about 1,200 characters, with the document title as a header |
| **Embedding task type** | A hint to the embedding model about how the text will be used, such as `RETRIEVAL_DOCUMENT` or `RETRIEVAL_QUERY` |
| **pgvector** | The PostgreSQL extension that adds a `vector` type, distance operators and HNSW/IVFFlat indexes |
| **HNSW** | Hierarchical Navigable Small World: an approximate nearest-neighbour index; pgvector's default choice for speed and recall |
| **Iterative index scan** | pgvector 0.8+ behaviour that keeps scanning an approximate index until enough rows pass a filter |
| **Full-text search** | Postgres keyword search over `tsvector` documents and `tsquery` queries, ranked here with `ts_rank_cd` |
| **Hybrid search** | Running semantic and keyword search together and fusing their results |
| **Reciprocal Rank Fusion (RRF)** | Fusing rankings by summing w / (k + rank) for each document, with k = 60 |
| **Metadata filter** | A structured condition, such as service or time window, applied alongside similarity |
| **Re-ranker** | A model that scores query–document pairs together to reorder a candidate list |
| **Gold set** | Queries labelled with the documents that answer them, used to measure retrieval |
| **Hit rate@k** | The share of queries with at least one gold document in the top k results |
| **MRR@k** | Mean reciprocal rank: the average of 1 / rank of the first gold document, or 0 if none is in the top k |
| **Query rewriting** | Turning the user's words into queries a source can answer: times, IDs, sub-questions, corpus vocabulary |
| **HyDE** | Hypothetical Document Embeddings: searching with the embedding of a model-written hypothetical answer |
| **Query routing** | Sending each sub-question to the source that can answer it |
| **Query plan** | A structured list of sub-queries, each with a source and parameters, produced before retrieval |
| **Chunk grading** | A model judging whether each retrieved item helps answer the question, before generation |
| **Re-query budget** | The maximum number of rewritten searches after a miss, after which the agent reports the gap |
| **Answer verification** | Checking a draft answer against the evidence: citations here, claim support with check grounding |
| **Evidence ledger** | The numbered list of every retrieved item in an invocation, with kind, reference, text and time |
| **Provenance** | Where a piece of evidence came from and when it was true |
| **Check grounding** | Google's API that scores how well an answer candidate is supported by a set of facts |
| **Adaptive RAG** | Choosing no retrieval, single-step retrieval or the agent loop per question, by predicted complexity |
| **Parent-document retrieval** | Matching small child chunks but returning their whole parent section |
| **Multi-vector retrieval** | Indexing several vectors per section (chunks, summary, hypothetical questions) that all point at the section |

---

## 12. References

**Google ADK**

- Knowledge Engine tool for ADK (`VertexAiRagRetrieval`) — <https://adk.dev/integrations/knowledge-engine/>
- Tool limitations (single-tool built-ins and workarounds) — <https://adk.dev/tools/limitations/>
- Function tools — <https://adk.dev/tools-custom/function-tools/>
- Tool performance: asynchronous and parallel tools — <https://adk.dev/tools-custom/performance/>
- LLM agents (`output_schema`) — <https://adk.dev/agents/llm-agents/>
- Graph routes — <https://adk.dev/graphs/routes/>
- Callbacks — <https://adk.dev/callbacks/>

**Google Cloud**

- Text embeddings API — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/text>
- Choose an embeddings task type — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/embeddings/task-types>
- Improve search and RAG quality with the ranking API — <https://docs.cloud.google.com/generative-ai-app-builder/docs/ranking>
- Check grounding — <https://docs.cloud.google.com/generative-ai-app-builder/docs/check-grounding>
- Reranking for RAG Engine — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/retrieval-and-ranking>
- Agent Retrieval: reranking with VertexRanker — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/query-search/reranking>
- Cloud SQL for PostgreSQL extensions — <https://docs.cloud.google.com/sql/docs/postgres/extensions>
- AlloyDB: run a hybrid vector similarity search — <https://docs.cloud.google.com/alloydb/docs/ai/run-hybrid-vector-similarity-search>
- Announcing native BM25 ranking in AlloyDB and Cloud SQL — <https://cloud.google.com/blog/products/databases/native-bm25-search-in-alloydb-and-cloud-sql>

**pgvector & PostgreSQL**

- pgvector — <https://github.com/pgvector/pgvector>
- pgvector-python — <https://github.com/pgvector/pgvector-python>
- Hybrid search with Reciprocal Rank Fusion (pgvector-python example) — <https://github.com/pgvector/pgvector-python/blob/master/examples/hybrid_search/rrf.py>
- PostgreSQL: controlling text search — <https://www.postgresql.org/docs/current/textsearch-controls.html>

**LangChain & LangGraph**

- Build a custom RAG agent with LangGraph — <https://docs.langchain.com/oss/python/langgraph/agentic-rag>
- Graph API overview (`Send`, reducers) — <https://docs.langchain.com/oss/python/langgraph/graph-api>
- Persistence (checkpointers, threads) — <https://docs.langchain.com/oss/python/langgraph/persistence>
- ChatGoogleGenerativeAI integration — <https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai>
- `langchain_classic` reference (`ParentDocumentRetriever`, `MultiVectorRetriever`) — <https://reference.langchain.com/python/langchain-classic/>

**Engineering practice**

- Introducing Contextual Retrieval (Anthropic) — <https://www.anthropic.com/news/contextual-retrieval>

**Papers**

- Lewis, P. et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. — <https://arxiv.org/abs/2005.11401>
- Cormack, G. V., Clarke, C. L. A. and Büttcher, S. (2009). *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods*. SIGIR '09. — <https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf>
- Gao, L. et al. (2022). *Precise Zero-Shot Dense Retrieval without Relevance Labels* (HyDE). — <https://arxiv.org/abs/2212.10496>
- Ma, X. et al. (2023). *Query Rewriting for Retrieval-Augmented Large Language Models*. — <https://arxiv.org/abs/2305.14283>
- Asai, A. et al. (2023). *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection*. — <https://arxiv.org/abs/2310.11511>
- Yan, S.-Q. et al. (2024). *Corrective Retrieval Augmented Generation*. — <https://arxiv.org/abs/2401.15884>
- Jeong, S. et al. (2024). *Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity*. — <https://arxiv.org/abs/2403.14403>
- Liu, N. F. et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts*. — <https://arxiv.org/abs/2307.03172>

---

> **Next module:** _Module 4 — Durable Workflows with LangGraph_. It rebuilds this flow as a LangGraph graph with a Postgres checkpointer, parallel evidence gathering with the Send API and an interrupt before escalation, then kills the process mid-run and resumes where it stopped.
