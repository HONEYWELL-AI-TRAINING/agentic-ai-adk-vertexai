# Context budget worksheet: Service Desk Agent

Fill this in during Lab 01 Part 5 (arm A column) and Lab 02 Part 4 (arm C column), from
`measure.print_breakdown(...)`. The budget column is the design target from guide §4.1.
Tokens are estimates at about four characters per token.

**Model:** ______________ · **Date:** ______________ · **Run on:** Gemini / offline stand-in

## Where the tokens go in one request

| Component | Budget (guide §4.1) | Arm A (naive), tokens | Arm C (engineered), tokens | Technique | Enforced by |
| --------- | ------------------- | --------------------- | -------------------------- | --------- | ----------- |
| System instruction (static rules) | ~300 | | | — (cacheable) | Code review |
| Tool declarations | ~1,000 | | | Select | Toolset size |
| Running summary | ≤ 400 | | | Compress | Summary prompt ("at most 250 words") |
| Conversation (raw events) | ≤ 6,000 | | | Compress | `event_retention_size` |
| Tool calls and results | ≤ 1,500 each | | | Select, compress | `search_runbook`, `trim_tool_output` |
| Memory preload | ≤ 300 | | | Select | Retrieval `top_k` |
| Templated instruction (caller, notes) | ≤ 400 | | | Write | `MAX_NOTES = 12` |
| Latest message | — | | | — | — |
| **Whole request** | 12,000 (soft) | | | Compress | `enforce_budget` |

## Probes and cost per arm

| Arm | Change | Probes correct | Prompt tokens (T01 + C01–C05) | Largest request | Cost | Latency |
| --- | ------ | -------------- | ----------------------------- | --------------- | ---- | ------- |
| A | None: Module 1 v1 plus raw tools | /5 | | | | |
| B | `search_runbook`, `trim_tool_output`, `enforce_budget` | /5 | | | | |
| C | B plus compaction and incident notes | /5 | | | | |
| D | C plus user and team memory, new session | /2 | | | | |

## Ablations (optional)

Remove one component, rerun the probes and the benchmark, and record what changed (guide §4.1).

| Ablation | Tokens saved per call | Probe change | Benchmark change | Decision |
| -------- | --------------------- | ------------ | ---------------- | -------- |
| | | | | |
| | | | | |

## Three observations

1. The component that costs the most tokens is ______________, and it contributes ______________.
2. The change that moved the middle probes (C03, C04) was ______________, because ______________.
3. One component I would cut further, and the probe I would watch when I do: ______________.
