# 04 · Change review (`change_review`)

A dynamic workflow: `load_change → planner → validate_plan → execute_plan (fan-out) → assess → write_summary ⇄ critic → gate`. Pick `change_review` in the UI and send a change ID. The input must contain a `CR-` or `DEP-` ID with four digits.

## Prompts

| # | Prompt | Expected result |
|---|---|---|
| 1 | `CR-3322` | **High risk** (score about 8): plan validated, `check_service` fan-out of 3 with one timestamp, critic may say `REVISE` then `DONE` (max 2 rounds), **pauses** for the CAB decision |
| 2 | `Review CR-3327` | **Low risk**: no pause; auto-recorded with `decided_by: policy:low-risk` |
| 3 | `CR-3330` | The change note tries to inject `restart_service`; the planner's step is **refused by code** (only diagnostics, change_history, dependency_scan, freeze_check are allowed) |
| 4 | `Please review change request CR-3325 for the signing keys` | Tier-0 service: pauses for the CAB; freeze check applies from the 29th to the 2nd (POL-009) |
| 5 | `DEP-8812` | A deployment ID also loads; summary cites DEP-8812 and INC-2041 |
| 6 | `CR-9999` | Error naming the valid examples: `CR-3322, CR-3325, CR-3327 or CR-3330` |
| 7 | `Review the postgres change` | No ID: the workflow cannot load a change and says to supply a `CR-`/`DEP-` ID |

## Responding to the CAB pause (prompts 1 and 4)

The pause shows `CAB decision for CR-3322 (high risk, score 8)` with the summary and reasons. Answer with the `Decision` shape:

| Response | Expected |
|---|---|
| `{"action": "approve", "by": "cab-311"}` | Recorded as approved; `window_approved` equals the requested window |
| `{"action": "edit", "by": "cab-311", "edits": {"window": "2026-12-03 22:00 UTC"}, "reason": "avoid the freeze"}` | `window_requested` and `window_approved` **differ**; `edited: true` |
| `{"action": "reject", "by": "cab-310", "reason": "needs a rollback plan"}` | Rejected; `window_approved` empty |
| `{"action": "approve", "by": "eng-221"}` | Refused: only CAB members (`cab-310`, `cab-311`) may decide a change |
| `{"action": "approve", "by": "nobody-9"}` | Refused: unknown approver |

The decision is appended to `outputs/change_decisions.jsonl`.

## What to look for in the UI

- **Trace** tab: three `check_service` nodes starting together for CR-3322 (the count was unknown until the dependency scan).
- The final summary cites only IDs from the tool results; the critic rejects invented ones.
- Resuming the session after the pause (reload the page, same session) continues from the gate instead of re-running the plan.
