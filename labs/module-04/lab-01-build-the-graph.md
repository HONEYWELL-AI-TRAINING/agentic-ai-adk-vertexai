# Lab 01 — Build the durable investigation graph

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~40 minutes |
| **Covers** | H1 (use case) · H2 Steps 1–2 (the graph and its checkpointer; five sources with `Send`) |
| **Guide sections** | §1 · §2.1–§2.3 · §3.1–§3.2 · §3.5 · §4.5 · §5.1–§5.3 · §8.1–§8.2 |
| **Notebook** | [`notebooks/lab-01-build-the-graph.ipynb`](notebooks/lab-01-build-the-graph.ipynb) · solution in [`solutions/`](solutions/lab-01-build-the-graph.ipynb) |
| **You will need** | The Module 3 labs (this folder holds their reference package and `rag_graph.py`). `CHECKPOINT_DSN` is recommended; without it, checkpoints go to `outputs/checkpoints.sqlite`. |

## Learning objectives

By the end of this lab you will be able to:

1. Describe the investigation as a graph, and say which decisions belong to edges and which to the model.
2. Give a state key a reducer, and explain why parallel writers need one.
3. Fan out to five systems with `Send`, one task per system.
4. Run a graph on a checkpointer, address a run by its thread ID, and guard against restarting a thread.
5. Reuse Module 3's nodes as a subgraph, and narrow its output so a reducer does not double the evidence.
6. Turn a failing source into a recorded gap with a retry policy and an error handler.

---

## Part 1 — The use case, end to end (8 min)

The trainer's demo, run from your notebook: the **reference** workflow in `solutions/` investigates
INC-2041 (guide §1, §8.1).

```mermaid
flowchart TB
    S(["START"]) --> I["intake<br/>ticket, service, owner"]
    I -->|"Send × 5"| G["gather<br/>knowledge · changes · diagnostics<br/>tickets · logs"]
    G --> X["explain (subgraph)<br/>grade → generate → verify"]
    X --> P{"propose"}
    P -->|"escalation needed"| AP["approve<br/>⏸ interrupt"]
    P -->|"nothing to decide"| R["report"]
    AP -->|"approve / edit"| E["escalate<br/>idempotent write"]
    AP -->|"reject"| R
    E --> R
    R --> N(["END"])

    style S fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style I fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style P fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style AP fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style E fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style R fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style N fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

```python
# (notebook)
ref = lab4.load_graph(reference=True)
async with open_checkpointer() as saver:
    graph = ref.builder.compile(checkpointer=saver)
    await lab4.run(graph, lab4.start_input(), demo)                 # runs until the pause
    ...
    await lab4.run(graph, Command(resume={"action": "approve", "by": "eng-104"}), demo)
```

**Expected (offline):**

```
  done: intake
  gathered knowledge    5 items
  gathered changes      3 items
  gathered diagnostics  2 items
  gathered tickets      3 items
  gathered logs         1 items
  done: explain
  done: propose
PAUSED: escalate INC-2041 P2 -> P1, page payments-platform on-call, request emergency CAB approval for CR-3318?

Paused at ('approve',) with 14 evidence items, 6 checkpoints so far. No process needs to stay running.

  done: approve
  done: escalate
  done: report

Very likely yes: DEP-8812 (...) started at 00:40, and rollout of DEP-8812 is stalled at 0/3 ready pods ...
Escalated INC-2041 to P1 (created): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.
```

| What you saw | Why it matters |
| ------------ | -------------- |
| Five `gathered` lines from one step | One `Send` task per system, in parallel (Part 2) |
| `PAUSED`, then nothing running | The pause is rows in the checkpoint store, not a waiting process (Lab 02) |
| The answer is Module 3's | `explain` is Module 3's grade → generate → verify, reused (Part 4) |
| The graph, not the model, decided to ask | The incident process is in the edges: escalation needs a human |

## Part 2 — State, reducers and fan-out (TODO, 10 min)

Each state key is a channel with a merge rule. By default the last write wins; a **reducer** merges
(guide §2.2). Five parallel writers to a plain list fail:

**Expected:**

```
InvalidUpdateError: At key 'ev': Can receive only one value per step. Use an Annotated key to handle multiple values.
```

Now complete the two `TODO`s in the `%%writefile ../incident_graph.py` cell:

```python
# (notebook) TODO, in incident_graph.py
class IncidentState(TypedDict, total=False):
    ...
    evidence: list[Evidence]                              # TODO (Lab 01 Part 2): five parallel writers need a reducer
    gaps: Annotated[list[str], operator.add]              # sources that failed after their retries
    ...


def fan_out(state: IncidentState) -> list[Send]:
    # TODO (Lab 01 Part 2): return one Send("gather", task) per source in SOURCES.
    raise NotImplementedError("Lab 01 Part 2: implement fan_out()")
```

`Send(node, arg)` runs `node` once per `arg`, all in the same super-step, and each task receives its own
argument instead of the whole state (guide §5.1). `gather` looks up the collector for `task["source"]`.

**Expected:**

```
✅ Part 2 checks passed: ['knowledge', 'changes', 'diagnostics', 'tickets', 'logs']
```

| Channel behaviour | Declared as | Here |
| ----------------- | ----------- | ---- |
| Last write wins | `answer: str` | `answer`, `proposal`, `decision`: one owner each |
| Append | `Annotated[list[X], operator.add]` | `evidence`, `gaps`: five writers in one step |
| Replace despite a reducer | Return `Overwrite(value)` | Resetting an appended list (not needed here) |

> **Engineering takeaway:** Parallelism belongs to the graph, not the node. `asyncio.gather` inside one
> node would also run the five calls together, but a crash would lose all five and a retry would repeat
> all five. One `Send` task per system makes each system its own unit of durability (guide §5.1).

## Part 3 — A checkpointer, threads and the start guard (8 min)

`checkpoints.open_checkpointer()` returns an `AsyncPostgresSaver` on `CHECKPOINT_DSN` and creates or
migrates its tables. Without `CHECKPOINT_DSN` it returns an `AsyncSqliteSaver` on
`outputs/checkpoints.sqlite`: the same API, durable across restarts, on one machine only (guide §3.2).

```python
# checkpoints.py (excerpt)
async with AsyncPostgresSaver.from_conn_string(os.environ["CHECKPOINT_DSN"]) as saver:
    await saver.setup()                          # idempotent: creates and migrates the checkpoint tables
    yield saver
```

Run your graph from the command line, in its own process, then read the thread:

**Expected (offline, SQLite):**

```
  done: intake
  gathered knowledge    5 items
  ...
  done: propose
  done: approve
  done: escalate
  done: report

Very likely yes: DEP-8812 (...) ...
Escalated INC-2041 to P1 (created): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by nobody (no human was asked).

$ python investigate.py status INC-2041
next: finished  ·  evidence: 14  ·  checkpoint: 2026-12-01T01:16:48.102285+00:00

$ python investigate.py start INC-2041      # again
INC-2041 already has a thread: use status, resume or a decision.

checkpoint rows for eng-104:INC-2041: {'checkpoints': 14, 'writes': 41}
```

With `CHECKPOINT_DSN` the rows are `{'checkpoints': 14, 'checkpoint_blobs': 12, 'checkpoint_writes': 41}`:
the PostgreSQL saver keeps most channel values in a separate blobs table.

| What you saw | Concept |
| ------------ | ------- |
| `status` in a new process sees the finished run | The state is in the store, addressed by `thread_id` `eng-104:INC-2041` (guide §3.1) |
| A second `start` is refused | New input on an existing thread does **not** reset it: it would run again on top of the old state, and `evidence` would double through its reducer |
| `approved by nobody (no human was asked)` | Your `approval.py` is still the starter: the graph paged the on-call rota without asking. Lab 02 fixes it |

> **Common trap:** Re-running `start` on a finished thread. The Checkpointers docs: "Reusing a thread ID
> alone does not mean that execution resumes", and new input "does not clear the thread." That is why
> `investigate.py` refuses `start` when the thread already has state.

## Part 4 — Module 3 as a subgraph, and its output schema (7 min)

```mermaid
flowchart LR
    G2["parent: gather ×5<br/>(IncidentState)"] --> GR
    subgraph EX["explain subgraph · RagState · output: relevant + answer"]
        GR["grade"] --> GE["generate"]
        GE --> VE["verify"]
        VE -.->|"revise once"| GE
    end
    VE --> PR["parent: propose"]

    style EX fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style G2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PR fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style GR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style GE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style VE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

`explain` is Module 3's grade, generate and verify nodes, compiled as a graph with
`output_schema=Explained`, and added to this graph as one node (guide §5.2). The notebook builds a
variant without the output schema and stops both before `approve` with a static breakpoint,
`interrupt_before=["approve"]`, which is a debugging tool (guide §4.5).

**Expected (offline):**

```
with output_schema     evidence 14   relevant 11
without output_schema  evidence 28   relevant 11
```

Without the output schema, the subgraph returns its whole state, including `evidence`, and the parent's
`operator.add` reducer appends it to the evidence that is already there. Every citation number after the
first fourteen would then point at a duplicate.

> **Common trap:** A shared key with a reducer and no output schema. Narrow the subgraph's output to the
> keys it actually produces (`relevant`, `answer`), or call it from a node function that maps its result.

## Part 5 — Failure as data: retries, a timeout and a gap (7 min)

```python
# incident_graph.py (excerpt)
builder.add_node("gather", gather, retry_policy=RetryPolicy(max_attempts=3), timeout=60,
                 error_handler=source_unavailable)


def source_unavailable(task: dict, error: NodeError) -> IncidentState:
    """After the retries: record the gap and let the investigation carry on without that source."""
    return {"gaps": [f"{task['source']}: {type(error.error).__name__}: {error.error}"]}
```

The notebook replaces the logs collector with one that raises `ConnectionError`, and runs the graph on an
`InMemorySaver`, stopped before `approve`.

**Representative output (offline; the intervals include jitter):**

```
logs attempts: 3 (gaps between them: 0.6 s, 1.4 s)
evidence kept: 13 · gaps: ['logs: ConnectionError: logs backend down']
✅ three attempts, then a recorded gap instead of a crash
```

| Setting | Behaviour (Fault tolerance docs) |
| ------- | -------------------------------- |
| `RetryPolicy` | 3 attempts including the first, 0.5 s initial interval, backoff factor 2, jitter |
| `timeout=60` | Async nodes only; a timed-out attempt raises `NodeTimeoutError`, which is retried |
| `error_handler` | Runs after the retries; for a `Send` task it receives the task's argument and a `NodeError` |

> **Common trap:** Assuming every network failure is retried. The default policy does not retry Python's
> built-in `TimeoutError` (an `OSError`) or programming errors. Pass `retry_on=` with the exceptions your
> backends raise, and test the policy by making a collector fail, as this part does.

---

## Checkpoint questions

<details>
<summary>1. Why is the escalation rule in `propose`'s code instead of in a prompt?</summary>

Because it is the incident process, not a judgement: escalate an open, non-P1 incident whose fix waits for
approval. In code it runs the same way every time, it can be tested, and it shows up in the checkpoint
history. The model still does what needs judgement: grading the evidence and writing the explanation.
</details>

<details>
<summary>2. Five tasks wrote `evidence` in one super-step. What would `Overwrite` be for?</summary>

For a node that needs to replace an appended list instead of adding to it, such as clearing old evidence
before a fresh gather. Only one node may return `Overwrite` for a key in a step; the reducer still applies
to every other update.
</details>

<details>
<summary>3. Your second `start` was refused. What would have happened without the guard?</summary>

The graph would have run again from `intake` on the same thread, on top of the old state: the five gathers
would append 14 more evidence items through the reducer (28 in all), and the run would have escalated, or
asked for approval, a second time.
</details>

<details>
<summary>4. When would you call a subgraph from a node function instead of adding it as a node?</summary>

When the subgraph's state does not share key names with the parent's, or when one node needs to call
several subgraphs. The node function maps the parent state into the subgraph's input and its result back to
a parent update, so no reducer can double anything by accident.
</details>

<details>
<summary>5. The logs source failed and the investigation carried on. When should a missing source stop it instead?</summary>

When the answer is unsafe without it: for example, if the change records were missing, the explanation
could not rule out last night's changes. Then route on `gaps` (to a human, or to a retry later) instead of
proposing an escalation. A gap is information the report must state either way.
</details>

---

## Clean up

Keep `incident_graph.py`: Lab 02 runs it. The setup cell of Lab 02 deletes the `eng-104:INC-2041` thread
and the escalation records, so you start Lab 02 from a clean thread.

**Next:** [Lab 02 — Pause, crash and resume](lab-02-pause-crash-resume.md)
