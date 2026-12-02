# 05 · `investigate.py` CLI flow

Commands for the LangGraph workflow (`intake → gather ×5 → explain → propose → approve → escalate → report`). Run everything from `labs/module-04` with the course venv active.

The fixed question is *"Is the payments outage related to last night's change?"*. Each incident gets one thread, `<user>:<incident>`, with `--user` defaulting to `eng-104`.

## Before you start

The pause only happens once `approval.py` has the real `interrupt()`. With the starter `approval.py`, `approve` auto-approves as "nobody (no human was asked)" and the graph never pauses.

- Finish Lab 02 Part 1 in `approval.py`, **or**
- copy the solution in: `cp solutions/approval.py approval.py` (and `solutions/incident_graph.py` if your Lab 01 TODOs are not done).

**Reset to a clean slate** between scenarios (SQLite fallback; with `CHECKPOINT_DSN` set, use `await lab4.reset("eng-104:INC-2041")` in a notebook instead):

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
```

Check what was paged at any point: `cat data/escalations.jsonl`.

---

## Scenario 1 · Approve (the happy path)

```bash
python investigate.py start INC-2041
```
Expect: five `gathered <source> N items` lines (changes, diagnostics, tickets, logs, knowledge), then `done: intake`, `done: explain`, `done: propose`, then
`PAUSED: escalate INC-2041 P2 -> P1, page payments-platform on-call, request emergency CAB approval for CR-3318?`

```bash
python investigate.py status INC-2041
```
Expect: `next: ('approve',)`, an evidence count (around 14), and `waiting for a decision on: emergency CAB approval for CR-3318 (P1)`.

```bash
python investigate.py approve INC-2041
```
Expect: `done: approve`, `done: escalate`, `done: report`, and a report ending `Escalated INC-2041 to P1 (created): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.`

```bash
python investigate.py status INC-2041
```
Expect: `next: finished`.

## Scenario 2 · Edit, then approve

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
python investigate.py start INC-2041
python investigate.py edit INC-2041 --set page="payments-platform on-call; release manager"
```
Expect: the report shows `paged payments-platform on-call; release manager`. The edit is merged into the proposal before `escalate` runs.

Variation: `--set priority=P2 --set request="CAB review for CR-3318"` changes several fields at once (repeat `--set`).

## Scenario 3 · Reject

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
python investigate.py start INC-2041
python investigate.py reject INC-2041 --reason "CAB already convened"
```
Expect: the report ends `Escalation declined by eng-104: CAB already convened.` and `data/escalations.jsonl` does **not** exist.

Variation: omit `--reason` → `no reason given`.

## Scenario 4 · A different approver

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
python investigate.py start INC-2041 --user eng-207
python investigate.py status INC-2041 --user eng-207
python investigate.py approve INC-2041 --user eng-207
```
Expect: the thread is `eng-207:INC-2041`, separate from `eng-104`'s. The report says `approved by eng-207`. Without `--user eng-207`, `status` reports a different (empty) thread.

## Scenario 5 · Crash and resume

The slow logs source can be stretched with `LOGS_DELAY_S` so you have time to kill the process.

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
LOGS_DELAY_S=20 python investigate.py start INC-2041
```
When four `gathered …` lines have appeared and `logs` is still sleeping, press **Ctrl+C** (or `kill -9` the process from another terminal).

```bash
python investigate.py status INC-2041
python investigate.py resume INC-2041
```
Expect: `status` shows `next:` still inside the gather step. `resume` carries on from the last checkpoint and does **not** repeat the sources that already finished. It then pauses at approval as in Scenario 1.

Compare durability modes (guide §3.3):

```bash
LOGS_DELAY_S=20 python investigate.py start INC-2041 --durability exit
```
With `exit`, checkpoints are written only when the run exits, so a hard kill loses more work. With `sync` (the default), every step is written before the next starts.

## Scenario 6 · Guards (these should refuse, not crash)

| Command | Expected |
|---|---|
| `python investigate.py start INC-2041` (twice) | Second run: `INC-2041 already has a thread: use status, resume or a decision.` |
| `python investigate.py approve INC-2041` before any `start` | `INC-2041 is not waiting for a decision (next: finished).` (nothing to approve on an empty thread) |
| `python investigate.py approve INC-2041` after it already finished | `INC-2041 is not waiting for a decision (next: finished).` |
| `python investigate.py reject INC-2041 --reason x` after approval | Same refusal. A decision cannot be taken twice. |
| `python investigate.py status INC-9999` | `next: finished · evidence: 0`: an empty thread, no crash. |
| `python investigate.py start INC-9999` | Fails in `intake` with `KeyError: "No ticket 'INC-9999'"`. |

## Scenario 7 · No decision needed

```bash
python investigate.py start INC-2038
```
INC-2038 is the open identity-svc incident, and no change is waiting on approval. Expect `propose` to route straight to `report`: no `PAUSED` line, no escalation, and a report that ends after the evidence summary.

(`INC-2041` is the only incident that triggers the approval pause in the lab data.)

## Scenario 8 · Idempotent escalation

```bash
rm -f outputs/checkpoints.sqlite* data/escalations.jsonl
python investigate.py start INC-2041
python investigate.py approve INC-2041
wc -l data/escalations.jsonl
```
Expect exactly **1** line. Then re-run `escalate` from a checkpoint with time travel (below) and check again: it must still be 1. A stable idempotency key means a second run reports `(exists)` instead of paging again. If you still have the starter `escalate()` with `uuid.uuid4()`, you will get 2 lines: that is the bug Lab 02 fixes.

## Scenario 9 · Time travel

```bash
python timetravel.py INC-2041                  # the checkpoint history, oldest first
python timetravel.py INC-2041 --from approve   # re-run from just before approve
```
Expect: a `step N  loop/input/update  next=(...)` listing (about 12 checkpoints), then `re-ran from <id> -> paused again`. The graph returns to the approval pause rather than escalating a second time.

## What to check across all scenarios

- **`status` never changes anything.** It only reads the checkpoint.
- **One thread per `user:incident`.** Changing `--user` or the incident changes the thread.
- **Pause is durable.** Close the terminal after `start`, come back later, run `approve`: it works.
- **LLM variability.** The explanation text varies between runs. The structure (the five sources, the pause, the escalation line) must not.
