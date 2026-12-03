# 01 · Incident response: happy path (`incident_response`)

Investigation only: no update is requested, so nothing pauses and the outbox stays empty. Cites should name IDs; the reply is at most five sentences.

| # | Prompt | Expected delegations | The answer should mention |
|---|---|---|---|
| 1 | `Is orders-api healthy right now?` | `diagnostics` | healthy, DEP-8807 (completed, closed window) |
| 2 | `What changes touched payments-api in the last week?` | `change_risk` | DEP-8812, CR-3301, CR-3318 |
| 3 | `Why do identity-svc pods restart after every deploy? Check INC-2038.` | `diagnostics`, `change_risk` | INC-2038, KB-0150 (liveness probes and warm-up), DEP-8815 |
| 4 | `Is CR-3318 safe to approve?` | `diagnostics`, `change_risk` | CR-3318 pending CAB, INC-2041 still open, DEP-8812 |
| 5 | `payments-api rollout is stuck at 0/3 ready (INC-2041). Find out why and tell me whether DEP-8812 is to blame.` | `diagnostics`, `change_risk` | DEP-8812 "very likely" (in flight and ticket open), KB-0207, readiness probe 30 s vs start-up 41 s |
| 6 | `Have we seen connection pool problems on payments-api before?` | `change_risk` (and maybe `diagnostics`) | INC-1964, CR-3301 |
| 7 | `What happened with the ImagePullBackOff on payments-api?` | `change_risk`, `diagnostics` | INC-2017, KB-0193, DEP-8790 |

## What to look for in the UI

- **Trace** tab: `triage` hands off to `diagnostics` and `change_risk`, each at most once; `communications` is **not** called.
- **State** tab: `diagnostics_finding` and `change_finding` appear (one writer per key). Prompt 1 sets only the first.
- No ID in the answer that is not in a tool result.
