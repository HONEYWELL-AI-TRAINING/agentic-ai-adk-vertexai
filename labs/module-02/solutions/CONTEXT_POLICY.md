# Context policy: Service Desk Agent (Module 2 Solution Build)

**Model:** offline-stand-in · **Measured on:** 2026-11-30 · **Mode:** offline stand-in (scripted; re-measure on Gemini)

The policy is code: `service_desk_agent/context_policy.py`, `summary_prompt.py`,
`memory_policy.py`, `team_memory.py` and `agent_m02.py`. This file records the decisions and
the numbers that justify them (guide §9.4). Re-run `python run_experiment.py` and
`python run_benchmark.py --agent memory --compare outputs/m02_bench_v1.jsonl` after any change.

## Decisions

| Policy item | Value | Evidence |
| ----------- | ----- | -------- |
| Request budget | 12,000 tokens (soft), masking all but the newest 3 tool results | Lab 02 Part 3; largest arm C request 4,897 tokens |
| Compaction | Token threshold 20,000; keep 10 events; incident summary prompt | Arm C probes 5/5; with ADK's default prompt 2/5 |
| Tool output | Logs trimmed to WARN/ERROR/start-up lines (at most 30); runbooks by section | Arm B vs arm A: T01 tokens 150,086 vs 166,429 |
| Durable facts | `incident_notes` in session state, at most 12 | Lab 02 Part 4 notes demo |
| User memory | In-memory fallback (Memory Bank in production), scope `{app_name, user_id}`, user turns only, preloaded every turn | Probe C06 ✅; without preload ❌ |
| Team memory | In-memory fallback (Memory Bank in production), scope `{team}`, admin writes only, read by `recall_team_conventions` | Probe C07 ✅ |
| Caching | On (min_tokens 4,096, TTL 900 s): the engineered agent's prefix is just above the minimum and is reused between compactions; each compaction forces a new cache, so re-measure after policy changes | Lab 04: arm A cost 35% with caching, same probes (2/5); arm C cost 74% with caching, cached share 30% |

## Before and after

| Arm | Probes correct | Prompt tokens | Cost | Latency |
| --- | -------------- | ------------- | ---- | ------- |
| A_naive | 2/5 | 474,309 | $0.4755 | 2.4 s |
| B_budgeted | 3/5 | 403,539 | $0.4047 | 2.1 s |
| C_compacted | 5/5 | 83,551 | $0.0857 | 0.7 s |
| D_memory | 2/2 | 4,447 | $0.0049 | 0.1 s |

Compaction cut prompt tokens by 82% against arm A. Costs use placeholder prices (1 and 4 USD per 1M tokens).

## Benchmark gate

B01–B15 on the memory agent: 15/15, regressions: none against the v1 baseline (`outputs/m02_bench_v1.jsonl`).

## Open questions for later modules

- `search_runbook` is keyword matching: Module 3 replaces it with agentic retrieval.
- Incident notes live in one session: Module 5 makes the investigation durable.
- Team memory can be poisoned: Module 11 red-teams the admin path.
- The meter counts tokens: Module 12 turns these rows into cost per answer.
