# RETRIEVAL.md: agentic RAG for the Service Desk Agent

> Module 3 Solution Build. Written by Lab 03 Part 6 and completed by Lab 04 Part 5
> (offline, `offline-stand-in`, 2026-12-01). Offline numbers check the code, not retrieval quality:
> re-measure on Gemini before you rely on a decision.

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Knowledge base | In-memory copy of the pgvector schema (KB_DSN not set) | Lab 01 Part 3: 18 documents, 42 chunks |
| Embeddings | `offline-hash-embed`, 768 dimensions, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` | Module 3 guide §3.1 |
| Fusion | RRF, k = 60, vector 1.0 : keyword 1.0, 20 candidates per half | Lab 04: hit@5 1.00, MRR@5 0.86 on R01-R10 |
| Re-ranker | `offline-ranker` on the top 20 | Lab 04 Part 4: MRR@5 0.73 -> 0.86 |
| Routing | `search_changes` (UTC window, service left empty), `run_diagnostic`, `search_tickets`, `search_knowledge` (keywords) | Lab 02: Q01 names DEP-8812 and rules out CR-3309 once search_changes's docstring says to leave service empty |
| Grading | One batched call per search, fail open, at most 2 re-queries | Lab 03 Part 2: a knowledge gap stops after 3 searches with an honest answer |
| Self-check | Citation check, at most 1 revision, sources footer | Lab 03 Part 4: an invented KB-0999 triggers one REVISE and is dropped from the final answer |
| Plain RAG comparison | Q01–Q05: plain RAG 1/5 in 5 model calls; agentic RAG 5/5 in 16 (grader calls included) | Lab 03 Part 5 |
| Regression | B01–B15: 15/15 success, no regressions against the Module 2 agent | Lab 03 Part 5 |

## Retrieval quality on R01–R10 (k = 5)

| Setting | hit@5 | MRR@5 |
| ------- | ----- | ----- |
| vector only | 0.80 | 0.70 |
| keyword only | 1.00 | 0.72 |
| hybrid 1:1 | 0.90 | 0.73 |
| hybrid 1:0.5 | 0.80 | 0.68 |
| hybrid 1:1 + rerank | 1.00 | 0.86 |
| **chosen** | **1.00** | **0.86** |

## Decision

Hybrid 1:1 beats either half on hit rate, and re-ranking the top 20 lifts MRR@5 the most of any single change, for one ranking call per search. Weight changes moved MRR by less than the noise on ten queries, so the weights stay at 1:1.

## Open questions

- Re-run Q01–Q05, R01–R10 and B01–B15 on Gemini and the trainer's pgvector instance before shipping.
- Module 10 turns R01–R10 and Q01–Q05 into regression tests next to B01–B15 and C01–C07.
