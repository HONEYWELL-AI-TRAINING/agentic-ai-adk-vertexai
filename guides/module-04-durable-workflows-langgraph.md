# Module 4 — Durable Workflows with LangGraph

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6 · 8 hours)
> **Duration:** 2 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. This module covers "durable workflows with human interrupts": the Module 3 investigation as an explicit LangGraph graph that gathers evidence in parallel, checkpoints every step to PostgreSQL, pauses for the on-call engineer before escalating, and resumes where it stopped after a crash. Modules 1–3 covered code-based agents, engineered context, long-term memory and agentic RAG.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Graphs as explicit control flow](#2-graphs-as-explicit-control-flow)
3. [Durable execution: checkpointers, threads and resuming after failure](#3-durable-execution-checkpointers-threads-and-resuming-after-failure)
4. [Human-in-the-loop with interrupts](#4-human-in-the-loop-with-interrupts)
5. [Sub-graphs and parallel fan-out with the Send API](#5-sub-graphs-and-parallel-fan-out-with-the-send-api)
6. [Streaming, time-travel debugging, and LangGraph vs ADK](#6-streaming-time-travel-debugging-and-langgraph-vs-adk)
7. [Stretch: a production Postgres checkpointer and serving the graph](#7-stretch-a-production-postgres-checkpointer-and-serving-the-graph)
8. [Hands-on lab: a durable incident investigation](#8-hands-on-lab-a-durable-incident-investigation)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 3 — Agentic RAG](./module-03-agentic-rag.md).
> This module assumes Module 3's LangGraph version of the investigation (`rag_graph.py`, Module 3 §6.3), its evidence model with a kind, a reference and a time for every item (Module 3 §6.1), the citation check (Module 3 §5.3), and ADK 2.x graph workflows with routes (Module 1 §5.2). It turns that one-shot answer into a long-running, restartable workflow with a human decision in the middle.

> **Outline note:** The latest revision of the outline numbers the modules in teaching order. Durable workflows were Module 5 in the previous revision; MCP is now Modules 5–6 and fine-tuning is Module 7. The Module 1–2 guides and decks still use the old numbers; the Module 3 guide, labs and deck have been updated. This guide uses the new ones throughout.

---

## 1. Why this module matters

At 07:40 UTC on Saturday 28 November the Module 3 agent answered the payments-platform engineer: DEP-8812 stalled the payments rollout, and the fix, CR-3318, is waiting for CAB approval. The incident process now asks for more than an answer. Someone has to gather evidence from every system that matters, write up the cause, propose raising INC-2041 from P2 to P1 with an emergency CAB request, and get the on-call engineer's approval before anyone is paged. The approval can take two minutes or two hours. Meanwhile the process may be redeployed, the lab VM may restart, or the pod-log backend may hang.

A chat loop keeps all of that in memory. When the process dies, the investigation is gone. Starting again repeats every search and model call, and with careless code it pages the on-call rota twice. A **durable workflow** fixes this. The steps are an explicit graph. Each step's result is checkpointed to PostgreSQL. A human decision is an **interrupt** that waits without a running process. And after a crash, the run resumes from the last checkpoint instead of starting over.

The deliverable is the **Solution Build's durable incident-investigation workflow**. It is Module 3's LangGraph flow, extended with five parallel evidence sources, a Postgres checkpointer, an interrupt before escalation and an idempotent escalation step. You prove it is durable by killing the process mid-run and resuming.

```mermaid
flowchart LR
    A["Module 3:<br/>agentic RAG<br/>one answer, in memory"] --> B["Module 4:<br/>durable workflow<br/>checkpoints + interrupt"]
    B --> C["Module 5:<br/>the five systems<br/>behind MCP"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

Outline topics, verbatim: **T1** Graphs as explicit control flow: state schemas, reducers, nodes, conditional edges, cycles · **T2** Durable execution: checkpointers and threads; resuming after failure · **T3** Human-in-the-loop with interrupts: pause, inspect, edit state, resume · **T4** Sub-graphs and parallel fan-out with the Send API · **T5** Streaming and time-travel debugging; LangGraph vs ADK for a given workflow · **T6** Stretch: Postgres checkpointer for production; serving a graph with LangGraph Platform.

| Topic group | Outline topics | Guide section | Hands-on (suggested minutes) | Tools |
| ----------- | -------------- | ------------- | ---------------------------- | ----- |
| Graphs as control flow | T1 | §2 | H1 use case (10); H2 Step 1 | LangGraph |
| Durable execution | T2 | §3 | H2 Steps 1 and 4 | LangGraph, PostgreSQL checkpointer |
| Interrupts | T3 | §4 | H2 Step 3 | LangGraph |
| Sub-graphs and `Send` | T4 | §5 | H2 Step 2 | LangGraph |
| Streaming, time travel, LangGraph vs ADK | T5 | §6 | H2 Step 5; ADK as a trainer demo | LangGraph, Google ADK |
| Stretch | T6 | §7 | stretch | PostgreSQL checkpointer |
| Solution Build | — | §8.3 | H3 (5) | Git |

> **Pacing note:** The outline gives this module 2 hours, and the programme runs about 70% hands-on, which leaves roughly 85 minutes for H1–H3 and 35 for concepts. The outline gives no per-activity minutes, so the split above is a suggestion: H1 10, H2 70, H3 5. Teach §2–§5 as core and §6.1–§6.2 inside the lab. Demo §6.3 (ADK) in five minutes, and leave §7 as stretch or self-study.

> **Outline vs current lab code:** H2 says "rebuild the M03 flow as a LangGraph graph". Module 3's lab already ships that graph (`labs/module-03/rag_graph.py`, with an in-memory checkpointer). This module therefore **extends** it rather than rebuilding it. Module 3's grade, generate and verify nodes become a subgraph, unchanged (§5.2).

### Platform currency (checked 1 December 2026)

| Outline term | What is current | Covered in |
| ------------ | --------------- | ---------- |
| "Graphs … state schemas, reducers, nodes, conditional edges, cycles" | LangGraph 1.2.24. `StateGraph` with `input_schema` / `output_schema`, `Command` routing and `Overwrite`. The default recursion limit is 10,007 super-steps. Node-level `retry_policy`, `timeout` and `error_handler` (the last two from LangGraph 1.2) | §2, §3.5 |
| "Checkpointers and threads" | `langgraph-checkpoint` 4.3.2 and `langgraph-checkpoint-postgres` 3.2.1 (`AsyncPostgresSaver`). Durability modes `"exit"`, `"async"` (the default) and `"sync"` | §3 |
| "Human-in-the-loop with interrupts" | `interrupt()` and `Command(resume=...)`. `interrupt(..., response_schema=...)` validates the human's reply (LangGraph 1.2.12 or later). Static `interrupt_before`/`interrupt_after` are documented for debugging, not for human-in-the-loop | §4 |
| "Streaming" | Seven stream modes. `version="v2"` (LangGraph 1.1 or later) yields one dict shape for every mode | §6.1 |
| "Serving a graph with LangGraph Platform" | LangChain's docs now describe **LangSmith Agent Server**, deployed as Cloud, Hybrid, Self-hosted or Standalone. The CLI is still `langgraph-cli` (0.4.44) | §7.2 |
| "LangGraph vs ADK" | ADK 2.x graph workflows pause with `RequestInput` (ADK Python 2.0 or later). `ResumabilityConfig` resumes stopped invocations, and `FunctionTool(require_confirmation=...)` covers model-chosen tools | §6.3 |

Every code sample here was validated offline against `langgraph` 1.2.24, `langgraph-checkpoint` 4.3.2, `langgraph-checkpoint-postgres` 3.2.1, `psycopg` 3.3.9, `psycopg-pool` 3.3.3, `langchain` 1.5.2 and `google-adk` 2.15.1 (with its `db` extra for §6.3) on Python 3.12. Checkpoints went to PostgreSQL 17 in a local `pgvector/pgvector:0.8.7-pg17` container. Model calls went through Module 3's scripted offline stand-in for Gemini (`OfflineChat` in `rag_graph.py`), so the checks prove the control flow, persistence and recovery, not answer quality. The labs in `labs/module-04/` re-ran every step on PostgreSQL and on the SQLite fallback, with identical results. The kill-and-resume test used a real `SIGKILL`. LangSmith Agent Server, `langgraph dev`, and ADK's resumption of a crashed invocation were not run. Model output and console output in this guide are **representative**, captured from those offline runs. Timestamps are wall-clock, so yours will differ.

By the end of this module you will be able to:

- Model an investigation as an explicit graph: a typed state with reducers, nodes that return partial updates, conditional and `Command` routing, and bounded cycles.
- Make a graph durable with a Postgres checkpointer, choose a durability mode, and resume a thread after a crash without re-running finished work.
- Pause for a human with `interrupt()`, then inspect, edit and resume the paused thread safely, keeping side effects idempotent.
- Fan out to five systems with `Send`, reuse Module 3's nodes as a subgraph, and keep failed sources as stated gaps.
- Stream progress, debug with time travel, and decide between LangGraph and ADK for a given workflow.
- Ship the Solution Build's durable incident-investigation workflow and prove it by killing it mid-run.

---

## 2. Graphs as explicit control flow

### 2.1 From the Module 3 graph to an investigation workflow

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

Module 1 §2 framed the choice: a **workflow** when your code knows the steps, an **agent** when the next step depends on what the last one found. A major-incident investigation is mostly a workflow. The incident process names the systems to check, the order of the write-up, and the rule that a human approves an escalation. The model still does the parts that need judgement: grading evidence and writing the explanation. But the graph decides what runs next, and it decides the same way every time. That is what makes the run testable, resumable and auditable.

| | Module 3 `rag_graph.py` | Module 4 `incident_graph.py` |
| - | ----------------------- | ---------------------------- |
| Trigger | A question in a chat turn | An incident ID and a question |
| Evidence | A model-written query plan across three sources | A fixed fan-out to five systems, in parallel |
| Output | An answer with `[n]` citations | An answer, an escalation proposal, a human decision, a report |
| State lives in | `InMemorySaver` (lost on restart) | PostgreSQL (`AsyncPostgresSaver`) |
| A crash mid-run | Start again from scratch | Resume from the last checkpoint |
| Side effects | None (read-only tools) | One write, `escalate_incident`, made idempotent |

The wiring is short, and you can read it top to bottom:

```python
# incident_graph.py (excerpt): the graph
builder = StateGraph(IncidentState)
builder.add_node("intake", intake)
builder.add_node("gather", gather, retry_policy=RetryPolicy(max_attempts=3), timeout=60,
                 error_handler=source_unavailable)
builder.add_node("explain", explain)                 # a compiled graph is a node
builder.add_node("propose", propose)
builder.add_node("approve", approve)
builder.add_node("escalate", escalate)
builder.add_node("report", report)
builder.add_edge(START, "intake")
builder.add_conditional_edges("intake", fan_out, ["gather"])
builder.add_edge("gather", "explain")
builder.add_edge("explain", "propose")
builder.add_edge("escalate", "report")
builder.add_edge("report", END)
```

`builder` is not compiled here. Each script compiles it with the checkpointer it needs: Postgres for the lab (§3.2), `InMemorySaver` for unit tests, and none at all for Agent Server, which brings its own (§7.2).

### 2.2 State schemas and reducers

```mermaid
flowchart LR
    K["gather: knowledge<br/>5 items"] --> RD["reducer<br/>operator.add"]
    C["gather: changes<br/>3 items"] --> RD
    D["gather: diagnostics<br/>2 items"] --> RD
    T["gather: tickets<br/>3 items"] --> RD
    L["gather: logs<br/>1 item"] --> RD
    RD --> EV["state.evidence<br/>14 items"]

    style K fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RD fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style EV fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

The state schema is the workflow's contract. Every node reads it, and every node returns only the keys it changes. Each key is a **channel** with a rule for combining updates. By default the last write wins. A **reducer** (`Annotated[type, fn]`) merges instead:

```python
# incident_graph.py (excerpt): one state for the whole investigation
SOURCES = ("knowledge", "changes", "diagnostics", "tickets", "logs")


class IncidentState(TypedDict, total=False):
    incident: str                                    # INC-2041
    question: str
    service: str
    deployment: str
    priority: str
    team: str
    evidence: Annotated[list[Evidence], operator.add]     # five parallel writers: a reducer is required
    gaps: Annotated[list[str], operator.add]              # sources that failed after their retries
    relevant: list[Evidence]
    answer: str
    proposal: dict
    decision: dict
    escalation: dict
    report: str
```

`Evidence` is Module 3's `TypedDict` (`kind`, `ref`, `text`, `as_of`), imported from `rag_graph`, so the citation check and the grader work unchanged.

| Channel behaviour | How you declare it | Use it for |
| ----------------- | ------------------ | ---------- |
| Last write wins (default) | `answer: str` | Values one node owns: `answer`, `proposal`, `decision` |
| Append | `Annotated[list[X], operator.add]` | Many writers in one step: `evidence`, `gaps` |
| Merge messages by ID | `Annotated[list[AnyMessage], add_messages]` | Chat histories (not used here) |
| Replace despite a reducer | Return `Overwrite(value)` (`from langgraph.types import Overwrite`) | Clearing or resetting an appended list. Only one node may do it per step |

> **Common trap:** A key that several parallel nodes write, with no reducer. Verified on 1.2.24, five `Send` tasks writing a plain `ev: list[str]` fail with `InvalidUpdateError: At key 'ev': Can receive only one value per step. Use an Annotated key to handle multiple values.` The opposite mistake is quieter. With a reducer, the same write applied twice is applied twice. §3.2 and §5.2 show two ways that happens.

> **Production baseline:** Keep state JSON-shaped: strings, numbers, lists, dicts and `TypedDict`s. Module 3 found that Pydantic objects in checkpointed state log a deserialisation warning, and §7.1 turns on strict deserialisation, which only accepts known-safe types. It is also what makes a checkpoint readable when you debug it at 3 a.m.

### 2.3 Nodes and edges: static, conditional and `Command`

A node is a function from state to a partial update. Edges decide what runs next, and LangGraph gives you four ways to express that:

| Routing | Declared | Decides | Here |
| ------- | -------- | ------- | ---- |
| Static edge | `add_edge("a", "b")` | Always `b` after `a` | `explain` → `propose` |
| Conditional edge | `add_conditional_edges("a", fn, [targets])` | `fn(state)` returns a node name | Module 3's `verify` → `generate` or `END` |
| `Send` | A conditional edge that returns `[Send(node, arg), …]` | Run `node` once per `arg`, in parallel | `intake` → five `gather` tasks (§5.1) |
| `Command` | The node returns `Command(goto=..., update=...)` | The node updates state and routes in one step | `propose`, `approve` |

`Command` suits a node whose routing depends on what it just computed. `propose` either has nothing for a human to decide or has a proposal to approve:

```python
# incident_graph.py (excerpt): route and update in one return value
def propose(state: IncidentState) -> Command[Literal["approve", "report"]]:
    waiting = [json.loads(e["text"]) for e in state["evidence"]
               if e["kind"] == "changes" and "approval" in json.loads(e["text"])["status"]]
    if not waiting or state["priority"] == "P1":
        return Command(goto="report")                # nothing a human needs to decide
    proposal = {"incident": state["incident"], "from": state["priority"], "priority": "P1",
                "page": f"{state['team']} on-call", "request": f"emergency CAB approval for {waiting[0]['id']}",
                "summary": state["answer"]}
    return Command(goto="approve", update={"proposal": proposal})
```

The return annotation `Command[Literal["approve", "report"]]` is how the compiled graph knows the possible destinations. In the labs, `approve` and `escalate` live in their own file, `approval.py`, imported by `incident_graph.py`, so the human decision and the one write are one small unit you can review on its own. LangGraph uses it to draw the graph and to validate routes. The rule here is deliberately simple: escalate an open, non-P1 incident whose fix is waiting for approval. In your organisation the rule comes from the incident policy, not from the model.

> **Common trap:** Mixing `Command` with static edges from the same node. The Graph API docs warn that "`Command` adds dynamic edges. Static edges from the same node still run." A node with both `return Command(goto="report")` and `add_edge("propose", "approve")` runs both successors. Pick one routing style per node.

### 2.4 Cycles and their bounds

```mermaid
flowchart LR
    GR["grade"] --> GE["generate"]
    GE --> V{"verify<br/>citations OK?"}
    V -->|"problems, revisions < 1"| GE
    V -->|"clean, or budget spent"| OUT(["back to the parent"])

    style GR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style GE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style V fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style OUT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Graphs can loop, which chains cannot. Module 3's verify-and-revise loop is a cycle: `verify` sends the draft back to `generate` when a citation points at nothing. Every cycle needs a **budget in state**: `revisions` with `MAX_REVISIONS = 1` there, and `attempts` with `MAX_REQUERIES = 2` for the re-plan loop. The budget makes the loop end for a reason you chose, and the reason is visible in the checkpoint.

LangGraph's **recursion limit** is the backstop, not the design. It counts super-steps per run and raises `GraphRecursionError` when the count is exceeded. In 1.2.24 the default is 10,007 (overridable with `LANGGRAPH_DEFAULT_RECURSION_LIMIT`). That is far too many for a model loop, so set a tight limit per run: `{"recursion_limit": 25, "configurable": {"thread_id": ...}}`. Note that the limit is a top-level config key, not one under `configurable`. Verified: an unbounded two-node loop with `recursion_limit` 25 stops with "Recursion limit of 25 reached without hitting a stop condition."

> **Engineering takeaway:** A loop without a counter in state is a bill without a ceiling. Put the counter in state (so it is checkpointed and survives a resume), route on it, and keep the recursion limit as a safety net that should never fire in a passing test.

---

## 3. Durable execution: checkpointers, threads and resuming after failure

### 3.1 Checkpoints, threads and super-steps

```mermaid
sequenceDiagram
    participant C as investigate.py
    participant G as Graph runtime
    participant DB as PostgreSQL

    C->>G: astream(input, thread_id="eng-104:INC-2041")
    G->>DB: checkpoint (step -1, input)
    G->>G: super-step 0: intake
    G->>DB: checkpoint (step 0)
    G->>G: super-step 1: five gather tasks in parallel
    G-->>DB: each finished task's writes (pending writes)
    G->>DB: checkpoint (step 1)
    G->>G: super-steps 2–4: explain, propose, approve
    G->>DB: checkpoint + interrupt payload
    G-->>C: __interrupt__ (process may now exit)
```

A **checkpointer** saves a snapshot of the graph's state at every **super-step**. A super-step is one round in which every scheduled node runs, possibly in parallel. Snapshots are grouped into **threads**: one thread is one run of the workflow, addressed by `config["configurable"]["thread_id"]`. Within a super-step, each task's writes are stored as soon as that task finishes. These **pending writes** are why a crash halfway through a step does not lose the tasks that already completed (§3.4).

`graph.aget_state(config)` returns the latest **`StateSnapshot`**:

| Field | What it holds | How this module uses it |
| ----- | ------------- | ----------------------- |
| `values` | The state, with pending writes applied | Evidence count, the proposal |
| `next` | Node names that would run next; empty when finished | `('gather',)` after a crash, `('approve',)` while paused |
| `interrupts` | Pending `Interrupt` objects (`.value`, `.id`) | The proposal waiting for a decision |
| `tasks` | `PregelTask`s with `name`, `error`, `interrupts` and, for subgraphs, `state` | Which task failed or paused |
| `config` | `thread_id`, `checkpoint_ns`, `checkpoint_id` | Time travel (§6.2) |
| `metadata` | `source` (`input`, `loop`, `update`), `step`, `parents` | The history listing |
| `created_at`, `parent_config` | When, and the previous checkpoint | Auditing a run |

The thread ID is a design decision, not a detail:

| Choice | Effect |
| ------ | ------ |
| One thread per incident (`"eng-104:INC-2041"`) | Every command (`start`, `status`, `resume`, `approve`) addresses the same run |
| A participant or tenant prefix | Two people on a shared checkpoint database cannot collide on `INC-2041` |
| Under 255 characters | The Persistence docs' limit for `PostgresSaver` |
| A new ID for a new run | New input on an existing thread does **not** reset it (see the trap below) |

> **Common trap:** Re-running `start` on a finished thread. Verified: invoking the same input again on `eng-104:INC-2041` started the graph again on top of the old state. `evidence` grew from 14 to 28 through its reducer, and the run paused for a second approval. The Checkpointers docs say it plainly: "Reusing a thread ID alone does not mean that execution resumes", and new input "does not clear the thread." `investigate.py` refuses `start` when the thread already has state.

### 3.2 A Postgres checkpointer

The outline names PostgreSQL. It is also where the Module 3 knowledge base already runs, so the lab needs no new infrastructure:

```python
# checkpoints.py: the checkpointer every Module 4 script shares (Module 4 guide §3.2)
"""PostgreSQL when CHECKPOINT_DSN is set: the lab's container, the trainer's instance, production.
Without it, a SQLite file (outputs/checkpoints.sqlite) that also survives a restart, on one machine."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

SQLITE_PATH = Path(__file__).resolve().parent / "outputs" / "checkpoints.sqlite"


def backend() -> str:
    return "PostgreSQL (CHECKPOINT_DSN)" if os.environ.get("CHECKPOINT_DSN") else f"SQLite ({SQLITE_PATH.parent.name}/{SQLITE_PATH.name})"


@asynccontextmanager
async def open_checkpointer():
    """An AsyncPostgresSaver on CHECKPOINT_DSN, with its tables created or migrated."""
    if not os.environ.get("CHECKPOINT_DSN"):                 # offline fallback: the same API on a local file
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        SQLITE_PATH.parent.mkdir(exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(SQLITE_PATH)) as saver:
            await saver.setup()
            yield saver
        return
    async with AsyncPostgresSaver.from_conn_string(os.environ["CHECKPOINT_DSN"]) as saver:
        await saver.setup()                          # idempotent: creates and migrates the checkpoint tables
        yield saver
```

Without `CHECKPOINT_DSN`, the labs fall back to `AsyncSqliteSaver` on a local file: the same API, durable across restarts, on one machine only. On PostgreSQL, `setup()` creates four tables: `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` and `checkpoint_migrations`. It records the migrations it has applied, so calling it on every start is safe. One paused investigation wrote 11 checkpoint rows (including the `explain` subgraph's own namespace), 10 blobs and 37 writes.

| Saver | Package | Survives a restart | Use it for |
| ----- | ------- | ------------------ | ---------- |
| `InMemorySaver` | `langgraph-checkpoint` (installed with LangGraph) | ❌ | Unit tests, notebooks |
| `SqliteSaver` / `AsyncSqliteSaver` | `langgraph-checkpoint-sqlite` | ✅ on one machine | Local development |
| `PostgresSaver` / `AsyncPostgresSaver` | `langgraph-checkpoint-postgres` | ✅ shared | The lab and production; LangSmith uses it too |

> **Common trap:** Building your own psycopg connection for the saver and forgetting its two required settings. The package README is explicit. Without `autocommit=True`, `setup()` may not persist the tables. Without `row_factory=dict_row`, reads fail with `TypeError: tuple indices must be integers…`. `from_conn_string` sets both for you. Pools need them in `kwargs` (§7.1).

> **Enterprise reality:** On a shared lab or production database, the thread ID is the only thing separating two people's runs. Prefix it with the participant, tenant or service, and give the checkpoint tables their own database or schema with their own role. A checkpoint holds every piece of evidence the run gathered, so treat it with the same care as the source systems.

### 3.3 Durability modes

The `durability=` argument on `invoke`, `stream` and their async forms decides when checkpoints are written. Verified with a `SIGKILL` while the slow `logs` source was still running and the other four had finished:

| Mode | When it writes (Checkpointers docs) | After `kill -9` mid-gather | Use it for |
| ---- | ----------------------------------- | -------------------------- | ---------- |
| `"exit"` | Only when the run exits: success, error or interrupt | Nothing was saved. `resume` raised `EmptyInputError: Received no input for __start__` | Short runs you would simply retry |
| `"async"` (default) | Asynchronously, while the next step runs | Resumed; only `logs` re-ran. The docs warn of "a small risk" of losing the last checkpoint | Most interactive graphs |
| `"sync"` | Before the next step starts | Resumed; only `logs` re-ran | Workflows with side effects or long human waits: this one |

`investigate.py` passes `durability="sync"` by default; its `--durability` option lets Lab 02 repeat the kill with `exit`. The cost is one database round trip per super-step, which is negligible next to a model call. The benefit is that what the process reports is always already on disk.

### 3.4 Resuming after failure

```mermaid
flowchart LR
    R1["Run 1: four sources finish,<br/>writes stored as pending"] --> K["kill -9<br/>while logs sleeps"]
    K --> ST["status:<br/>next = ('gather',)<br/>evidence 13"]
    ST --> R2["Run 2: invoke(None)<br/>only logs runs"]
    R2 --> OK["explain → propose →<br/>⏸ approve"]

    style R1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style K fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style ST fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style R2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OK fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Resuming is an ordinary call with **no new input** on the same thread: `await graph.ainvoke(None, config)`, or `astream(None, config, …)`. The Checkpointers docs describe it as "Loads the latest checkpoint and retries unfinished work". The finished tasks' pending writes are applied, and only the tasks without writes run. In the verified run, `status` after the kill showed `next: ('gather',)` with 13 of the 14 evidence items already in `values`, and `resume` ran only `logs` before carrying on to the interrupt.

Resumption works at **node granularity**. A node that was halfway through when the process died starts again from its first line, and so does a node that retries (§3.5). Everything in this module follows from that one fact:

- Make each node's work safe to repeat (§3.6).
- Keep nodes small enough that repeating one is cheap.
- Put anything slow or expensive in its own node, so a crash elsewhere does not repeat it.

### 3.5 Retries, timeouts and failure as data

```mermaid
flowchart LR
    T["gather task<br/>(one source)"] --> A1{"attempt 1"}
    A1 -->|"ConnectionError"| A2{"attempt 2<br/>after a backoff"}
    A2 -->|"ConnectionError"| A3{"attempt 3<br/>after a longer backoff"}
    A3 -->|"fails again"| H["error_handler:<br/>record a gap"]
    A1 -->|"ok"| W["evidence written"]
    A2 -->|"ok"| W
    A3 -->|"ok"| W
    H --> GO["investigation<br/>carries on"]
    W --> GO

    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A1 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style A2 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style A3 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style W fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GO fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

A crash is one failure. A flaky backend is a more common one, and it should not need a human or a restart. LangGraph handles it per node:

```python
# incident_graph.py (excerpt): retries, a timeout and a fallback for each source
builder.add_node("gather", gather, retry_policy=RetryPolicy(max_attempts=3), timeout=60,
                 error_handler=source_unavailable)


def source_unavailable(task: dict, error: NodeError) -> IncidentState:
    """After the retries: record the gap and let the investigation carry on without that source."""
    return {"gaps": [f"{task['source']}: {type(error.error).__name__}: {error.error}"]}
```

| Setting | Defaults and behaviour (Fault tolerance docs) |
| ------- | --------------------------------------------- |
| `RetryPolicy` | `max_attempts=3` (including the first), `initial_interval=0.5` s, `backoff_factor=2.0`, `max_interval=128.0` s, `jitter=True`. The default `retry_on` retries `ConnectionError` and most other exceptions. It does not retry programming errors (`ValueError`, `TypeError`, `LookupError`, `RuntimeError`, …) or other `OSError`s, including Python's built-in `TimeoutError`. For `requests` and `httpx` HTTP errors it retries only on 5xx (`default_retry_on` in 1.2.24) |
| `timeout=` | Seconds, a `timedelta`, or a `TimeoutPolicy` (`run_timeout`, `idle_timeout`). **Async nodes only**: a sync node with a timeout is rejected at compile time. A timed-out attempt raises `NodeTimeoutError`, which is retryable by default |
| `error_handler=` | Runs after the retries are exhausted. It receives the state (for a `Send` task, the task's argument) and a `NodeError` with `.node` and `.error`, and returns an update or a `Command`. `interrupt()` is never routed to it |

Verified: with the `logs` collector raising `ConnectionError`, LangGraph made three attempts, about 0.8 s and 1.8 s apart. It then called `source_unavailable` with the task's argument. The other four sources' 13 evidence items were kept, and the run went on to the approval pause with `gaps: ['logs: ConnectionError: logs backend down']`. The report then says what it could not check.

> **Common trap:** Assuming every network failure is retried. A client library that raises Python's built-in `TimeoutError`, an `OSError`, is **not** retried by the default policy. Pass `retry_on=` with the exceptions your backends actually raise, and test the policy by making a collector fail.

> **Common trap:** An error handler that is typed loosely. The handler's `NodeError` parameter is injected **by its type annotation**. Verified on 1.2.24, `def on_error(state, error)` without `error: NodeError` fails with `TypeError: on_error() missing 1 required positional argument: 'error'`.

### 3.6 Side effects and idempotency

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

Checkpoints cover state, not the outside world. The Fault tolerance docs are blunt: side effects such as payments, emails and external writes "are outside that boundary". A node can run more than once: after a crash between the write and the checkpoint, on a retry, or when you replay history (§6.2). The answer is an **idempotency key** derived from durable state:

```python
# approval.py (excerpt): the one node that changes the outside world
def escalate(state: dict, config: RunnableConfig) -> dict:
    p = state["proposal"]
    key = f"{config['configurable']['thread_id']}:{p['priority']}"     # the same key on every re-run
    record = incidents.escalate_incident(key, p["incident"], p["priority"], p["page"], p["request"],
                                         approved_by=state["decision"]["by"])
    return {"escalation": record}
```

```python
# service_desk_agent/incidents.py: the incident record and the one write the workflow makes (Module 4 guide §3.6)
"""``escalate_incident`` is the first tool in the course that changes something, so it is
idempotent: a second call with the same key returns the first record instead of paging twice.
The store is a JSONL file under ``data/``; in production it is the ticketing API with an
idempotency key, or an upsert on a unique column.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .tools import _find_data_dir, _load


def get_ticket(incident: str) -> dict:
    """Return one incident ticket by ID, e.g. "INC-2041"."""
    for ticket in _load("tickets.json"):
        if ticket["id"] == incident:
            return ticket
    raise KeyError(f"No ticket {incident!r}")


def get_service(service: str) -> dict:
    """Return a service's catalogue entry: owner team, tier, latest deployment."""
    return _load("services.json")[service]


def escalate_incident(key: str, incident: str, priority: str, page: str, request: str, approved_by: str) -> dict:
    """Raise an incident's priority and page the on-call rota, once per idempotency key."""
    path = _find_data_dir() / "escalations.jsonl"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record["key"] == key:                       # already done: report it, don't repeat it
                return record | {"status": "exists"}
    record = {"key": key, "incident": incident, "priority": priority, "page": page, "request": request,
              "approved_by": approved_by, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record) + "\n")
    return record | {"status": "created"}
```

Verified: replaying the thread from the checkpoint before `escalate` re-ran the node and returned `status: exists`. No second record was written. The key comes from the thread ID and the approved priority, both of which are in the checkpoint. A key built from `uuid4()` or the current time would be different on every re-run and would protect nothing.

> **Production baseline:** Put the write in its own node, after the human decision, with a key the downstream system enforces: a ticketing API's idempotency header, or a unique constraint and `INSERT … ON CONFLICT DO NOTHING`. A check-then-write in your own code, like the lab's JSONL file, is a teaching stand-in. It is not safe under concurrency.

---

## 4. Human-in-the-loop with interrupts

### 4.1 `interrupt()` and `Command(resume=...)`

```mermaid
sequenceDiagram
    participant E as On-call engineer
    participant C as investigate.py
    participant G as Graph
    participant DB as PostgreSQL

    C->>G: start INC-2041
    G->>G: intake → gather → explain → propose
    G->>G: approve: interrupt(proposal)
    G->>DB: checkpoint + pending interrupt
    G-->>C: __interrupt__: escalate INC-2041 P2 → P1?
    Note over C,DB: process exits. Minutes or hours pass.
    E->>C: approve INC-2041
    C->>G: Command(resume={"action": "approve", "by": "eng-104"})
    G->>DB: load checkpoint
    G->>G: approve re-runs, and interrupt() returns the decision
    G->>G: escalate → report
    G->>DB: checkpoint (finished)
```

`interrupt(value)` stops the graph inside a node, saves the checkpoint and surfaces `value` to the caller. It needs a checkpointer and a thread ID. Later, `Command(resume=decision)` on the same thread runs that node again, and this time `interrupt()` returns `decision`:

```python
# approval.py (excerpt): pause for the on-call engineer before anything is paged
class Decision(Schema, total=False):
    action: Literal["approve", "edit", "reject"]
    by: str
    edits: dict                                      # e.g. {"priority": "P2"}
    reason: str


def approve(state: dict) -> Command[Literal["escalate", "report"]]:
    decision = interrupt(state["proposal"], response_schema=Decision)   # pauses here until Command(resume=...)
    if decision["action"] == "reject":
        return Command(goto="report", update={"decision": decision})
    proposal = state["proposal"] | decision.get("edits", {})
    return Command(goto="escalate", update={"decision": decision, "proposal": proposal})
```

`response_schema` (LangGraph 1.2.12 or later) describes and validates the reply. The schema travels with the interrupt as JSON Schema (`Interrupt.response_schema`), so a UI can render a form from it. Verified: a resume of `{"action": "maybe", …}` raised `pydantic.ValidationError` ("Input should be 'approve', 'edit' or 'reject'"), and the thread stayed paused. A corrected `Command(resume=...)` on the same thread then went through. With a `TypedDict` from `typing_extensions` the decision arrives as a plain dict, which keeps state JSON-shaped (§2.2).

The command-line side builds the resume value from the engineer's command:

```python
# investigate.py (excerpt): start, resume, or answer the pause
def command_input(args: argparse.Namespace):
    if args.command == "start":
        return {"incident": args.incident, "question": QUESTION}
    if args.command == "resume":
        return None                                  # no new input: continue from the last checkpoint
    decision = {"action": args.command, "by": args.user}
    if args.command == "edit":
        decision["edits"] = dict(item.split("=", 1) for item in args.set)
    if args.command == "reject":
        decision["reason"] = args.reason
    return Command(resume=decision)
```

> **Enterprise reality:** `by` is whatever the caller says. In production the resume call comes from an authenticated endpoint or chat action that sets `by` from the verified identity and checks that this person may approve a P1 for this service. Module 11 covers approval governance, and Module 9 the multi-agent approval gate.

### 4.2 Pause and inspect

While paused, the thread is just rows in PostgreSQL. No process is running, and anyone with the thread ID can look:

```text
$ python investigate.py status INC-2041
next: ('approve',)  ·  evidence: 14  ·  checkpoint: 2026-11-28T07:41:12.304637+00:00
waiting for a decision on: emergency CAB approval for CR-3318 (P1)
```

The pending interrupt appears in three places:

| Where | Shape |
| ----- | ----- |
| `aget_state(config).interrupts` | A tuple of `Interrupt(value=..., id=..., response_schema=...)` |
| `ainvoke(...)` result (default v1) | The `"__interrupt__"` key in the returned dict |
| `ainvoke(..., version="v2")` | A `GraphOutput` with `.value` (the state) and `.interrupts` (verified on 1.2.24) |

Inspecting is how the engineer decides. The proposal carries the `summary`, which is the Module 3 answer with its `[n]` citations. `values["relevant"]` holds the numbered evidence those citations point at, and `values["gaps"]` lists any source that could not be checked.

### 4.3 Edit state

```mermaid
flowchart TB
    P["Paused in approve<br/>proposal: page payments-platform on-call"] --> A["Edit through the reply<br/>Command(resume={action: edit, edits: {...}})"]
    P --> B["Edit the state, then ask again<br/>update_state(Command(update, goto='approve'),<br/>as_node='propose')"]
    P --> C["update_state(values) alone"]
    A --> OK1["approve merges the edits → escalate"]
    B --> OK2["approve re-runs → pauses<br/>with the edited proposal"]
    C --> BAD["next = ()<br/>the pause is gone"]

    style P fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OK1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OK2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style BAD fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

The outline asks for "pause, inspect, edit state, resume". There are two safe ways to edit, and one tempting way that breaks the run.

**Edit through the reply.** The engineer answers with changes, `approve` merges them, and the run continues. This is the LangGraph docs' "review and edit state" pattern, and it is `investigate.py edit INC-2041 --set page="payments-platform on-call; release manager"`.

**Edit the state, then ask again.** When someone other than the approver must change what is being approved, write the change as if the node before the pause had produced it, and route back to the pause:

```python
# edit_proposal.py: change what the engineer is asked to approve, then ask again (Module 4 guide §4.3)
from langgraph.types import Command


async def edit_proposal(graph, config: dict, **changes) -> dict:
    snapshot = await graph.aget_state(config)
    edited = snapshot.values["proposal"] | changes
    await graph.aupdate_state(config, Command(update={"proposal": edited}, goto="approve"), as_node="propose")
    return await graph.ainvoke(None, config)         # approve runs again and pauses on the edited proposal
```

Verified: after `edit_proposal(graph, config, page="payments-platform on-call; release manager")` the run paused again with the edited `page`, and approving it escalated with that page.

> **Common trap:** Calling `update_state(config, {"proposal": …})` on a thread that is paused in a `Command`-routed node. `update_state` writes a new checkpoint "as" a node (`as_node`), and the next step is computed from that node's **static** edges. `propose` and `approve` route with `Command`, so they have none. Verified with `as_node` left out, set to `"propose"` and set to `"approve"`: every time, `next` became `()`, the interrupt disappeared, and the following `Command(resume=...)` did nothing. Pass a `Command(goto=...)` as the update, as above, or edit through the reply. If it has already happened, time travel gets the pause back (§6.2).

### 4.4 Resume, and the rules of interrupts

Because the paused node **runs again from its first line** on resume, interrupts come with rules. The Interrupts docs list them, and each one has a reason you can now predict:

| Rule (Interrupts docs) | Why | In this module |
| ---------------------- | --- | -------------- |
| "Side effects called before interrupt must be idempotent" | Code before `interrupt()` runs again on resume | `approve` does nothing before its `interrupt()`; the write is in `escalate` |
| Don't wrap `interrupt()` in a bare `try/except` | `interrupt()` works by raising a special exception, and a bare `except` swallows the pause | No `try` around it |
| Keep the order of `interrupt()` calls fixed | Resume values are matched to calls "strictly index-based" | One interrupt per node |
| Pass JSON-serialisable values | The payload is checkpointed and sent to clients | `proposal` is a dict |
| "After a long interrupt, re-read external state … before the mutating side effect" | The world changes while you wait | See below |
| Validate in a loop of nodes, not a `while True` in one node | Each `interrupt()` in a node is matched by position | Invalid replies are rejected by `response_schema` |

The staleness rule matters here. If CAB approves CR-3318 while the escalation waits, the right action is no longer "request emergency CAB approval". A production `escalate` should re-check the change record's status, or the graph should route back through `gather` when the pause has lasted longer than the evidence's useful life. Module 3's live-evidence TTL (Module 3 §6.3) is the same idea.

To answer several pending interrupts at once, for example approvals raised in parallel branches, resume with a map from interrupt ID to value: `Command(resume={i.id: value for i in snapshot.interrupts})`.

### 4.5 Static breakpoints are for debugging

`compile(interrupt_before=["escalate"])`, or the same argument on `invoke`/`stream`, stops the graph before a node without the node asking. `interrupt_after` stops it after. Resume with `invoke(None, config)`. Use them to step through a graph while you debug it. The Interrupts docs say so directly: "Static interrupts are **not** recommended for human-in-the-loop workflows. Use the interrupt function instead." A breakpoint carries no payload, no schema and no decision. The node simply runs when you continue.

---

## 5. Sub-graphs and parallel fan-out with the Send API

### 5.1 Fan-out to five systems

```mermaid
flowchart LR
    I["intake"] --> F{"fan_out:<br/>one Send per source"}
    F --> K["gather<br/>knowledge base"]
    F --> C["gather<br/>change records"]
    F --> D["gather<br/>diagnostics"]
    F --> T["gather<br/>ticket history"]
    F --> L["gather<br/>pod logs (slow)"]
    K --> X["explain<br/>(runs once)"]
    C --> X
    D --> X
    T --> X
    L --> X

    style I fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style F fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style K fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

The outline's use case gathers evidence "from five systems in parallel". `Send(node, arg)` runs `node` once per `arg`, all in the same super-step, and each task receives its own argument rather than the whole state:

```python
# incident_graph.py (excerpt): one Send per system, one gather node for all of them
def fan_out(state: IncidentState) -> list[Send]:
    task = {key: state[key] for key in ("incident", "question", "service", "deployment")}
    return [Send("gather", task | {"source": source}) for source in SOURCES]


async def _changes(task: dict) -> list[Evidence]:
    now = rag_tools.lab_now()
    since = (now - timedelta(days=1)).replace(hour=18, minute=0)      # "last night"; no service filter
    found = await rag_tools.search_changes(since.isoformat(), now.isoformat())
    return [Evidence(kind="changes", ref=c["id"], text=json.dumps(c), as_of=c["started_at"])
            for c in found["changes"]]


async def _logs(task: dict) -> list[Evidence]:
    await asyncio.sleep(float(os.environ.get("LOGS_DELAY_S", "0")))    # the slow system; the lab sets 20 s
    lines = ops_tools.fetch_pod_logs(task["deployment"])["lines"]
    errors = [line for line in lines if " WARN " in line or " ERROR " in line][-6:]
    return [_live(f'fetch_pod_logs("{task["deployment"]}")', " | ".join(errors))]


COLLECTORS = {"knowledge": _knowledge, "changes": _changes, "diagnostics": _diagnostics,
              "tickets": _tickets, "logs": _logs}


async def gather(task: dict) -> IncidentState:
    items = await COLLECTORS[task["source"]](task)
    get_stream_writer()({"source": task["source"], "items": len(items)})     # progress, for stream_mode="custom"
    return {"evidence": items}
```

| Source | Backend (from earlier modules) | Evidence kind | Items in the use case |
| ------ | ------------------------------ | ------------- | --------------------- |
| knowledge | `rag_tools.search_knowledge` over the pgvector KB (Module 3 §3) | `knowledge` | 5: KB-0207, runbook probe and rollout sections, … |
| changes | `rag_tools.search_changes`, last night, no service filter (Module 3 §3.3) | `changes` | 3: CR-3309, DEP-8812, CR-3318 |
| diagnostics | `tools.run_diagnostic`: `pipeline` and `dependencies` (Module 1) | `live` | 2 |
| tickets | `tools.search_tickets`, 30 days (Module 1) | `tickets` | 3: INC-2041, INC-2017, INC-1964 |
| logs | `ops_tools.fetch_pod_logs`, warnings and errors only (Module 2) | `live` | 1 |

Live readings (`_live`) are stamped with the lab clock, so Module 3's five-minute TTL treats them as fresh. The changes window deliberately has no service filter: the decoy CR-3309 is on `postgres-payments`, and Module 3 §3.3 showed that filtering by `payments-api` hides it.

`gather` has a single edge to `explain`. All five tasks run in the same super-step, so `explain` runs once, after the slowest one. Verified: the stream shows five `gather` updates, then one `explain`. Module 3 hit the opposite trap: `add_edge([...], node)` with a list of sources is a join barrier that waits for every named node, even ones that did not run this time (Module 3 §6.3).

> **Engineering takeaway:** Parallelism belongs to the graph, not the node. `asyncio.gather` inside one node would also run the five calls concurrently. But a crash would then lose all five, a retry would repeat all five, and none of them could have its own timeout or gap. One `Send` task per system makes each system a separate unit of durability.

### 5.2 Module 3 as a subgraph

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

Module 3's grade → generate → verify loop already works and is already tested, so reuse it unchanged as a **subgraph**. A compiled graph can be a node. When its state shares key names with the parent (`question`, `evidence`, `relevant`, `answer`), the parent passes those keys in and takes the subgraph's output back:

```python
# incident_graph.py (excerpt): Module 3's nodes, unchanged, as one node of this graph
class Explained(TypedDict):
    relevant: list[Evidence]
    answer: str


explain_builder = StateGraph(RagState, output_schema=Explained)     # return only these two keys
explain_builder.add_node("grade", rag_graph.grade)
explain_builder.add_node("generate", rag_graph.generate)
explain_builder.add_node("verify", rag_graph.verify)
explain_builder.add_edge(START, "grade")
explain_builder.add_edge("grade", "generate")
explain_builder.add_edge("generate", "verify")
explain_builder.add_conditional_edges("verify", rag_graph.after_verify, ["generate", END])
explain = explain_builder.compile()                 # no checkpointer: it inherits the parent's
```

> **Common trap:** A shared key with a reducer and no output schema. Without `output_schema=Explained`, the subgraph returns its whole state, including the full `evidence` list. The parent's `operator.add` reducer then appends it to the evidence that is already there. Verified: `evidence` went from 14 to 28 after `explain`, and every citation number after the first fourteen pointed at a duplicate. Narrow the subgraph's output to the keys it actually produces.

When the schemas do **not** share keys, call the subgraph from a node function instead. The function maps parent state to subgraph input and the subgraph's result back to a parent update, for example `result = await explain.ainvoke({...})` and then `return {"answer": result["answer"]}`. The Subgraphs docs describe both styles. The node-function style also lets you call several different subgraphs from one node.

### 5.3 Subgraph persistence and namespaces

| `explain_builder.compile(checkpointer=…)` | Behaviour (Subgraphs docs) | Use it when |
| ----------------------------------------- | -------------------------- | ----------- |
| `None` (default) | Each call starts fresh and inherits the parent's checkpointer, so interrupts and durable execution work within the call | A step that runs once per parent run: this module |
| `True` | State accumulates across calls on the same thread | A subgraph with its own memory, such as a per-thread specialist |
| `False` | No checkpointing: it runs like a plain function | Pure computation, with no interrupts inside |

Inheriting the checkpointer gives the subgraph its own **checkpoint namespace**. In the stream, `subgraphs=True` labels its events with a namespace such as `('explain:99cbe9a3-…',)`. `aget_state(config, subgraphs=True)` exposes the subgraph's state through `.tasks[0].state` while it is paused. With the default setting, time travel treats the whole subgraph call as one parent step. Compile it with `checkpointer=True` if you need to replay between its nodes.

---

## 6. Streaming, time-travel debugging, and LangGraph vs ADK

### 6.1 Streaming

A durable run can take minutes. Streaming tells the person watching what has happened so far, without waiting for the end:

```python
# investigate.py (excerpt): run or resume, streaming progress and stopping at the pause
async def main(args: argparse.Namespace) -> None:
    config = {"configurable": {"thread_id": f"{args.user}:{args.incident}"}}   # one thread per incident
    async with open_checkpointer() as saver:
        graph = builder.compile(checkpointer=saver)
        snapshot = await graph.aget_state(config)
        if args.command == "status":
            print(f"next: {snapshot.next or 'finished'}  ·  evidence: {len(snapshot.values.get('evidence', []))}"
                  f"  ·  checkpoint: {snapshot.created_at}")
            for item in snapshot.interrupts:
                print(f"waiting for a decision on: {item.value['request']} ({item.value['priority']})")
            return
        if args.command == "start" and snapshot.values:
            raise SystemExit(f"{args.incident} already has a thread: use status, resume or a decision.")
        if args.command in ("approve", "edit", "reject") and not snapshot.interrupts:
            raise SystemExit(f"{args.incident} is not waiting for a decision (next: {snapshot.next or 'finished'}).")
        async for mode, chunk in graph.astream(command_input(args), config, durability=args.durability,
                                               stream_mode=["updates", "custom"]):
            if mode == "custom":
                print(f"  gathered {chunk['source']:<12} {chunk['items']} items")
            elif "__interrupt__" in chunk:
                p = chunk["__interrupt__"][0].value
                print(f"PAUSED: escalate {p['incident']} {p['from']} -> {p['priority']}, page {p['page']}, "
                      f"request {p['request']}?")
            elif "gather" not in chunk:                  # five gather updates: the custom events cover them
                print("  done:", ", ".join(chunk))
        final = await graph.aget_state(config)
        if not final.next:
            print("\n" + final.values["report"])
```

| `stream_mode` | Emits (Streaming docs) | Here |
| ------------- | ---------------------- | ---- |
| `values` | The full state after each step | Debugging small graphs |
| `updates` | Each node's update, one event per node | Progress, and the `__interrupt__` event |
| `custom` | Whatever nodes send through `get_stream_writer()` | "gathered knowledge 5 items" |
| `messages` | `(token, metadata)` pairs from model calls | Token streaming of the explanation on Gemini (the offline stand-in emits none) |
| `checkpoints` | A `get_state()`-shaped event per checkpoint (needs a checkpointer) | Live audit feeds |
| `tasks` | Task start and finish, with results and errors (needs a checkpointer) | Spotting a slow or failing source |
| `debug` | Checkpoints and tasks, with extra metadata | Deep debugging |

With several modes you get `(mode, chunk)` tuples. Add `subgraphs=True` and each event also carries a namespace: `(ns, mode, chunk)`, where `()` is the parent and `('explain:<task id>',)` is the subgraph. `version="v2"` (LangGraph 1.1 or later) replaces those tuple shapes with one dict for every combination, `{"type": mode, "ns": (...), "data": ...}`, and `values` parts carry an `interrupts` field. Verified on 1.2.24: the v2 stream of this graph ended with a `values` part whose `interrupts` held the pending proposal. Prefer v2 for new UI code, because one shape is easier to route than three.

> **Common trap:** Losing progress lines when output is piped. Python block-buffers `stdout` when it is not a terminal. In the verified kill test, the progress printed before `kill -9` never reached the log file, although the checkpoints did. Trust `status` (the database), not the console, for what happened. Use `print(..., flush=True)` or `PYTHONUNBUFFERED=1` when you pipe.

### 6.2 Time-travel debugging

```mermaid
flowchart LR
    C3["step 3<br/>next: propose"] --> C4["step 4<br/>next: approve<br/>(paused)"]
    C4 --> C5["step 5<br/>next: escalate"]
    C5 --> C6["step 6 · report"]
    C4 -.->|"replay: invoke(None, step-4 config)"| R4["new step 5<br/>⏸ paused again"]
    C3 -.->|"fork: update_state(step-3 config,<br/>{priority: P1})"| F4["propose → report<br/>no escalation"]

    style C3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C4 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C5 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C6 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R4 fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style F4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Every checkpoint stays in the thread's history, so you can go back. **Replay** re-runs the graph from a past checkpoint: nodes before it are not re-executed, and nodes after it run again, "including any LLM calls, API requests, and interrupts" (Time-travel docs). **Fork** writes a changed state at a past checkpoint with `update_state`. That creates a new branch and leaves the original history intact. Then you run from the branch.

```python
# timetravel.py: list an investigation's checkpoints, then re-run it from before a node (Module 4 guide §6.2)
"""Usage:  python timetravel.py INC-2041                  # the history, oldest first
          python timetravel.py INC-2041 --from approve     # re-run from just before approve
"""
import argparse
import asyncio

import rag_eval

rag_eval.setup_cli()

from checkpoints import open_checkpointer  # noqa: E402
from incident_graph import builder  # noqa: E402


async def main(args: argparse.Namespace) -> None:
    config = {"configurable": {"thread_id": f"{args.user}:{args.incident}"}}
    async with open_checkpointer() as saver:
        graph = builder.compile(checkpointer=saver)
        history = [snapshot async for snapshot in graph.aget_state_history(config)]   # newest first
        if not args.from_node:
            for s in reversed(history):
                print(f"step {s.metadata['step']:>2}  {s.metadata['source']:<6} next={s.next}  "
                      f"{s.config['configurable']['checkpoint_id'][-8:]}")
            return
        before = next(s for s in history if s.next == (args.from_node,))      # the latest such checkpoint
        result = await graph.ainvoke(None, before.config)       # nodes from here on run again
        print("re-ran from", before.config["configurable"]["checkpoint_id"][-8:], "->",
              "paused again" if "__interrupt__" in result else result.get("report", "").splitlines()[-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("incident")
    parser.add_argument("--from", dest="from_node")
    parser.add_argument("--user", default="eng-104")
    asyncio.run(main(parser.parse_args()))
```

Representative output for an approved investigation:

```text
$ python timetravel.py INC-2041
step -1  input  next=('__start__',)  1c43af16
step  0  loop   next=('intake',)  f3e1954a
step  1  loop   next=('gather', 'gather', 'gather', 'gather', 'gather')  19b93d5d
step  2  loop   next=('explain',)  ee20a5e0
step  3  loop   next=('propose',)  ac7a6727
step  4  loop   next=('approve',)  1cfa21e6
step  5  loop   next=('escalate',)  ff95f759
step  6  loop   next=('report',)  459d99c1
step  7  loop   next=()  d49d6e40
$ python timetravel.py INC-2041 --from approve
re-ran from 1cfa21e6 -> paused again
$ python timetravel.py INC-2041 --from escalate
re-ran from ff95f759 -> Escalated INC-2041 to P1 (exists): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.
```

Verified uses:

- **Revisit a decision.** Replay from before `approve`. The interrupt fires again, and the thread's head is now the new paused checkpoint. A `reject` sent to the thread then produced "Escalation declined by eng-104: CAB already convened."
- **Ask "what if".** Fork the checkpoint before `propose` with `{"priority": "P1"}`. `propose` then routed straight to `report`, with no interrupt and no escalation.
- **Prove idempotency.** Replaying from before `escalate` re-ran it and returned `exists` (§3.6).

> **Common trap:** Resuming an old checkpoint directly. Sending `Command(resume=...)` with the config of a checkpoint that was **already answered** does not ask the question again: that checkpoint still holds the earlier answer. Verified: a `reject` sent with the original `before approve` config produced "Escalated INC-2041 to P1 (exists)", because the stored `approve` answer was reused. Replay first (`invoke(None, before.config)`), then resume the thread's head, without a `checkpoint_id`.

> **Engineering takeaway:** Time travel is a debugging tool, and it is also an operations hazard. A replay re-executes model calls and side effects. In production, restrict who can replay, and make sure every write is idempotent before anyone needs to.

### 6.3 The same pause in ADK

```mermaid
flowchart LR
    ST(["START"]) --> PR["propose<br/>function node"]
    PR --> AP["approve<br/>yield RequestInput"]
    AP -->|"reply = approve's output"| ES["escalate<br/>function node"]
    DBS[("DatabaseSessionService<br/>events")] -.- AP

    style ST fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style PR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AP fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style ES fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style DBS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

ADK 2.x graph workflows (Module 1 §5.2) have their own human-input step. A function node yields `RequestInput`, the run pauses on a long-running `adk_request_input` function call, and the reply becomes the node's output:

```python
# adk_escalation.py: the same pause-before-escalation step as an ADK 2.x Workflow (Module 4 guide §6.3)
from typing import Literal

from google.adk import Context, Workflow
from google.adk.apps.app import App, ResumabilityConfig
from google.adk.events import RequestInput
from pydantic import BaseModel

from service_desk_agent import incidents


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    by: str


def propose(ctx: Context, node_input) -> dict:
    ticket = incidents.get_ticket("INC-2041")
    return {"incident": ticket["id"], "from": ticket["priority"], "priority": "P1",
            "page": "payments-platform on-call", "request": "emergency CAB approval for CR-3318"}


def approve(ctx: Context, node_input: dict):
    ctx.state["proposal"] = node_input
    yield RequestInput(message=f"Escalate {node_input['incident']} to {node_input['priority']}?",
                       payload=node_input, response_schema=Decision)     # the reply goes to the next node


def escalate(ctx: Context, node_input: dict) -> dict:
    if node_input["action"] == "reject":
        return {"status": "declined", "by": node_input["by"]}
    p = ctx.state["proposal"]
    return incidents.escalate_incident(f"adk:{ctx.session.id}:{p['priority']}", p["incident"], p["priority"],
                                       p["page"], p["request"], approved_by=node_input["by"])


workflow = Workflow(name="escalation", edges=[("START", propose, approve, escalate)])
app = App(name="escalation", root_agent=workflow, resumability_config=ResumabilityConfig(is_resumable=True))
```

The reply is a `function_response` whose `id` is the pending call's ID, sent in a later run, possibly from a new process:

```python
# resume_adk.py (excerpt): answer the pause from a new process
SESSIONS = DatabaseSessionService(db_url="sqlite+aiosqlite:///./adk_sessions.db")   # survives restarts


async def answer_pause(runner: Runner, decision: dict) -> types.Content:
    session = await runner.session_service.get_session(app_name="escalation", user_id="eng-104", session_id="INC-2041")
    ask = next(c for e in reversed(session.events) for c in e.get_function_calls() if c.name == "adk_request_input")
    return types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        id=ask.id, name="adk_request_input", response=decision))])            # the id is the interrupt id
```

What the offline runs on ADK 2.15.1 showed:

| Check | Result |
| ----- | ------ |
| First run | `propose` ran, then `approve` paused with an `adk_request_input` call listed in `long_running_tool_ids` |
| Reply from a new process (`DatabaseSessionService`, SQLite) | `approve` output the decision, then `escalate` wrote the record |
| Did `propose` run again on resume? | No. Its output was replayed from the session's events, and its body was not executed |
| Without `ResumabilityConfig` | The pause and reply still worked. Per the Resume docs, the config is for resuming an invocation that **stopped midway**, with at-least-once tool execution. That path was not tested here |

ADK's other human-in-the-loop path belongs to `LlmAgent`s: `FunctionTool(fn, require_confirmation=True)`, or a callable that decides per call, makes the model's tool call wait for an `adk_request_confirmation` reply. Module 9 uses ADK approval gates for the multi-agent incident team.

### 6.4 LangGraph vs ADK for a given workflow

| Question | LangGraph | ADK 2.x |
| -------- | --------- | ------- |
| Where does durable state live? | A checkpointer you choose: a snapshot per super-step, plus pending writes | The session service's event log (`DatabaseSessionService`, `VertexAiSessionService`) |
| What resumes after a crash? | `invoke(None, config)` re-runs unfinished tasks and keeps finished ones | `ResumabilityConfig` plus `invocation_id`, at-least-once tools (per the docs; not tested here) |
| Human input | `interrupt(value, response_schema=…)` anywhere in a node; resume with `Command(resume=…)` | `RequestInput` from a graph node; `require_confirmation` on an agent's tools |
| Editing a paused run | `update_state`, with its routing rules (§4.3) | Send a different reply. The Resume docs say "Do not modify a stopped agent workflow before resuming it" |
| Time travel | Replay and fork any checkpoint | `Runner.rewind_async(…, rewind_before_invocation_id=…)` rewinds a session to before a whole invocation (2.15.1 API; not tested here). There is no step-level replay or fork |
| Parallel fan-out | `Send`, with per-task retries, timeouts and error handlers | Parallel edges into a `JoinNode` (Module 1 §5.2) |
| Fits best | Explicit, long-running, step-auditable processes with replay | Agent-centred apps already on ADK's runner, sessions, memory and Agent Engine |

For **this** workflow, LangGraph wins. The steps are fixed, the run waits hours for a human, and replaying a past run is a real operational need. ADK wins when the conversation is the product and pauses are occasional, such as Module 3's service desk agent with a confirmation on a risky tool. The two also compose. Module 8 calls a LangGraph specialist from ADK through A2A.

---

## 7. Stretch: a production Postgres checkpointer and serving the graph

### 7.1 A production Postgres checkpointer

```mermaid
flowchart TB
    subgraph APP["Service process (one per replica)"]
        GR["compiled graph"] --> SV["AsyncPostgresSaver<br/>(one per process)"]
        SV --> PL["AsyncConnectionPool<br/>min 2 · max 10"]
    end
    PL --> PG[("PostgreSQL<br/>checkpoint tables")]
    MIG["migration job:<br/>saver.setup()"] --> PG
    RET["retention job:<br/>aprune / adelete_thread"] --> PG

    style APP fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style GR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PL fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style PG fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style MIG fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RET fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

`from_conn_string` opens one connection, which is right for a CLI and wrong for a service that handles many threads at once. A service shares one saver over a pool:

```python
# prod_checkpointer.py: a pooled Postgres checkpointer for a long-running service (Module 4 guide §7.1)
import os

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


async def open_pool() -> AsyncConnectionPool:
    pool = AsyncConnectionPool(
        os.environ["CHECKPOINT_DSN"], min_size=2, max_size=10, open=False,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0})
    await pool.open()
    return pool


async def make_checkpointer(pool: AsyncConnectionPool) -> AsyncPostgresSaver:
    saver = AsyncPostgresSaver(pool)                 # one saver, shared by every request in the process
    await saver.setup()                              # run once per deployment, e.g. in a migration job
    return saver
```

Verified: three investigations ran concurrently through one pooled saver, then `adelete_thread` removed one of them completely.

| Concern | What to do | Why |
| ------- | ---------- | ---- |
| Connection settings | `autocommit=True` and `row_factory=dict_row` on every pooled connection | The README's two requirements (§3.2) |
| Poolers in front of Postgres | `prepare_threshold=0` prepares a query on its first use. With a transaction-mode pooler such as PgBouncer, check its prepared-statement support, or set `prepare_threshold=None` to turn prepared statements off | The psycopg docs: a pooling middleware "is not compatible with prepared statements" unless it says otherwise |
| Schema changes | Run `setup()` from a migration job, not from every replica at start-up | Upgrades apply migrations once, under your change process |
| Deserialisation safety | Set `LANGGRAPH_STRICT_MSGPACK=true` (or pass `allowed_msgpack_modules`) | The README: this restricts checkpoint deserialisation "to known-safe types", so a compromised database cannot run code. Verified: the full flow, pause and resume ran with it set |
| Encryption at rest | `serde=EncryptedSerializer.from_pycryptodome_aes()`, with the key in `LANGGRAPH_AES_KEY` from Secret Manager | Checkpoints hold every piece of evidence (§3.2) |
| Retention | `aprune(thread_ids, strategy="keep_latest")` or `"delete"`, and `adelete_thread(id)` | No built-in TTL. Verified: `keep_latest` cut a finished thread from 9 checkpoints to 1 and kept its report |
| Sizing | Checkpoints grow with steps × state size. A paused investigation was 11 checkpoint rows, 10 blobs and 37 writes | Measure your graph, then set retention from the numbers |
| Availability | A managed, backed-up PostgreSQL with point-in-time recovery | The checkpoint database is now on the incident path |

> **Production baseline:** Pool, strict deserialisation, encryption, a migration job and a retention job, all from day one. A checkpoint table that grows without limit and holds unencrypted incident evidence is a slow-moving incident of its own.

### 7.2 Serving the graph: from LangGraph Platform to LangSmith Agent Server

```mermaid
flowchart LR
    CODE["server_graph.py<br/>graph = builder.compile()"] --> CFG["langgraph.json<br/>graphs → module:graph"]
    CFG --> DEV["langgraph dev<br/>in-memory, :2024"]
    CFG --> PROD["Agent Server<br/>PostgreSQL + Redis"]
    PROD --> API["threads · runs ·<br/>human review · cron"]

    style CODE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CFG fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style DEV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PROD fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style API fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

> **Outline vs current API:** The outline's "LangGraph Platform" is documented today as **LangSmith Agent Server**: "a workflow orchestration runtime for agent workloads" with "built-in persistence and a task queue". The CLI is still the **LangGraph CLI** (`langgraph-cli`). The "Deploy agents" docs list four options: Cloud (managed by LangChain, Plus plan or above), Hybrid, Self-hosted (Enterprise), and a Standalone server that you run with Docker, Compose or Kubernetes, bringing your own PostgreSQL, Redis and a LangSmith licence.

Agent Server gives you what this module built by hand: threads, runs, a task queue, pausing for human review, and persistence. The one rule that changes your code is that the server "automatically injects the checkpointer and memory store configured for that deployment at runtime". The docs then say, in bold: "**Do not configure these in your graph code**". So the module the server loads compiles the same builder with no checkpointer:

```python
# server_graph.py: the graph Agent Server loads; the server injects its own checkpointer (Module 4 guide §7.2)
from incident_graph import builder

graph = builder.compile()                            # no checkpointer here: the deployment supplies it
```

```json
{
  "dependencies": ["."],
  "graphs": {"incident_investigation": "./server_graph.py:graph"},
  "env": ".env"
}
```

| Command | What it does (LangGraph CLI docs) |
| ------- | --------------------------------- |
| `pip install -U "langgraph-cli[inmem]"`, then `langgraph dev` | A local in-memory Agent Server at `http://127.0.0.1:2024`, with Studio. No Docker. "For production use, deploy Agent Server with access to a persistent storage backend" |
| `langgraph build -t <image>` | Builds a Docker image of your Agent Server |
| `langgraph up` | Runs it locally in Docker (needs a LangSmith API key, and a licence for production) |

Agent Server was not run for this guide. The `langgraph.json` above uses the keys the CLI docs show (`dependencies`, `graphs`, `env`).

> **Enterprise reality:** Agent Server is a LangChain product with its own licensing and data path. On Google Cloud you have two other routes. One is to self-host the graph on Cloud Run behind your own API, with the §7.1 checkpointer on a managed PostgreSQL. The other is to keep the human-facing agent in ADK on Agent Engine and call the graph as a service. Module 13 deploys the Solution Build and compares the targets.

---

## 8. Hands-on lab: a durable incident investigation

> **Runtime companion:** [`labs/module-04/`](../labs/module-04/README.md) holds two labs that run this section's steps, on PostgreSQL or, without `CHECKPOINT_DSN`, on a local SQLite file:
>
> | Lab | Level | Time | Covers |
> | --- | ----- | ---- | ------ |
> | [01 Build the durable investigation graph](../labs/module-04/lab-01-build-the-graph.md) | Intermediate | 40 min | H1, Steps 1–2 |
> | [02 Pause, crash and resume](../labs/module-04/lab-02-pause-crash-resume.md) | Intermediate → Advanced | 45 min | Steps 3–5, H3 |

| ID | Outline hands-on (verbatim) | Suggested minutes | Section |
| -- | --------------------------- | ----------------- | ------- |
| H1 | Use case: a major-incident investigation gathers evidence from five systems in parallel, pauses for the on-call engineer, survives a restart and resumes where it stopped | 10 | §8.1 |
| H2 | Lab: rebuild the M03 flow as a LangGraph graph with a Postgres checkpointer, parallel evidence gathering and an interrupt before escalation; kill the process mid-run and resume | 70 | §8.2 |
| H3 | Solution Build: durable incident-investigation workflow; checkpointed state with human interrupt | 5 | §8.3 |

```mermaid
flowchart LR
    H1["H1 Use case<br/>trainer demo"] --> S1["Step 1<br/>graph + Postgres<br/>checkpointer"]
    S1 --> S2["Step 2<br/>five sources<br/>with Send"]
    S2 --> S3["Step 3<br/>interrupt before<br/>escalation"]
    S3 --> S4["Step 4<br/>kill -9 and<br/>resume"]
    S4 --> S5["Step 5<br/>time travel"]
    S5 --> H3["H3 Commit +<br/>WORKFLOW.md"]

    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S1 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style S2 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style S3 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style S4 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style S5 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Layout:

```text
labs/module-04/
├── README.md · lab-0N-*.md        # module guide and lab guides
├── service_desk_agent/            # the Module 3 solution package + incidents.py (§3.6)
├── data/                          # Module 3 fixtures + logs/DEP-8812.log (Module 2); escalations.jsonl is written here
├── rag_graph.py · rag_eval.py     # from Module 3, unchanged
├── incident_graph.py              # the durable workflow (§2–§5); Lab 01 completes the reducer and fan_out
├── approval.py                    # approve (the interrupt) and escalate (the one write); Lab 02 completes both
├── checkpoints.py                 # open_checkpointer: PostgreSQL, or a SQLite fallback (§3.2)
├── investigate.py                 # start, status, resume, approve, edit, reject; --durability (§4, §6.1)
├── edit_proposal.py · timetravel.py   # §4.3, §6.2
├── adk_escalation.py · resume_adk.py  # §6.3, trainer demo
├── prod_checkpointer.py · server_graph.py · langgraph.json   # §7, stretch
├── workflow_lab.py                # notebook helpers: run, cli, start_and_kill, reset
├── notebooks/ · solutions/ · templates/WORKFLOW-template.md
└── outputs/                       # git-ignored
```

Add these packages to the course environment, and one setting to the repo-root `.env` (Module 3 §8 has the rest):

```text
# labs/setup/requirements.txt
langgraph-checkpoint-postgres==3.2.1   # AsyncPostgresSaver; installs psycopg-pool
langgraph-checkpoint-sqlite==3.1.3     # AsyncSqliteSaver: the offline fallback when CHECKPOINT_DSN is empty
sqlalchemy[asyncio]==2.1.9             # optional, §6.3 only: ADK's DatabaseSessionService (the google-adk[db] extra)
```

```ini
CHECKPOINT_DSN=postgresql://postgres:lab@127.0.0.1:5432/opskb   # the Module 3 container, or the trainer's instance
```

The checkpoint tables can live in the Module 3 knowledge-base database; their names do not clash with it. On the trainer's shared instance, keep the participant prefix in the thread ID (§3.1).

### 8.1 The use case (H1)

The trainer runs the investigation with `LOGS_DELAY_S=20`, so the pod-log source is still running when the other four finish, and kills it from a second terminal. Representative console output from the offline runs:

```text
$ LOGS_DELAY_S=20 python investigate.py start INC-2041
  done: intake
  gathered knowledge    5 items
  gathered changes      3 items
  gathered diagnostics  2 items
  gathered tickets      3 items
# (second terminal) kill -9 <pid>
$ python investigate.py status INC-2041
next: ('gather',)  ·  evidence: 13  ·  checkpoint: 2026-11-28T07:41:04.481959+00:00
$ python investigate.py resume INC-2041
  gathered logs         1 items
  done: explain
  done: propose
PAUSED: escalate INC-2041 P2 -> P1, page payments-platform on-call, request emergency CAB approval for CR-3318?
$ python investigate.py approve INC-2041
  done: approve
  done: escalate
  done: report

Very likely yes: DEP-8812 (payments-api release (cache warm-up, ledger schema migration)) started at 00:40, and rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container start-up takes 41 s [6][9]. CR-3309, the postgres-payments replica patch (minor version), finished at 22:35, before DEP-8812 started [5], and every dependency is within SLO at the time of the check [10]. CR-3318 (payments-api: add a startupProbe and raise the readiness timeout (fix for INC-2041)) is waiting for CAB approval, so it is not live [7]; it matches the fix in KB-0207 [1]. Next step: get CR-3318 approved; my tools are read-only, so I cannot change the deployment (POL-004).
Escalated INC-2041 to P1 (created): paged payments-platform on-call, requested emergency CAB approval for CR-3318, approved by eng-104.
```

Ask the room the three questions the run answers: where was the state while the process was dead, which source ran twice, and what stops the second `approve` from paging again. The answers are PostgreSQL, none, and the guard plus the idempotency key.

### 8.2 The lab (H2)

**Step 1: the graph and its checkpointer** (15 min; Lab 01 Parts 2–3). Start from Module 3's `rag_graph.py` and the `builder` in §2.1. Add `checkpoints.py` (§3.2), then run `start` and `status`. Open `psql` and count the rows in `checkpoints` for your thread. Then run `start` a second time and read the guard's message (the trap in §3.1).

**Step 2: five sources in parallel** (15 min; Lab 01 Parts 4–5). Add `fan_out`, `gather` and the collectors (§5.1), then the `explain` subgraph (§5.2). Remove `output_schema=Explained`, run again, and count the evidence: 28, not 14. Put the output schema back. Make one collector raise `ConnectionError` and watch the retries, then the gap in the report (§3.5).

**Step 3: the interrupt before escalation** (15 min; Lab 02 Parts 1–3). Add `propose`, `approve` and the idempotent `escalate` (§2.3, §4.1, §3.6). Try a decision the schema rejects, then `edit`, `reject` and `approve`. Then call `update_state` with plain values on a paused thread and watch `next` become `()` (§4.3), and recover with `edit_proposal`.

**Step 4: kill the process mid-run and resume** (15 min; Lab 02 Part 4). Set `LOGS_DELAY_S=20`, `start`, and `kill -9` the process while it waits on the logs. Check `status`, then `resume`. Confirm that only `logs` ran again, from the progress lines or by counting calls. Repeat with `--durability exit` and read the `EmptyInputError` (§3.3).

**Step 5: time travel** (10 min; Lab 02 Part 5). List the history, replay from before `approve`, and decide differently. Replay from before `escalate` and confirm `exists` (§6.2).

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| `status` shows `next: ('gather',)` and 13 items after the kill | Super-steps and pending writes | §3.1, §3.4 |
| Only `logs` runs on resume | Resume at node granularity | §3.4 |
| `durability="exit"` cannot resume | Durability modes | §3.3 |
| A second `start` would double the evidence | Threads are not reset by new input | §3.1 |
| Evidence doubles without an output schema | Subgraph output and reducers | §5.2 |
| A failing source becomes a gap, not a crash | Retry policy and error handler | §3.5 |
| `ValidationError` on a bad decision | `interrupt(..., response_schema=...)` | §4.1 |
| `update_state` cancels the pause | `as_node` and static edges | §4.3 |
| Replaying `escalate` returns `exists` | Idempotency keys from durable state | §3.6, §6.2 |

### 8.3 Solution Build (H3)

Commit the workflow, plus a short `WORKFLOW.md` that records the decisions and the evidence for them. Lab 02 Part 5 writes it from `templates/WORKFLOW-template.md`:

| Item | Value | Evidence |
| ---- | ----- | -------- |
| Graph | intake → five-way `Send` gather → `explain` subgraph → propose → approve → escalate → report | §2.1 |
| Checkpointer | `AsyncPostgresSaver` on `CHECKPOINT_DSN`, `durability="sync"` | §3.2–§3.3 |
| Thread IDs | `<participant>:<incident>`; `start` refuses an existing thread | §3.1 |
| Interrupt | Before escalation; payload = the proposal; `response_schema` = `Decision` | §4.1 |
| Side effects | One write, keyed by thread and priority | §3.6 |
| Failure handling | Three attempts, 60 s timeout, gaps reported | §3.5 |
| Proof | Kill-and-resume log: which nodes ran twice (only `logs`) | Step 4 |

```bash
# (terminal)
git add labs/module-04/incident_graph.py labs/module-04/approval.py labs/module-04/checkpoints.py \
        labs/module-04/investigate.py labs/module-04/service_desk_agent/incidents.py labs/module-04/WORKFLOW.md
git commit -m "M04: durable incident investigation with a Postgres checkpointer and an approval interrupt"
```

> **Production baseline:** Keep the kill-and-resume test. Module 10 can run it as a regression test: start, kill during `gather`, resume, and assert that the evidence count, the interrupt payload and the number of escalation records are unchanged.

---

## 9. Bridging to the rest of the course

The rows follow the revised outline, which now numbers modules in teaching order.

| Question this module raises | Answered in | Day |
| --------------------------- | ----------- | --- |
| The five collectors import Python modules. How do agents reach those systems through governed, discoverable connectors? | Module 5 — MCP Foundations & Integration | 2 |
| `escalate_incident` writes a JSONL file. What does a real ticketing write path with validation, allow-lists and audit look like? | Module 6 — Custom MCP Server Development | 2 |
| The grader runs a prompted model over every investigation. When is a tuned Flash-tier model cheaper and better? | Module 7 — Fine-Tuning LLMs on Vertex AI | 3 |
| One graph owns five systems. When should Diagnostics, Change-Risk and Knowledge specialists own them? | Module 8 — Specialist Agents | 3 |
| How does a supervisor team put a human approval gate in front of a stakeholder update? | Module 9 — Multi-Agent Systems & Human-in-the-Loop | 3 |
| How do you regression-test a workflow that pauses, and a kill-and-resume path? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| Who may approve a P1, and how is each approval audited? | Module 11 — Security, Guardrails & Governance | 4 |
| What does each investigation cost, and which node spends it? | Module 12 — Observability, AI Economics & Cost Engineering | 4 |
| Where do the graph and its checkpoint database run in production, and how are they released? | Module 13 — Production Deployment & AgentOps | 4 |

```mermaid
flowchart LR
    M["Day 2 · Module 4:<br/>durable workflow<br/>+ interrupt"] --> NEXT["Day 2 · Module 5:<br/>MCP foundations"]
    NEXT --> MCP["Day 2 · Module 6:<br/>custom MCP server<br/>for tickets"]
    MCP --> HITL["Day 3 · Module 9:<br/>approval gates<br/>in a team"]
    HITL --> DEP["Day 4 · Module 13:<br/>deploy behind<br/>an eval gate"]

    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MCP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style HITL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style DEP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **The graph decides, the model writes:** Put the steps the process requires (which systems, in what order, who approves) in edges, and keep model judgement inside nodes.
2. **State is a contract with merge rules:** Every key has a reducer or a single owner. Parallel writers need `Annotated` reducers, and state stays JSON-shaped.
3. **Every cycle needs a budget in state:** Counters such as `revisions` end loops for a reason you chose. The recursion limit is only a backstop.
4. **A checkpoint per super-step makes a run durable:** A thread is one run. Pending writes keep finished parallel tasks, and `invoke(None, config)` resumes the rest.
5. **Choose durability deliberately:** `"exit"` cannot survive a crash, `"async"` (the default) usually can, and `"sync"` always has the step on disk before moving on.
6. **Nodes re-run, so writes must be idempotent:** Resumes, retries and replays all repeat a node from its first line. Derive idempotency keys from durable state.
7. **`interrupt()` is a pause without a process:** The payload and the checkpoint wait in PostgreSQL. `Command(resume=...)` re-runs the node, and `response_schema` validates the human's reply.
8. **Edit paused threads through routing, not around it:** Edit via the reply, or `update_state` with a `Command(goto=...)`. A plain update on a `Command`-routed node ends the run.
9. **Fan out per system, reuse per subgraph:** One `Send` task per source gives each its own retries, timeout and gap. An output schema stops a subgraph from doubling a reducer's list.
10. **Debug with streams and history, then choose the framework:** Stream modes show progress, and replay and fork explain past runs. LangGraph suits explicit, long-running, replayable processes; ADK suits agent-centred apps with occasional pauses.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **Workflow** | A process whose steps and order are fixed in code, as opposed to chosen by the model at run time |
| **StateGraph** | LangGraph's builder for a graph over a typed state: nodes, edges, then `compile()` |
| **State schema** | The `TypedDict` (or similar) that declares every key the graph's nodes read and update |
| **Channel** | One key of the state, with its rule for combining updates |
| **Reducer** | The function that merges several updates to one channel, such as `operator.add` |
| **`Overwrite`** | A wrapper that replaces a reducer channel's value instead of merging it |
| **Conditional edge** | An edge whose target is chosen by a function of the state |
| **`Command`** | A node's return value that updates state and routes in one step; also used to resume an interrupt |
| **Recursion limit** | The maximum number of super-steps in one run; exceeding it raises `GraphRecursionError` |
| **Super-step** | One round of graph execution in which every scheduled node runs, possibly in parallel |
| **Checkpointer** | The component that saves a state snapshot after each super-step |
| **Checkpoint** | One saved snapshot of a thread's state, with its metadata and parent |
| **Thread** | One run's sequence of checkpoints, addressed by `thread_id` |
| **`StateSnapshot`** | What `get_state` returns: values, next nodes, interrupts, tasks, config and metadata |
| **Pending writes** | The stored results of tasks that finished in a super-step that did not complete |
| **Durability mode** | When checkpoints are written: `"exit"`, `"async"` or `"sync"` |
| **Durable execution** | Running a workflow so that it can stop at any point and resume from its last saved progress |
| **Idempotency key** | A value that identifies one intended side effect, so repeating the call does not repeat the effect |
| **Retry policy** | Per-node rules for re-attempting a failed node: attempts, backoff and which errors |
| **Error handler** | A per-node function that runs after the retries are exhausted and turns the failure into an update or a route |
| **Interrupt** | A pause inside a node that saves the checkpoint and surfaces a payload until a resume value arrives |
| **Response schema** | The declared shape of the reply an interrupt expects; LangGraph validates the resume value against it |
| **Static breakpoint** | `interrupt_before` / `interrupt_after`: a debugging stop before or after a node, without a payload |
| **`Send`** | An instruction to run a node with its own argument; several `Send`s fan out in parallel |
| **Subgraph** | A compiled graph used as a node of another graph |
| **Checkpoint namespace** | The separate key space for a subgraph's checkpoints inside the parent thread |
| **Stream mode** | Which events a streamed run emits: values, updates, messages, custom, checkpoints, tasks or debug |
| **Replay** | Re-running a thread from a past checkpoint; later nodes, model calls and interrupts run again |
| **Fork** | Writing a changed state at a past checkpoint, creating a new branch of the thread's history |
| **`RequestInput`** | ADK 2.x's human-input request, yielded by a graph node; the reply becomes the node's output |
| **LangSmith Agent Server** | LangChain's server runtime for graphs, with threads, runs, a task queue and built-in persistence; formerly described as LangGraph Platform |

---

## 12. References

**LangChain & LangGraph**

- Graph API overview — <https://docs.langchain.com/oss/python/langgraph/graph-api>
- Define and update state (input and output schemas, `Overwrite`) — <https://docs.langchain.com/oss/python/langgraph/graph-api-state>
- Configure nodes (retry policies, timeouts) — <https://docs.langchain.com/oss/python/langgraph/graph-api-nodes>
- Use Send and Command — <https://docs.langchain.com/oss/python/langgraph/graph-api-send-command>
- Persistence — <https://docs.langchain.com/oss/python/langgraph/persistence>
- Checkpointers (threads, pending writes, durability modes) — <https://docs.langchain.com/oss/python/langgraph/checkpointers>
- Fault tolerance (retries, timeouts, error handlers) — <https://docs.langchain.com/oss/python/langgraph/fault-tolerance>
- Interrupts — <https://docs.langchain.com/oss/python/langgraph/interrupts>
- Subgraphs — <https://docs.langchain.com/oss/python/langgraph/use-subgraphs>
- Streaming — <https://docs.langchain.com/oss/python/langgraph/streaming>
- Use time-travel — <https://docs.langchain.com/oss/python/langgraph/use-time-travel>
- Run a local server — <https://docs.langchain.com/oss/python/langgraph/local-server>
- `langgraph-checkpoint-postgres` on PyPI — <https://pypi.org/project/langgraph-checkpoint-postgres/>
- `langgraph-checkpoint-postgres` source — <https://github.com/langchain-ai/langgraph/tree/main/libs/checkpoint-postgres>

**LangSmith**

- LangSmith Agent Server — <https://docs.langchain.com/langsmith/agent-server>
- Deploy agents — <https://docs.langchain.com/langsmith/deployments>
- LangGraph CLI — <https://docs.langchain.com/langsmith/cli>

**Google ADK**

- Human input for agent workflows (`RequestInput`) — <https://adk.dev/graphs/human-input/>
- Resume stopped agents (`ResumabilityConfig`) — <https://adk.dev/runtime/resume/>
- Action confirmations for ADK tools — <https://adk.dev/tools-custom/confirmation/>
- Session (`DatabaseSessionService`, `VertexAiSessionService`) — <https://adk.dev/sessions/session/>
- Graph routes — <https://adk.dev/graphs/routes/>

**PostgreSQL & psycopg**

- Connection pools (psycopg 3) — <https://www.psycopg.org/psycopg3/docs/advanced/pool.html>
- Prepared statements (psycopg 3) — <https://www.psycopg.org/psycopg3/docs/advanced/prepare.html>

**Engineering practice**

- Building effective agents (Anthropic: workflows vs agents) — <https://www.anthropic.com/engineering/building-effective-agents>

---

> **Next module:** _Module 5 — MCP Foundations & Integration_, the next module in the outline's teaching order. It connects the Service Desk Agent to a prebuilt GitHub MCP server to read CI status for a failing deployment, inspects the traffic with MCP Inspector, and reviews prebuilt servers for over-permissioned tools and tool poisoning, the first step towards putting this module's five systems behind governed connectors.
