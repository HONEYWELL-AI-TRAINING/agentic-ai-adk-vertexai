# Module 3 Labs — Agentic RAG

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6)
> **Companion guide:** [`guides/module-03-agentic-rag.md`](../../guides/module-03-agentic-rag.md) · **Deck:** [`presentations/module-03-agentic-rag.html`](../../presentations/module-03-agentic-rag.html)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. These labs deliver "agentic RAG": retrieval as tools the Service Desk Agent chooses, with source routing, graded chunks and a citation self-check, measured against plain RAG.)_

These labs start from the Module 2 Solution Build: the memory agent with its context policy. At
07:40 UTC on Saturday 28 November an engineer asks: *"Is the payments outage related to last
night's change?"* Lab 01 measures a RAG chain on that question and four others, and opens the
pre-built pgvector knowledge base. Lab 02 turns retrieval into tools the agent routes between.
Lab 03 adds a grading step and a citation self-check and writes the Solution Build, `RETRIEVAL.md`.
Lab 04 tunes hybrid search and the re-ranker. Lab 05 (stretch) takes retrieval to parent documents
and figures. Do the labs in order: each one reads what the previous one wrote.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Plain RAG baseline: the use case and the knowledge base](lab-01-plain-rag-baseline.md) | Beginner | 25 min | H1 · H2 (knowledge base) | Record the B01–B15 baseline, run Q01–Q05 through a chain, explore the knowledge base, see the AND trap, recap hit rate and MRR |
| 02 | [Route across sources: retrieval as tools](lab-02-route-across-sources.md) | Beginner → Intermediate | 25 min | H2 (tools, routing) | Call each source, read a routed trace, fix a docstring that hides a dependency change, remove the clock, route Q01–Q05 |
| 03 | [Grade and self-correct: the Solution Build](lab-03-grade-and-self-correct.md) | Intermediate | 35 min | H2 (grading, compare) · H4 | Write the grading step and the citation check, watch a knowledge gap and a REVISE, compare with plain RAG, check B01–B15, write `RETRIEVAL.md` |
| 04 | [Tune retrieval: hybrid weighting and the re-ranker](lab-04-tune-retrieval.md) *(extension)* | Intermediate | 25 min | H3 | Score five settings, write `mrr_by_kind`, sweep one parameter at a time, price the re-ranker, record the decision |
| 05 | [Multimodal RAG: parent documents and figures](lab-05-multimodal-rag.md) *(stretch)* | Intermediate → Advanced | 30 min | T6 stretch, extended to images | Return parent sections, index figures with several vectors each, answer from images in one call and in the agent |

Estimated total: **about 1 h 50 min** for Labs 01–04, the hands-on share (about 70%) of the
module's 2.5 hours, split as the guide suggests: H1 10, H2 65, H3 25, H4 5 minutes. Lab 05 is a
30-minute stretch beyond the outline's hands-on, for self-study or fast teams. Lab 03 Part 7
(the LangGraph version) is a trainer demo.

> **If pacing slips:** the trainer runs Lab 01 Part 2's preview and Lab 03 Part 7 as demos, and
> Lab 04 becomes homework. `python run_rag_benchmark.py` runs the Q01–Q05 comparison in one command.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: "Is the payments outage related to last night's change?" - the agent searches change records, the incident runbook and service status, and explains its conclusion with sources | Lab 01 Parts 1–2 |
| H2 Lab: add the pre-built retrieval tool with source routing and a grading step; compare with plain RAG on the benchmark set | Lab 01 Parts 3–5 · Lab 02 · Lab 03 Parts 1–5 |
| H3 Extension: tune hybrid-search weighting and the re-ranker; record hit rate and MRR | Lab 04 |
| H4 Solution Build: agentic RAG with source routing; self-correction step | Lab 03 Part 6 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Module 2 labs done (or its `solutions/`) | Lab 01 Part 1 compares the files | This folder already holds the Module 2 reference package |
| Course venv with the Module 3 packages | `python labs/setup/check_env.py` | `psycopg`, `pgvector`, `google-cloud-discoveryengine` and `pillow` are new in `labs/setup/requirements.txt` |
| `.env` at the repo root, ADC or a Gemini API key | `check_env.py --ping` shows ✅ Model ping | As in Modules 1–2; see [`labs/setup/README.md`](../setup/README.md) |
| The pre-built knowledge base *(optional)* | `check_env.py` shows ✅ `KB_DSN … chunks loaded` | Trainer-provided `KB_DSN`; without it, `kb.py` uses an in-memory copy of the same chunks |
| Ranking API *(optional, Lab 04)* | `check_env.py` shows ✅ `RANKER_MODEL` | Needs the Discovery Engine API on the project; offline, Lab 04 uses a stand-in |
| No cloud access? | Setup cell prints *offline stand-in* | Every lab runs offline; Gemini output is representative in the lab guides |

---

## Lab environment

Everything runs on your VM: the notebooks, the agent package, the fixtures and the evaluation
code. Remote calls go to Gemini (the agent, the grader, image descriptions), the embedding model,
the ranking API when `RANKER_MODEL` is set, and PostgreSQL when `KB_DSN` is set.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>notebooks/*.ipynb"] -->|"%%writefile · patch_file"| POL["service_desk_agent/<br/>rag_tools.py · grading.py<br/>citations.py · figures.py"]
    NB --> EV["rag_eval.py · eval_retrieval.py<br/>run_rag_benchmark.py · run_benchmark.py"]
    EV --> APP["agent_m03.build_app()<br/>agentic_rag workflow:<br/>rag_agent → verify → deliver"]
    POL --> APP
    APP --> KB["kb.py: hybrid search<br/>RRF · filters · re-rank"]
    KB -->|"KB_DSN"| PG["PostgreSQL + pgvector<br/>kb_chunks · change_records"]
    KB -.->|"no KB_DSN"| MEM["In-memory copy<br/>data/kb_corpus.jsonl"]
    APP -->|"AGENT_MODEL"| G["Gemini · embeddings<br/>ranking API"]
    APP -.->|"offline"| OFF["Offline stand-ins"]
    EV --> OUT["outputs/*.jsonl · RETRIEVAL.md"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style POL fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style EV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style APP fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style KB fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style PG fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MEM fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OFF fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_agent/` (Module 2 files) | The memory agent, context policy, meter and toolkit, carried forward | Given (frozen) |
| `service_desk_agent/kb.py` | Schema, chunking, `embed`, `hybrid_search` (RRF), `rerank`, `parent_documents`; pgvector or in-memory | Given |
| `service_desk_agent/rag_tools.py` | `lab_now`, `search_knowledge`, `search_changes` | Given; you fix one docstring line (Lab 02) |
| `service_desk_agent/grading.py` | `grade`, `grade_and_number`, the evidence ledger | You complete the grading step (Lab 03) |
| `service_desk_agent/citations.py` | `citation_problems`, the self-check | You (Lab 03) |
| `service_desk_agent/plain_rag.py` · `agent_m03.py` | The chain baseline · `rag_agent`, `agentic_rag`, `build_app`, `app` | Given |
| `service_desk_agent/figures.py` | Multi-vector figure index, `search_figures`, `attach_figures`, `multimodal_app` | You complete `index_figures` (Lab 05) |
| `service_desk_agent/_offline.py` · `_offline_rag.py` | The offline stand-ins (lab infrastructure) | Given |
| `rag_eval.py` · `run_rag_benchmark.py` | Plain vs agentic on Q01–Q05, traces, `RETRIEVAL.md` writer | Given |
| `eval_retrieval.py` | Hit rate and MRR per setting on R01–R10 | Given |
| `harness.py` · `run_benchmark.py` · `benchmark/` | The Module 1 harness (now reads workflow output) and frozen B01–B15 | Given |
| `load_kb.py` · `rag_graph.py` · `ask_graph.py` | Load PostgreSQL · the LangGraph version (§6.3) | Given |
| `data/` · `templates/` | Corpus (18 documents), change records, R01–R10, Q01–Q05, V01–V03, figure manifest and generator · worksheets | Given |
| `solutions/` | Reference notebooks, package and a reference `RETRIEVAL.md` | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` · `GOOGLE_CLOUD_*` · `GOOGLE_GENAI_USE_*` | repo-root `.env` | As in Modules 1–2 (`GOOGLE_CLOUD_LOCATION=global`) |
| `KB_DSN` | repo-root `.env` (optional) | `kb.py`, `rag_tools.search_changes`, `load_kb.py` |
| `EMBED_MODEL` | repo-root `.env` | `kb.embed` (`gemini-embedding-001`, 768 dimensions) |
| `RANKER_MODEL` · `GRADER_MODEL` | repo-root `.env` (optional) | `kb.rerank` · `grading.grade` |
| `LAB_NOW` | repo-root `.env` | `rag_tools.lab_now`: 2026-11-28T07:40:00+00:00 |

### Everyday commands

```bash
# (terminal) - from labs/module-03, with the course venv active
python run_rag_benchmark.py                          # Q01-Q05: plain RAG vs agentic RAG; --solution for the reference
python run_benchmark.py --agent rag --compare outputs/m03_bench_m02.jsonl   # B01-B15 regression
python eval_retrieval.py                             # R01-R10: hit rate and MRR per setting
python ask_graph.py "Is payments-api healthy right now?"   # the LangGraph version
adk web --port 8000                                  # the Module 3 app: agentic RAG with the self-check
python load_kb.py                                    # (instructor) load PostgreSQL once per instance
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only (loading the shared knowledge base).

> **About the offline stand-ins.** Offline numbers are deterministic, which makes them good for
> checking your code, but they are not Gemini's behaviour. The embedding stand-in hashes words with
> a small synonym table and ignores identifiers. The re-ranker scores word coverage. The grader keeps
> an item only when it matches both the question and the search. The agent routes by fixed rules,
> and figures are "read" from a metadata tag. Re-measure on Gemini before you trust a decision.

---

## How these labs build the Solution Build

| Module | Adds to the Service Desk Agent | Reuses from Module 3 |
| ------ | ------------------------------ | -------------------- |
| 4 | The same flow as a durable LangGraph graph with interrupts | `rag_graph.py`, the evidence ledger, `citation_problems` |
| 5–6 | Change records and diagnostics behind MCP servers | `search_changes`, `run_diagnostic` and their docstrings |
| 8 | A Knowledge specialist that owns the retrieval tools | `kb.py`, `grade_and_number` |
| 10 | The golden dataset | R01–R10 and Q01–Q05 next to B01–B15 and C01–C07 |
| 11 | Poisoned documents in the knowledge base | The grader and the self-check |
| 12 | Cost per answer | `ContextMeter` rows plus `grading.grader_calls` |

### Results record

Fill this in at the end of Lab 04 (your `RETRIEVAL.md` has the same numbers).

| Measure | Offline reference | Yours |
| ------- | ----------------- | ----- |
| Q01–Q05 plain RAG / agentic RAG | 1/5 / 5/5 | |
| Model calls for Q01–Q05 (agentic, grader included) | 16 | |
| B01–B15 on the Solution Build | 15/15, no regressions | |
| Hit@5 / MRR@5, hybrid 1:1 | 0.90 / 0.73 | |
| Hit@5 / MRR@5, chosen setting | 1.00 / 0.86 | |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `AssertionError: Lab 02 Part 3: the docstring does not tell the model to leave service empty yet` | Lab 02 TODO not done | Set `NEW_DOC` with the words *leave it empty*, rerun the patch cell |
| `AssertionError: grading should be {'kept': n, 'dropped': n}` | Lab 03 Part 1 TODO not done | Complete `grade_and_number` and rerun the `%%writefile` cell |
| `ProgrammingError: vector type not found in the database` | `register_vector_async` before `CREATE EXTENSION` | Run `python load_kb.py`, which creates the schema first |
| `RuntimeError: The knowledge base at KB_DSN was embedded with …` | Loaded with one embedding model, queried with another | Rerun `load_kb.py` with the current `EMBED_MODEL`, or match `EMBED_MODEL` |
| `docker: … port is already allocated` | A local PostgreSQL already uses 5432 | Map another host port (`-p 127.0.0.1:55432:5432`) and use it in `KB_DSN` |
| `search_changes` returns `since and until must be ISO 8601 UTC times` | The model passed "last night" | Check the clock line `Current time (UTC): …` reached the instruction (`set_clock`) |
| `PermissionDenied` from the ranking API | Discovery Engine API not enabled | Ask the trainer, or leave `RANKER_MODEL` empty |
| `RuntimeError: The figure index is empty` | Lab 05 Part 3 not run | Complete `index_figures`, then run `figures.build_index()` |

---

## Cleaning up after the module

- **Keep** `service_desk_agent/` and `RETRIEVAL.md`: they are the committed Solution Build. Module 4
  starts from them (or from `solutions/`).
- **Keep** `outputs/m03_*.jsonl` locally for Modules 10 and 12; they are git-ignored, as are the
  generated figures in `data/figures/`.
- **Delete** `service_desk_agent/.adk/` if you used `adk web`, and your own pgvector container:
  `docker rm -f opskb`. The trainer keeps the shared knowledge base for Module 4.
