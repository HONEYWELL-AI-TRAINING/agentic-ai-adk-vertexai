# Retrieval tuning worksheet (Lab 04)

Change **one thing at a time** and record hit rate@5 and MRR@5 on R01–R10. Ten queries
are enough to see that hybrid beats either half, and far too few to separate 1:0.5 from
1:0.7: treat differences under about 0.05 as ties, or hold some queries back.

Back end: ☐ in-memory  ☐ PostgreSQL + pgvector (KB_DSN) · Embeddings: ________ · Re-ranker: ________

| # | w_vec | w_kw | candidates | rrf_k | rerank_top | hit@5 | MRR@5 | Misses | ms per search |
| - | ----- | ---- | ---------- | ----- | ---------- | ----- | ----- | ------ | ------------- |
| 1 | 1.0 | 0.0 | 20 | 60 | 0 | | | | |
| 2 | 0.0 | 1.0 | 20 | 60 | 0 | | | | |
| 3 | 1.0 | 1.0 | 20 | 60 | 0 | | | | |
| 4 | | | | | | | | | |
| 5 | | | | | | | | | |
| 6 | 1.0 | 1.0 | 20 | 60 | 20 | | | | |

MRR@5 by query kind (from `mrr_by_kind`):

| Setting | paraphrase | identifier | procedure | error code |
| ------- | ---------- | ---------- | --------- | ---------- |
| vector only | | | | |
| keyword only | | | | |
| hybrid 1:1 | | | | |

Decision (setting, the numbers that justify it, and what it costs per search):

> 
