# Lab 02 — Pause, crash and resume

| | |
| --- | --- |
| **Level** | Intermediate → Advanced |
| **Duration** | ~45 minutes |
| **Covers** | H2 Steps 3–5 (the interrupt before escalation; kill the process mid-run and resume; time travel) · H3 (Solution Build) |
| **Guide sections** | §3.3–§3.6 · §4.1–§4.4 · §6.1–§6.3 · §8.2–§8.3 |
| **Notebook** | [`notebooks/lab-02-pause-crash-resume.ipynb`](notebooks/lab-02-pause-crash-resume.ipynb) · solution in [`solutions/`](solutions/lab-02-pause-crash-resume.ipynb) |
| **You will need** | Lab 01's `incident_graph.py`. `CHECKPOINT_DSN` recommended, SQLite otherwise. Part 4 runs processes and kills them, so it needs Linux or macOS for a true `SIGKILL` (on Windows, `kill()` terminates the process abruptly too). |

## Learning objectives

By the end of this lab you will be able to:

1. Pause a graph for a human with `interrupt()`, validate the reply with a response schema, and resume it.
2. Approve, edit and reject a paused run, and edit a paused proposal without cancelling the pause.
3. Make the one side effect idempotent with a key derived from durable state.
4. Kill the process mid-run, resume it, and show that only unfinished work runs again.
5. Explain what each durability mode survives.
6. Replay history from a past checkpoint, and record the workflow's decisions in `WORKFLOW.md`.

---

## Part 1 — An interrupt before escalation (TODO, 10 min)

```mermaid
sequenceDiagram
    participant E as On-call engineer
    participant C as investigate.py
    participant G as Graph
    participant DB as Checkpoint store

    C->>G: start INC-2041
    G->>G: intake → gather → explain → propose
    G->>G: approve: interrupt(proposal)
    G->>DB: checkpoint + pending interrupt
    G-->>C: PAUSED: escalate INC-2041 P2 → P1?
    Note over C,DB: process exits. Minutes or hours pass.
    E->>C: approve INC-2041
    C->>G: Command(resume={"action": "approve", "by": "eng-104"})
    G->>DB: load checkpoint
    G->>G: approve runs again, and interrupt() returns the decision
    G->>G: escalate → report
```

Complete the two `TODO`s in the `%%writefile ../approval.py` cell:

```python
# (notebook) TODO, in approval.py
def approve(state: dict) -> Command[Literal["escalate", "report"]]:
    # TODO (Lab 02 Part 1): pause for the on-call engineer before anything is paged.
    #   decision = interrupt(state["proposal"], response_schema=Decision)    # waits for Command(resume=...)
    #   On "reject": Command(goto="report", update={"decision": decision}).
    #   On "approve" or "edit": merge decision.get("edits", {}) into the proposal, then
    #   Command(goto="escalate", update={"decision": decision, "proposal": <the merged proposal>}).
    decision = {"action": "approve", "by": "nobody (no human was asked)"}     # replace: nobody is asked yet
    return Command(goto="escalate", update={"decision": decision})


def escalate(state: dict, config: RunnableConfig) -> dict:
    p = state["proposal"]
    key = str(uuid.uuid4())                          # TODO (Lab 02 Part 1): the same key on every re-run of this node
    ...
```

`interrupt(value)` saves the checkpoint and surfaces `value`. `Command(resume=decision)` on the same thread
runs `approve` again **from its first line**, and this time `interrupt()` returns `decision` (guide §4.1).
`response_schema=Decision` (LangGraph 1.2.12 or later) validates the reply and travels with the interrupt
as JSON Schema, so a UI can render a form from it.

**Expected (offline):**

```
  done: propose
PAUSED: escalate INC-2041 P2 -> P1, page payments-platform on-call, request emergency CAB approval for CR-3318?

payload: {'incident': 'INC-2041', 'from': 'P2', 'priority': 'P1', 'page': 'payments-platform on-call', 'request': 'emergency CAB approval for CR-3318'}
reply schema fields: ['action', 'by', 'edits', 'reason']
rejected reply: Input should be 'approve', 'edit' or 'reject'
✅ Part 1 checks passed
```

| Rule of interrupts (guide §4.4) | Why | Here |
| ------------------------------- | --- | ---- |
| Code before `interrupt()` must be safe to repeat | The node runs again on resume | `approve` does nothing before it; the write is in `escalate` |
| No bare `try/except` around `interrupt()` | It works by raising a special exception | None |
| Keep the order of `interrupt()` calls fixed | Resume values are matched by position | One per node |
| JSON-serialisable payloads | The payload is checkpointed | `proposal` is a dict |

> **Enterprise reality:** `by` is whatever the caller says. In production the resume call comes from an
> authenticated endpoint that sets `by` from the verified identity and checks that this person may approve
> a P1 for this service (Module 11).

## Part 2 — Decide: edit, reject, and the edit trap (8 min)

```mermaid
flowchart TB
    P["Paused in approve"] --> A["Edit through the reply<br/>edit --set page=..."]
    P --> B["edit_proposal: update as propose,<br/>goto approve"]
    P --> C["update_state(values) alone"]
    A --> OK1["edits merged → escalate"]
    B --> OK2["approve runs again →<br/>pauses on the edited proposal"]
    C --> BAD["next = ()<br/>the pause is gone"]

    style P fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OK1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OK2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style BAD fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

**Edit through the reply**, from the command line:

```bash
# (notebook) - the cell runs this from labs/module-04
python investigate.py edit INC-2041 --set page="payments-platform on-call; release manager"
```

**Expected (offline):**

```
  done: approve
  done: escalate
  done: report

Very likely yes: DEP-8812 (...) ...
Escalated INC-2041 to P1 (created): paged payments-platform on-call; release manager, requested emergency CAB approval for CR-3318, approved by eng-104.
```

Then two more threads: the trap, and the safe way for someone other than the approver to change what is
being approved (guide §4.3).

**Expected (offline):**

```
plain update_state: next=(), pending interrupts=0  <- the pause is gone
edit_proposal:      next=('approve',), page='payments-platform on-call; release manager'
  done: approve
  done: report

Very likely yes: DEP-8812 (...) ...
Escalation declined by eng-104: CAB already convened.
```

`update_state` writes a checkpoint "as" a node, and the next step comes from that node's **static** edges.
`propose` and `approve` route with `Command`, so they have none, and the run simply ends. `edit_proposal`
writes the change as `propose` with `Command(update=..., goto="approve")`, so `approve` runs again and asks
about the edited proposal.

> **Common trap:** Calling `update_state(config, {"proposal": ...})` on a thread paused in a
> `Command`-routed node. Verified with `as_node` left out, `"propose"` and `"approve"`: the interrupt
> disappears and the next `Command(resume=...)` does nothing. Edit through the reply, or route with a
> `Command`. If it has happened, time travel gets the pause back (Part 5).

## Part 3 — An idempotent escalation (7 min)

Checkpoints cover state, not the outside world (guide §3.6). A node runs more than once after a crash
between the write and the checkpoint, on a retry, or in a replay. The notebook runs `escalate` again on the
finished thread, as a resume or a replay would.

**Expected:**

```
first run:  created | eng-104:INC-2041:P1
run again:  exists | eng-104:INC-2041:P1
records for eng-104:INC-2041: 1
✅ Part 3 checks passed
```

```mermaid
flowchart LR
    RUN["escalate runs<br/>(first time, after a resume,<br/>or in a replay)"] --> KEY["key =<br/>thread_id + priority"]
    KEY --> CHK{"key already<br/>recorded?"}
    CHK -->|"no"| W["page + record<br/>status: created"]
    CHK -->|"yes"| X["return the record<br/>status: exists"]

    style RUN fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style KEY fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style CHK fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style W fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

The starter's `uuid.uuid4()` key is different on every run, so it would page the on-call rota again on every
re-run. A key from the thread ID and the approved priority is in the checkpoint and the same every time.

> **Production baseline:** `escalate_incident`'s check-then-write on a JSONL file is a teaching stand-in, not
> safe under concurrency. In production the key goes to a system that enforces it: a ticketing API's
> idempotency header, or a unique constraint with `INSERT … ON CONFLICT DO NOTHING`.

## Part 4 — Kill the process mid-run and resume (12 min)

The outline's proof. `lab4.start_and_kill()` starts `investigate.py start INC-2041` with
`LOGS_DELAY_S=20`, reads its progress lines, and kills the process (`SIGKILL`) once four sources have
reported, while the pod-log source is still sleeping (guide §3.4).

**Expected (offline, SQLite; the timestamp and process ID differ):**

```
  done: intake
  gathered knowledge    5 items
  gathered changes      3 items
  gathered diagnostics  2 items
  gathered tickets      3 items
# killed process 79728 after 4 sources (exit code -9)

$ python investigate.py status INC-2041
next: ('gather',)  ·  evidence: 13  ·  checkpoint: 2026-12-01T01:16:58.597068+00:00
checkpoint rows: {'checkpoints': 3, 'writes': 20}

$ python investigate.py resume INC-2041
  gathered logs         1 items
  done: explain
  done: propose
PAUSED: escalate INC-2041 P2 -> P1, page payments-platform on-call, request emergency CAB approval for CR-3318?

$ python investigate.py approve INC-2041
  done: approve
  done: escalate
  done: report

Very likely yes: DEP-8812 (...) ...
Escalated INC-2041 to P1 (created): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.
✅ only the unfinished source (logs) ran again after the kill
```

With `CHECKPOINT_DSN` the rows read `{'checkpoints': 3, 'checkpoint_blobs': 2, 'checkpoint_writes': 20}`.

| Observation | Concept |
| ----------- | ------- |
| `next: ('gather',)` with 13 of 14 items after the kill | Each finished task's writes are stored as **pending writes**, even though the super-step never completed |
| `resume` (`invoke(None, config)`) ran only `logs` | Resume works at node granularity: finished tasks are not repeated |
| The console stopped mid-run, the database did not | Trust `status`, not the console; `python -u` or `PYTHONUNBUFFERED=1` when you pipe |

Then the same kill with `--durability exit`:

**Expected:**

```
# killed process 79749 after 4 sources (exit code -9)
next: finished  ·  evidence: 0  ·  checkpoint: None
langgraph.errors.EmptyInputError: Received no input for __start__
```

| Mode | When it writes | After `kill -9` mid-gather |
| ---- | -------------- | -------------------------- |
| `"exit"` | Only when the run exits | Nothing saved; `resume` raises `EmptyInputError` |
| `"async"` (default) | While the next step runs | Usually resumes; "a small risk" of losing the last checkpoint |
| `"sync"` (this workflow) | Before the next step starts | Resumes; only `logs` re-runs |

## Part 5 — Time travel, and the Solution Build (8 min)

```mermaid
flowchart LR
    C4["step 4<br/>next: approve"] --> C5["step 5<br/>next: escalate"]
    C5 --> C6["step 6 · report"]
    C5 -.->|"replay: invoke(None, step-5 config)"| X["escalate again → exists"]
    C4 -.->|"replay: invoke(None, step-4 config)"| R4["⏸ paused again →<br/>a new decision"]

    style C4 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C5 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C6 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R4 fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
```

Every checkpoint stays in the thread's history. **Replay** re-runs the graph from a past checkpoint,
"including any LLM calls, API requests, and interrupts" (guide §6.2).

**Expected (offline; checkpoint IDs differ):**

```
$ python timetravel.py INC-2041
step -1  input  next=('__start__',)  1c2dd42f
step  0  loop   next=('intake',)  35867b02
step  1  loop   next=('gather', 'gather', 'gather', 'gather', 'gather')  b7833af8
step  2  loop   next=('explain',)  971e9acf
step  3  loop   next=('propose',)  d21c2ce0
step  4  loop   next=('approve',)  300a7d6b
step  5  loop   next=('escalate',)  564ffa0e
step  6  loop   next=('report',)  d7947a7e
step  7  loop   next=()  fa90a561

$ python timetravel.py INC-2041 --from escalate
re-ran from 564ffa0e -> Escalated INC-2041 to P1 (exists): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.

$ python timetravel.py INC-2041 --from approve
re-ran from 300a7d6b -> paused again

$ python investigate.py reject INC-2041 --reason "CAB already convened"
Escalation declined by eng-104: CAB already convened.

escalation records for eng-104:INC-2041: 1
```

> **Common trap:** Resuming an old checkpoint directly. A `Command(resume=...)` sent with the config of a
> checkpoint that was already answered reuses the stored answer. Replay first (`invoke(None, before.config)`),
> then resume the thread's head, without a `checkpoint_id` (guide §6.2).

The last cell writes the Solution Build, `WORKFLOW.md`, from `templates/WORKFLOW-template.md` with this
lab's evidence. **Expected (offline, excerpt):**

```markdown
| Interrupt | Before escalation; payload = the proposal; `response_schema` = `Decision` (action, by, edits, reason) | Lab 02 Part 1: a reply with action 'maybe' was rejected and the thread stayed paused |
| Side effects | One write, `escalate_incident`, keyed by thread and priority | Lab 02 Part 3 and Part 5: running escalate again, and replaying it, returned 'exists'; one record per thread |
| Proof of durability | `kill -9` during `gather`, then `resume` | Lab 02 Part 4: after kill -9, status showed next=('gather',) with 13 evidence items; resume re-ran only logs |
```

```bash
# (terminal) - from the repo root
git add labs/module-04/incident_graph.py labs/module-04/approval.py labs/module-04/checkpoints.py \
        labs/module-04/investigate.py labs/module-04/service_desk_agent/incidents.py labs/module-04/WORKFLOW.md
git commit -m "M04: durable incident investigation with a Postgres checkpointer and an approval interrupt"
```

## Part 6 — The same pause in ADK (optional, trainer demo, 5 min)

ADK 2.x graph workflows pause with `RequestInput`: a function node yields it, the run stops on a
long-running `adk_request_input` call, and a reply sent later, possibly from a new process, becomes the
node's output (guide §6.3). `resume_adk.py` keeps the session in SQLite with `DatabaseSessionService`.

**Expected (offline):**

```
propose: {'incident': 'INC-2041', 'from': 'P2', 'priority': 'P1', 'page': 'payments-platform on-call', 'request': 'emergency CAB approval for CR-3318'}
approve: paused for input
--- a new process ---
propose: {'incident': 'INC-2041', ...}
approve: {'action': 'approve', 'by': 'eng-104'}
escalate: {'key': 'adk:INC-2041:P1', ..., 'approved_by': 'eng-104', ..., 'status': 'created'}
```

The second `propose` line is replayed from the session's events; its body does not run again.

| Question | LangGraph | ADK 2.x |
| -------- | --------- | ------- |
| Durable state | A checkpoint per super-step, plus pending writes | The session's event log |
| Human input | `interrupt()` anywhere in a node | `RequestInput` from a graph node |
| Time travel | Replay and fork any checkpoint | Rewind a session to before an invocation |
| Fits best | Explicit, long-running, replayable processes: this workflow | Agent-centred apps with occasional pauses |

---

## Checkpoint questions

<details>
<summary>1. Where was the investigation while no process was running?</summary>

In the checkpoint store: the state after each super-step, the pending interrupt and its payload, all under
the thread ID. Nothing waits in memory. Any process with the thread ID can read the state, decide and
resume, which is what made `approve` from a new process work.
</details>

<details>
<summary>2. After the kill, only `logs` ran again. What would run again if the kill had happened during `escalate`?</summary>

`escalate` itself, from its first line, because resumption works at node granularity. If the write had
already reached `escalations.jsonl`, the idempotency key would find it and return `exists`, so the on-call
rota is paged once. That is why the write is idempotent and sits in its own node after the decision.
</details>

<details>
<summary>3. Why does `investigate.py` use `durability="sync"` when the default is `"async"`?</summary>

This workflow has a side effect and waits hours for a human, so what it reports must already be on disk.
`sync` writes each checkpoint before the next step starts; the cost, one database round trip per super-step,
is negligible next to a model call. `exit` cannot survive a crash at all.
</details>

<details>
<summary>4. CAB approves CR-3318 while the escalation waits two hours. What should happen when the engineer approves?</summary>

The proposal is stale: requesting emergency approval for an approved change is wrong. A production
`escalate` re-reads the change record before it writes, or the graph routes back through `gather` when the
pause has outlived the evidence (guide §4.4). Module 3's live-evidence TTL is the same idea.
</details>

<details>
<summary>5. Who should be allowed to replay a production thread, and why?</summary>

Very few people, through an audited tool. A replay re-runs model calls, interrupts and side effects; it is
safe only if every write is idempotent, and it can still page someone if a key is wrong. Treat replay as an
operation with its own approval, not a debugging convenience.
</details>

---

## Clean up

Keep `approval.py` and `WORKFLOW.md` with Lab 01's files: together they are the Solution Build. Delete your
threads when you are done (README, *Cleaning up*). `data/escalations.jsonl` and `adk_sessions.db` are
git-ignored.

**Next module:** *Module 5 — MCP Foundations & Integration* connects the Service Desk Agent to a prebuilt MCP
server, inspects the traffic with MCP Inspector, and reviews prebuilt servers for over-permissioned tools:
the first step towards putting this module's five systems behind governed connectors.
