# Context policy: Service Desk Agent (Module 2 Solution Build)

**Model:** {{model}} · **Measured on:** {{date}} · **Mode:** {{mode}}

The policy is code: `service_desk_agent/context_policy.py`, `summary_prompt.py`,
`memory_policy.py`, `team_memory.py` and `agent_m02.py`. This file records the decisions and
the numbers that justify them (guide §9.4). Re-run `python run_experiment.py` and
`python run_benchmark.py --agent memory --compare outputs/m02_bench_v1.jsonl` after any change.

## Decisions

| Policy item | Value | Evidence |
| ----------- | ----- | -------- |
| Request budget | {{budget}} tokens (soft), masking all but the newest {{keep_recent}} tool results | Lab 02 Part 3; largest arm C request {{c_largest}} tokens |
| Compaction | Token threshold {{threshold}}; keep {{retention}} events; incident summary prompt | Arm C probes {{c_correct}}; with ADK's default prompt {{c0_correct}} |
| Tool output | Logs trimmed to WARN/ERROR/start-up lines (at most {{log_lines}}); runbooks by section | Arm B vs arm A: T01 tokens {{b_t01}} vs {{a_t01}} |
| Durable facts | `incident_notes` in session state, at most {{max_notes}} | Lab 02 Part 4 notes demo |
| User memory | {{memory_backend}}, scope `{app_name, user_id}`, user turns only, preloaded every turn | Probe C06 {{c06}}; without preload {{c06_ablation}} |
| Team memory | {{memory_backend}}, scope `{team}`, admin writes only, read by `recall_team_conventions` | Probe C07 {{c07}} |
| Caching | {{caching_decision}} | {{caching_evidence}} |

## Before and after

| Arm | Probes correct | Prompt tokens | Cost | Latency |
| --- | -------------- | ------------- | ---- | ------- |
{{arm_rows}}

Compaction cut prompt tokens by {{reduction}} against arm A. {{price_note}}

## Benchmark gate

B01–B15 on the memory agent: {{bench}} against the v1 baseline (`outputs/m02_bench_v1.jsonl`).

## Open questions for later modules

- `search_runbook` is keyword matching: Module 3 replaces it with agentic retrieval.
- Incident notes live in one session: Module 5 makes the investigation durable.
- Team memory can be poisoned: Module 11 red-teams the admin path.
- The meter counts tokens: Module 12 turns these rows into cost per answer.
