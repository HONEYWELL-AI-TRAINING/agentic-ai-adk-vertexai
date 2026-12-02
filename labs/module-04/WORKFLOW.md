# WORKFLOW.md: the durable incident investigation

> Module 4 Solution Build, written by Lab 02 Part 5 (gemini, `gemini-3.5-flash-lite`, 2026-12-02).
> Offline runs prove the control flow, persistence and recovery, not answer quality.

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Graph | intake → five-way `Send` gather → `explain` subgraph (Module 3's grade, generate, verify) → propose → approve → escalate → report | Lab 01 Parts 2 and 4 |
| Checkpointer | SQLite (outputs/checkpoints.sqlite), `durability="sync"` | Lab 01 Part 3: 22 checkpoints, 59 writes for one approved, replayed and rejected thread |
| Thread IDs | `<participant>:<incident>`, e.g. `eng-104:INC-2041`; `start` refuses an existing thread | Lab 01 Part 3 |
| Interrupt | Before escalation; payload = the proposal; `response_schema` = `Decision` (action, by, edits, reason) | Lab 02 Part 1: a reply with action 'maybe' was rejected and the thread stayed paused |
| Human decisions | approve, edit (`--set key=value`), reject (`--reason`); edits to a paused proposal go through `edit_proposal` | Lab 02 Part 2 |
| Side effects | One write, `escalate_incident`, keyed by thread and priority | Lab 02 Part 3 and Part 5: running escalate again, and replaying it, returned 'exists'; one record per thread |
| Failure handling | `RetryPolicy(max_attempts=3)`, 60 s timeout, `source_unavailable` records a gap | Lab 01 Part 5: a logs backend that kept failing became a stated gap after three attempts |
| Proof of durability | `kill -9` during `gather`, then `resume` | Lab 02 Part 4: after kill -9, status showed next=('gather',) with 13 evidence items; resume re-ran only logs |
| Durability mode | `sync`; `exit` could not resume after the kill | Lab 02 Part 4: status showed no checkpoint and resume raised EmptyInputError |
| Time travel | Replay from before `approve` asks again; replay from before `escalate` returns `exists` | Lab 02 Part 5 |

## Decisions and open questions

- Keep the kill-and-resume test: Module 10 runs it as a regression test (evidence count, interrupt payload,
  escalation records unchanged).
- Before production: a pooled checkpointer, strict deserialisation, encryption and retention (guide §7.1);
  `by` from an authenticated identity (Module 11).
