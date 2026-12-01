# RETRIEVAL.md: agentic RAG for the Service Desk Agent

> Module 3 Solution Build. Written by Lab 03 Part 6 and completed by Lab 04 Part 5
> ({{mode}}, `{{model}}`, {{date}}). Offline numbers check the code, not retrieval quality:
> re-measure on Gemini before you rely on a decision.

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Knowledge base | {{kb}} | Lab 01 Part 3: {{docs}} documents, {{chunks}} chunks |
| Embeddings | `{{embed}}`, 768 dimensions, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` | Module 3 guide §3.1 |
| Fusion | RRF, k = {{rrf_k}}, vector {{w_vec}} : keyword {{w_kw}}, {{candidates}} candidates per half | {{fusion_evidence}} |
| Re-ranker | {{reranker}} | {{rerank_evidence}} |
| Routing | `search_changes` (UTC window, service left empty), `run_diagnostic`, `search_tickets`, `search_knowledge` (keywords) | Lab 02: {{routing_evidence}} |
| Grading | One batched call per search, fail open, at most {{max_requeries}} re-queries | Lab 03 Part 2: {{grading_evidence}} |
| Self-check | Citation check, at most {{max_revisions}} revision, sources footer | Lab 03 Part 4: {{revise_evidence}} |
| Plain RAG comparison | Q01–Q05: plain RAG {{plain_correct}}/5 in {{plain_calls}} model calls; agentic RAG {{agentic_correct}}/5 in {{agentic_calls}} (grader calls included) | Lab 03 Part 5 |
| Regression | B01–B15: {{bench}} | Lab 03 Part 5 |

## Retrieval quality on R01–R10 (k = 5)

{{retrieval_table}}

## Decision

{{decision}}

## Open questions

- Re-run Q01–Q05, R01–R10 and B01–B15 on Gemini and the trainer's pgvector instance before shipping.
- Module 10 turns R01–R10 and Q01–Q05 into regression tests next to B01–B15 and C01–C07.
