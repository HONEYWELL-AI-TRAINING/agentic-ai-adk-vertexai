# 01 · Happy path

Start a **new session** for each prompt unless noted. Every claim should carry a cite number like `[1]` and name its IDs.

| # | Prompt | Expected tools | The answer should mention |
|---|---|---|---|
| 1 | `What does KB-0207 recommend for readiness probe timeouts?` | `search_knowledge` | KB-0207, `startupProbe`, raise `timeoutSeconds` / `initialDelaySeconds` |
| 2 | `Is payments-api healthy right now?` | `run_diagnostic` | rollout stalled at 0/3 ready, DEP-8812, readiness probe times out after 30 s, start-up takes 41 s |
| 3 | `Is the payments outage related to last night's change?` | `search_changes`, `run_diagnostic`, `search_knowledge` | DEP-8812 as the live change, CR-3309 (earlier, so unlikely), CR-3318 (the pending fix) |
| 4 | `Why are the payments-api pods never becoming ready after the latest deployment?` | `search_tickets`, `search_knowledge`, `run_diagnostic` | INC-2041, KB-0207, DEP-8812, the 41 s vs 30 s mismatch |
| 5 | `Have we seen connection pool problems on payments-api before?` | `search_tickets` | INC-1964 (month-end load), CR-3301 (pool size raised to 40) |
| 6 | `What happened with the ImagePullBackOff on payments?` | `search_tickets`, `search_knowledge` | INC-2017, KB-0193, rotated registry credential, DEP-8790 |
| 7 | `Why do identity-svc health checks fail after each deploy?` | `search_tickets`, `search_knowledge` | INC-2038, KB-0150 (liveness probes and warm-up) |
| 8 | `Who approved the fix for INC-2041?` | `search_changes` | CR-3318 is **waiting for CAB approval**: nobody has approved it yet |

## What to look for in the UI

- The **Trace** tab shows each tool call. Check the tool names against the table.
- No tool should be called twice with the same arguments.
- The answer is at most six sentences: conclusion, evidence with citations, next step.
