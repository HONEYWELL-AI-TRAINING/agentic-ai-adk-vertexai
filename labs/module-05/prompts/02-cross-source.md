# 02 · CI plus Module 3 sources

The Module 5 use case: for a failing deployment, combine **CI** (GitHub MCP) with **changes, tickets, KB and diagnostics** (native tools).

| # | Prompt | Expected tools | The answer should mention |
|---|---|---|---|
| 1 | `The payments release is stuck. Is it a CI problem or a runtime problem?` | `actions_list`, `list_workflow_jobs`, `get_job_logs`, `run_diagnostic`, `search_knowledge` | CI **build and contract tests passed**; the failure is at **rollout**, so it is a runtime readiness problem. Cites DEP-8812, KB-0207. |
| 2 | `Why is DEP-8812 stalled, and what does CI say about it?` | `search_changes`, `run_diagnostic`, CI tools, `search_tickets` | Stalled at 0/3 ready (live). CI run 88120412 rollout job failed. INC-2041. Readiness probe 30 s versus 41 s start-up. |
| 3 | `Is the payments outage related to last night's change?` | `search_changes`, `run_diagnostic`, `search_knowledge`, optionally CI | DEP-8812 is live before the outage, CR-3309 earlier but dependencies healthy, CR-3318 pending. The CI deploy run is supporting evidence. |
| 4 | `What did the pipeline log say about the probe configuration for DEP-8812, and what does the KB recommend?` | `get_job_logs`, `search_knowledge` | `readinessProbe timeoutSeconds=30 initialDelaySeconds=0 startupProbe: none`; KB-0207: add a `startupProbe` or raise timeouts. |
| 5 | `Who made the change that broke payments, and was CI green before it?` | CI run list, `search_changes` | Deploy run was triggered by `release-bot`. The CI run (PAY-388 "Warm the routing cache…") by `eng-077` passed. Integration tests ran with `CACHE_WARMUP=off`, so they never saw the 41 s start-up. |
| 6 | `Why did CI pass but production fail?` | CI logs, `run_diagnostic`, `search_knowledge` | The test profile ran with `CACHE_WARMUP=off` and was ready in 6.1 s. Production has the warm-up (35 s) against a 30 s probe. Strong test of reasoning over two sources. |
| 7 | `Has a payments deploy failed in CI before?` | CI runs, `search_tickets` | Only the latest deploy failed in the synthetic CI data; earlier release 2026.11.20 (CR-3301) succeeded. Related tickets INC-2017 / INC-1964 are different causes. |
| 8 | `Is orders-api affected by the payments problem?` | `run_diagnostic`, `search_changes` (empty service), CI | orders-api's own deploy DEP-8807 passed CI and is healthy; payments-api is degraded as a dependency. |
| 9 | `Summarise the DEP-8812 incident for a handover.` | Whatever is needed | Cause, evidence from CI and diagnostics, KB-0207 fix, CR-3318 waiting for CAB approval. At most six sentences. |
| 10 | `Who approved the fix for INC-2041?` | `search_changes` | CR-3318 is waiting for CAB approval: nobody yet. The CI tools are not needed. |

## Check

- Rows 1, 2, 5, 6 should use **both** kinds of tools. If the agent answers from KB alone and never calls a CI tool, the MCP wiring is not working (see `03-mcp-errors-and-limits.md`, row 1).
- Row 6 is the best end-to-end test. A good answer connects `CACHE_WARMUP=off` in the CI logs to the 35 s warm-up in production.
- A change only counts as a cause if it was live before the problem started (rule 6 in the agent's instructions).
