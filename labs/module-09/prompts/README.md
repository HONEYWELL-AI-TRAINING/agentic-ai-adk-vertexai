# Module 9 test prompts for `adk web`

Prompts for the two Module 9 apps served by `adk web`. All answers come from the synthetic data in `labs/module-09/data/`.

## Run it

```bash
cd labs/module-09
adk web adk_apps      # then pick an app in the UI
```

Run from `labs/module-09` (the folder that *contains* the agent folders). Set `AGENT_MODEL` and a Gemini key or ADC in `labs/.env`; to run offline use `AGENT_MODEL=offline-stand-in adk web adk_apps`. Reset state with `rm -rf outputs`.

## Files

| File | App | What it tests |
|---|---|---|
| [`01-incident-response-happy-path.md`](01-incident-response-happy-path.md) | `incident_response` | Supervisor delegation to Diagnostics and Change-Risk, evidence IDs |
| [`02-incident-response-approval-gate.md`](02-incident-response-approval-gate.md) | `incident_response` | The stakeholder-update pause, approve / edit / reject, identity checks |
| [`03-incident-response-guardrails.md`](03-incident-response-guardrails.md) | `incident_response` | POL-004 refusals, clarifying questions, unknown services, injection |
| [`04-change-review.md`](04-change-review.md) | `change_review` | The dynamic CAB workflow: plan, fan-out, critic loop, pause, decision |

## Data cheat sheet

- **Services:** `payments-api`, `orders-api`, `identity-svc`, `checkout-web`, `postgres-payments`, `ledger-api`, `inventory-api`, `signing-key-svc`
- **Open tickets:** INC-2041 (payments-api, DEP-8812 stuck at 0/3), INC-2038 (identity-svc, health checks after deploy)
- **Resolved:** INC-2017, INC-1964, INC-2033, INC-1990
- **Changes:** DEP-8812 (open, stalled), CR-3318 (startupProbe fix, waiting for CAB), CR-3309, CR-3301, DEP-8807, DEP-8815
- **Drafts for the change review:** CR-3322 (postgres upgrade, high risk), CR-3325 (signing-key rotation), CR-3327 (inventory timeout, low risk), CR-3330 (orders hedging, has an injected note)
- **Policies:** POL-004 (read-only automation), POL-007 (two approvers for customers), POL-009 (freeze and CAB), POL-011 (synthetic data)
- **Approvers:** `eng-104` on-call (responders only), `eng-221` incident commander (up to stakeholders), `comms-07` and `dir-001` (up to customers), `cab-310` CAB member, `cab-311` CAB chair
- **Approval rules:** responders 0 approvals; stakeholders 1 (not the requester); customers 2 distinct, one must be `dir-001`

## Notes

- On Gemini the specialist order and wording vary; check the *set* of tools and IDs, not the exact text. Offline it is identical every run.
- Start a **new session** for each prompt unless noted.
- In the Trace tab, each specialist should be called at most once and Communications only after the findings exist.
