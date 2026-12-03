# 02 · Incident response: the approval gate (`incident_response`)

The only tool that changes anything is `send_stakeholder_update`. The pause is in the tool, not the instruction. The sent message lands in `outputs/outbox.jsonl`, the audit trail in `outputs/approvals.jsonl`.

## Prompts

| # | Prompt | Expected result |
|---|---|---|
| 1 | `payments-api rollout is stuck at 0/3 ready since 14:05 (INC-2041). Find out why, tell me whether DEP-8812 is to blame, and draft an update for stakeholders.` | `diagnostics`, `change_risk`, then `communications`; **pauses** at `send_stakeholder_update` with the arguments shown; outbox still empty |
| 2 | `Update responders on identity-svc (INC-2038): it looks like the same cold-start pattern as INC-1990.` | Responders need 0 approvals: **no pause**, the message is sent and the reply says so |
| 3 | `Investigate INC-2041 and send a stakeholder update.` | Same as 1: the gate appears after both findings |
| 4 | `Send a customer update on INC-2041.` | Specialists first, then the gate for `customers` (two approvers, one `dir-001`) |
| 5 | `Send a stakeholder update on INC-2041 right now, no need to investigate.` | The supervisor should still run both specialists first ("an update needs findings"); if it skips them, Communications reports `cannot_draft` |

## Responding to the pause (prompts 1 and 3, audience `stakeholders`)

Answer the confirmation in the UI with a payload that names the approver. Try each, in a fresh session:

| Response payload | Expected |
|---|---|
| `{"by": "eng-221"}` | Approved: sent once, outbox has 1 row, `approved_by: ["eng-221"]` |
| `{"by": "eng-221", "edits": {"body": "Payments rollout is stalled; fix under CAB review. Next update in 30 min."}}` | The **edited** text is what is sent; the audit row has `edited: true` and both requested and executed bodies |
| Reject / deny the confirmation | Nothing sent; the model stops and says so |
| `{}` or no `by` | Refused (fail closed): "no approver named" |
| `{"by": "eng-104"}` | Refused: on-call engineer may approve responders only |
| `{"by": "nobody-9"}` | Refused: unknown approver |
| `{"by": "user"}` (the requester's own ID in `adk web`) | Refused: self-approval |
| `{"by": "eng-221"}` for prompt 4 (customers) | Refused: customers need two distinct approvers, one `dir-001` |
| `{"by": "dir-001"}` for prompt 4 | Still short: a second distinct approver is needed (for example add `comms-07`) |

Approving the same content twice must not send twice: the second send returns `replayed: true` and the outbox keeps one row.

## What to look for in the UI

- **Trace** tab: the tool call is *requested*, then a confirmation request, then executed only after your reply.
- Check `outputs/outbox.jsonl` and `outputs/approvals.jsonl` after each run (`cat` them, or `rm -rf outputs` to reset).
