# Module 4 Labs — Durable Workflows with LangGraph

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6)
> **Companion guide:** [`guides/module-04-durable-workflows-langgraph.md`](../../guides/module-04-durable-workflows-langgraph.md)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. These labs deliver "durable workflows with human interrupts": the Module 3 investigation as an explicit LangGraph graph that gathers evidence in parallel, checkpoints every step, pauses for the on-call engineer before escalating, and resumes after a crash.)_

These labs start from the Module 3 Solution Build and its LangGraph version, `rag_graph.py`. The Module 3
agent answered the question about INC-2041; now the incident process needs evidence from five systems, an
escalation proposal, the on-call engineer's approval and a run that survives a restart. Lab 01 builds the
workflow graph on a checkpointer. Lab 02 adds the human decision and the idempotent write, kills the
process mid-run and resumes it, replays history and writes the Solution Build, `WORKFLOW.md`. Do them in
order: Lab 02 runs the graph you build in Lab 01.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Build the durable investigation graph](lab-01-build-the-graph.md) | Intermediate | 40 min | H1 · H2 Steps 1–2 | Watch the reference pause, add a reducer and `Send` fan-out, run on a checkpointer, meet the start guard, use Module 3 as a subgraph, turn a failing source into a gap |
| 02 | [Pause, crash and resume](lab-02-pause-crash-resume.md) | Intermediate → Advanced | 45 min | H2 Steps 3–5 · H3 | Write the interrupt and the idempotency key, approve, edit and reject, hit the edit trap, `kill -9` mid-run and resume, replay history, write `WORKFLOW.md` |

Estimated total: **about 1 h 25 min**, the hands-on share (about 70%) of the module's 2 hours, split as
the guide suggests: H1 10, H2 70, H3 5 minutes. Lab 02 Part 6, the same pause in ADK, is an optional
trainer demo.

> **If pacing slips:** the trainer runs Lab 01 Part 1 and Lab 02 Part 6 as demos, and Lab 01 Part 4
> becomes reading. The kill-and-resume test (Lab 02 Part 4) is the one part not to skip: it is the outline's proof.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: a major-incident investigation gathers evidence from five systems in parallel, pauses for the on-call engineer, survives a restart and resumes where it stopped | Lab 01 Part 1 · Lab 02 Part 4 |
| H2 Lab: rebuild the M03 flow as a LangGraph graph with a Postgres checkpointer, parallel evidence gathering and an interrupt before escalation; kill the process mid-run and resume | Lab 01 Parts 2–5 · Lab 02 Parts 1–5 |
| H3 Solution Build: durable incident-investigation workflow; checkpointed state with human interrupt | Lab 02 Part 5 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Module 3 labs done (or its `solutions/`) | The folder holds the Module 3 reference package | `rag_graph.py` and `rag_eval.py` are Module 3's, unchanged |
| Course venv with the Module 4 packages | `python labs/setup/check_env.py` | `langgraph-checkpoint-postgres` and `langgraph-checkpoint-sqlite` are new in `labs/setup/requirements.txt` |
| A PostgreSQL for checkpoints *(recommended)* | `check_env.py` shows ✅ `CHECKPOINT_DSN` | The Module 3 pgvector container or the trainer's instance; without it, checkpoints go to `outputs/checkpoints.sqlite` |
| `.env` at the repo root, ADC or a Gemini API key | `check_env.py --ping` | As in Modules 1–3; every lab also runs on the offline stand-in |
| `google-adk[db]` *(optional)* | `python -c "import aiosqlite, sqlalchemy"` | Only for Lab 02 Part 6 (`DatabaseSessionService`) |

---

## Lab environment

Everything runs on your VM. The graph's model calls go to Gemini through Module 3's `rag_graph.model`
(or its offline stand-in). Checkpoints go to PostgreSQL when `CHECKPOINT_DSN` is set, and to a local
SQLite file otherwise: both survive a restart, only PostgreSQL is shared.

```mermaid
flowchart LR
    NB["Lab notebooks"] -->|"%%writefile"| G["incident_graph.py · approval.py"]
    CLI["investigate.py<br/>start · status · resume<br/>approve · edit · reject"] --> G
    TT["timetravel.py · edit_proposal.py"] --> G
    G --> M3["rag_graph.py (Module 3)<br/>grade · generate · verify"]
    G --> SRC["Five systems:<br/>knowledge · changes · diagnostics<br/>tickets · pod logs"]
    G --> CP["checkpoints.py"]
    CP -->|"CHECKPOINT_DSN"| PG[("PostgreSQL<br/>AsyncPostgresSaver")]
    CP -.->|"not set"| SQ[("outputs/checkpoints.sqlite<br/>AsyncSqliteSaver")]
    G --> ESC["data/escalations.jsonl<br/>(the one write)"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style CLI fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TT fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style SRC fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style CP fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style PG fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SQ fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style ESC fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `incident_graph.py` | `IncidentState`, intake, `fan_out`, the five collectors, `gather`, the `explain` subgraph, propose, report, `builder` | You complete the reducer and `fan_out` (Lab 01) |
| `approval.py` | `Decision`, `approve` (the interrupt), `escalate` (the one write) | You complete the interrupt and the idempotency key (Lab 02) |
| `checkpoints.py` | `open_checkpointer()`: PostgreSQL on `CHECKPOINT_DSN`, else SQLite | Given |
| `investigate.py` · `timetravel.py` · `edit_proposal.py` | The command line: start, status, resume, decisions · history and replay · editing a paused proposal | Given |
| `service_desk_agent/` | The Module 3 package, plus `incidents.py` (`get_ticket`, `get_service`, idempotent `escalate_incident`) | Given |
| `rag_graph.py` · `rag_eval.py` | Module 3's LangGraph flow (grade, generate, verify, the model) and `setup_cli` | Given (Module 3, unchanged) |
| `adk_escalation.py` · `resume_adk.py` | The same pause as an ADK 2.x workflow (guide §6.3) | Given; trainer demo |
| `prod_checkpointer.py` · `server_graph.py` · `langgraph.json` | A pooled checkpointer, and the graph for Agent Server (guide §7) | Given; stretch |
| `workflow_lab.py` | Notebook helpers: run, `cli`, `start_and_kill`, reset, checkpoint rows | Given (lab infrastructure) |
| `data/` · `templates/` | Module 3 fixtures plus `logs/DEP-8812.log` · `WORKFLOW-template.md` | Given |
| `solutions/` | Reference notebooks, `incident_graph.py` and `approval.py`, and a reference `WORKFLOW.md` | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `CHECKPOINT_DSN` | repo-root `.env` (optional) | `checkpoints.py`, `prod_checkpointer.py` |
| `LOGS_DELAY_S` | the environment of one run | `_logs`: makes the pod-log source slow for the kill test (the lab uses 20) |
| `AGENT_MODEL` · `KB_DSN` · `LAB_NOW` … | repo-root `.env` | As in Module 3 |

### Everyday commands

```bash
# (terminal) - from labs/module-04, with the course venv active
python investigate.py start INC-2041                 # runs until it needs the on-call engineer
python investigate.py status INC-2041                # where it stopped, and why
python investigate.py resume INC-2041                # after a crash: carry on from the last checkpoint
python investigate.py approve INC-2041               # or edit --set key=value, or reject --reason "..."
python timetravel.py INC-2041 [--from approve]       # history, or replay from before a node
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the offline stand-in.** The graph's model calls use Module 3's scripted `OfflineChat`, so the
> labs prove the control flow, persistence and recovery, not answer quality. The kill is real
> (`SIGKILL`), and the checkpoints are real rows in PostgreSQL or SQLite.

---

## How these labs build the Solution Build

| Module | Adds to the workflow | Reuses from Module 4 |
| ------ | -------------------- | -------------------- |
| 5–6 | The five systems behind MCP servers; a governed ticketing write | The collectors, `escalate_incident` and its idempotency key |
| 9 | A supervisor team with approval gates | The interrupt pattern and `Decision` |
| 10 | Regression tests for a workflow that pauses | The kill-and-resume test, `WORKFLOW.md` |
| 11 | Who may approve a P1, and the audit of each approval | `by`, the thread history |
| 13 | The graph and its checkpoint database in production | `prod_checkpointer.py`, `server_graph.py` |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `InvalidUpdateError: At key 'evidence': Can receive only one value per step` | No reducer on `evidence` | `Annotated[list[Evidence], operator.add]` (Lab 01 Part 2) |
| `INC-2041 already has a thread: use status, resume or a decision.` | `start` on an existing thread | `status`, `resume` or a decision; or reset it (each lab's setup cell does) |
| `EmptyInputError: Received no input for __start__` | `resume` on a thread with no checkpoint | Nothing was saved (`durability="exit"`, or a wrong `--user`); start again |
| `pydantic.ValidationError: Input should be 'approve', 'edit' or 'reject'` | A decision the schema rejects | Send a valid `Command(resume=...)`; the thread stays paused |
| `next=()` and the pause is gone after `update_state` | A plain update on a `Command`-routed node | Use `edit_proposal` or edit through the reply; replay to get the pause back |
| `TypeError: tuple indices must be integers` from the saver | Your own psycopg connection without `row_factory=dict_row` | Use `from_conn_string`, or set `autocommit` and `dict_row` (guide §3.2) |
| Progress lines missing from a piped log | Python buffers piped `stdout` | `PYTHONUNBUFFERED=1` or `python -u`; trust `status`, not the console |

---

## Cleaning up after the module

- **Keep** `incident_graph.py`, `approval.py`, `checkpoints.py`, `investigate.py`, `service_desk_agent/incidents.py`
  and `WORKFLOW.md`: they are the committed Solution Build.
- **Delete** your threads when you are done: `await saver.adelete_thread("eng-104:INC-2041")`, or drop the
  checkpoint tables in your own database. On the trainer's instance, delete only your participant's threads.
- `outputs/`, `data/escalations.jsonl` and `adk_sessions.db` are git-ignored; delete them to start afresh.
