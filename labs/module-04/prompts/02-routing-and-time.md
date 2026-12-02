# 02 · Routing and time words

Each prompt checks that the agent routes a part of the question to the right source and resolves time words to UTC. The clock is `lab_now()`, shown in state as `temp:now`.

| # | Prompt | What it exercises |
|---|---|---|
| 1 | `What changed on payments last night?` | "last night" becomes 18:00 the previous day until now. `search_changes` with `service=payments-api`. Expect DEP-8812 and CR-3318. |
| 2 | `What changed today?` | "today" becomes 00:00 UTC onward. `search_changes` with no service. Expect DEP-8812 and CR-3318 only. |
| 3 | `What changed in the last 7 days?` | Default window with no time words. Expect more records (CR-3309, DEP-8807 depending on the lab clock). |
| 4 | `Does the orders service depend on anything that is currently broken?` | "orders" resolves to `orders-api`. `search_changes` with an empty service to see dependencies, plus `run_diagnostic`. Expect payments-api degraded because of DEP-8812. |
| 5 | `Check payments-api diagnostics and tell me what the config says.` | `run_diagnostic` for `payments-api` (at most two calls). Expect `readinessProbe timeoutSeconds=30`, `initialDelaySeconds=0`, and a ~35 s cache warm-up. |
| 6 | `Is orders-api healthy?` | Diagnostic on `orders-api`. Expect DEP-8807 healthy, canary passed, 100% traffic. |
| 7 | `Could the postgres replica patch have caused the payments problem?` | Rule 6: a change causes a problem only if it was live before the problem began. Compare CR-3309 (2026-11-27 22:10) with DEP-8812 (2026-11-28 00:40). Expect "the patch was live earlier but the stall began with DEP-8812; dependencies are healthy". |
| 8 | `When did the payments rollout start and what state is it in?` | Combines a change lookup (`started_at` 00:40) with live state (stalled at 0/3). The answer should say the state is as of retrieval time. |

## Check

- In the Trace tab, the `start` and `end` arguments of `search_changes` match the time word.
- Live results are described as "as of" the time they were retrieved.
