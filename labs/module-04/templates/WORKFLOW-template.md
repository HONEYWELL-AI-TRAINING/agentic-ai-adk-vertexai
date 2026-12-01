# WORKFLOW.md: the durable incident investigation

> Module 4 Solution Build, written by Lab 02 Part 5 ({{mode}}, `{{model}}`, {{date}}).
> Offline runs prove the control flow, persistence and recovery, not answer quality.

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Graph | intake → five-way `Send` gather → `explain` subgraph (Module 3's grade, generate, verify) → propose → approve → escalate → report | Lab 01 Parts 2 and 4 |
| Checkpointer | {{backend}}, `durability="sync"` | Lab 01 Part 3: {{rows}} |
| Thread IDs | `<participant>:<incident>`, e.g. `{{thread}}`; `start` refuses an existing thread | Lab 01 Part 3 |
| Interrupt | Before escalation; payload = the proposal; `response_schema` = `Decision` ({{schema}}) | Lab 02 Part 1: {{validation}} |
| Human decisions | approve, edit (`--set key=value`), reject (`--reason`); edits to a paused proposal go through `edit_proposal` | Lab 02 Part 2 |
| Side effects | One write, `escalate_incident`, keyed by thread and priority | Lab 02 Part 3 and Part 5: {{idempotency}} |
| Failure handling | `RetryPolicy(max_attempts=3)`, 60 s timeout, `source_unavailable` records a gap | Lab 01 Part 5: {{gap}} |
| Proof of durability | `kill -9` during `gather`, then `resume` | Lab 02 Part 4: {{proof}} |
| Durability mode | `sync`; `exit` could not resume after the kill | Lab 02 Part 4: {{exit}} |
| Time travel | Replay from before `approve` asks again; replay from before `escalate` returns `exists` | Lab 02 Part 5 |

## Decisions and open questions

- Keep the kill-and-resume test: Module 10 runs it as a regression test (evidence count, interrupt payload,
  escalation records unchanged).
- Before production: a pooled checkpointer, strict deserialisation, encryption and retention (guide §7.1);
  `by` from an authenticated identity (Module 11).
