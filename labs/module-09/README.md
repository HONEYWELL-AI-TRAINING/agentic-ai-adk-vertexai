# Module 9 Labs — Multi-Agent Systems & Human-in-the-Loop

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10)
> **Companion guide:** [`guides/module-09-multi-agent-systems-human-in-the-loop.md`](../../guides/module-09-multi-agent-systems-human-in-the-loop.md)
> **Module objective:** Compose specialist and multi-agent systems with human approval gates. _(Programme learning outcome 3, second half. These labs climb from workflow patterns you can draw in advance, to a supervised team that decides at run time who works, to a human gate that no instruction can skip, to a workflow whose shape is chosen while it runs.)_

The Service Desk Agent now has to run an incident, not answer one question. These labs use four realistic jobs, from basic to
advanced: **triage an overnight inbox** (sequential, parallel and routing workflows), **run a major incident** (a supervisor
over three specialists with shared state, measured against one agent), **send a stakeholder update safely** (an approval gate
enforced in the tool, with identity, audit and restart-safety), and **review a change for the CAB** (a dynamic workflow with a
validated plan, a run-time fan-out, a capped reflection loop and a human pause). Do them in order; each lab also runs on its own.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Workflow patterns: the service-desk inbox](lab-01-workflow-patterns.md) | Beginner | 20 min | H1 · H2 prelude | Classify tickets in code, fan out four sources in parallel, route four ways, put one model in one node, set autonomy levels |
| 02 | [Supervisor, shared state and the team against the single agent](lab-02-supervisor-and-shared-state.md) | Beginner → Intermediate | 20 min | H1 · H2 Steps 1, 2, 4 | See what one agent cannot do, write the supervisor's rules, inspect shared state, enforce a hand-off contract, measure team against single |
| 03 | [Human approval gates](lab-03-human-approval-gates.md) | Intermediate | 22 min | H1 · H2 Step 3 | Pause at a gate, approve, reject and edit, write a fail-closed approval policy, survive a restart and a replay, spot a rubber-stamp |
| 04 | [Dynamic workflows, reflection and the CAB gate](lab-04-dynamic-workflows-and-the-adr.md) | Advanced | 28 min | H2 Step 5 · H3 | Validate a model's plan, size a fan-out at run time, cap a reflection loop, gate by risk, resume after a restart, write the ADR |

Estimated total: **about 1 h 30 min**. The guide suggests H1 10, H2 65 and H3 10 minutes (85); the extra five minutes are the
workflow-patterns warm-up in Lab 01, which the guide's lab does not plan. Lab 04 Part 6 (the LangGraph supervisor) is a take-home
stretch outside the 90 minutes.

> **If pacing slips:** Lab 01 Part 4 and Lab 03 Part 5 become reading (their check cells are pure code and take a minute each).
> The trainer runs Lab 04 Parts 2 and 3 as `python demo.py change CR-3322`, and learners keep Parts 1, 4 and 5. Do **not** skip
> Lab 03 Parts 3 and 4: refusing the wrong approver and surviving a restart are the module's proof.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: an Incident Response Team - a Triage supervisor routes to the Diagnostics and Change-Risk specialists, a Communications agent drafts the stakeholder update, and a human approves before anything goes out | Lab 01 Parts 1, 4 · Lab 02 Part 1 · Lab 03 Part 1 |
| H2 Lab: put the specialists under a supervisor with an approval gate; compare the team with the single agent on quality, latency and tokens | Lab 02 Parts 2–4 · Lab 03 Parts 1–5 · Lab 04 Parts 1–4, 6 |
| H3 Solution Build: multi-agent incident team with approval gate; architecture decision record | Lab 04 Part 5 |

---

## Demo it in five minutes

Every lab has a matching on-screen scene, so the trainer can show the idea before learners build it. Everything runs offline
on a scripted stand-in model, and on Gemini when it is configured. Full run-book: [`DEMO.md`](DEMO.md).

```bash
# (instructor) - from labs/module-09, course venv active; add AGENT_MODEL=offline-stand-in to force the offline run
python demo.py patterns          # sequential 1.8 s vs parallel 0.6 s, then five tickets through four routes
python demo.py team              # supervisor + specialists + shared state, stopping at the approval gate
python demo.py gates             # seven approval situations: refused, rejected, self-approved, two-person
python demo.py change CR-3322    # a dynamic plan, a fan-out of 3, a reflection loop, a CAB pause, a restart
python demo.py compare           # single agent vs team on seven cases
python demo.py show              # all five, no prompts (about 20 seconds offline)
adk web adk_apps                 # the same team and workflow in ADK's trace UI
```

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages | `python labs/setup/check_env.py` | `google-adk[mcp]` 2.15.1 and `langgraph` 1.2.24 are already pinned; **Module 9 adds no packages** |
| `.env` at the repo root, with ADC or a Gemini API key *(optional)* | `check_env.py --ping` | Without it the labs switch to the offline stand-in and print a note |
| `sqlalchemy[asyncio]` and `aiosqlite` *(optional)* | `python -c "import aiosqlite, sqlalchemy"` | Only for the cross-process approval in Lab 03 Part 4 (`approval_cli.py`); the notebook proves restart-safety in-process without them |

---

## Lab environment

Everything runs on your machine. Agents call Gemini through ADK, or the offline stand-in; the data is synthetic
(tickets `INC-`, changes `CR-` and `DEP-`, knowledge `KB-`, policies `POL-`); the only writes are three local files
under `outputs/`, so a demo can be run again from clean.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>demo.py · adk web"] --> PK["incident_team/<br/>workflows · team · comms<br/>change_review · approvals"]
    PK --> M["Gemini through ADK<br/>(AGENT_MODEL)"]
    PK -.->|"AGENT_MODEL=offline-…"| OF["Scripted stand-in<br/>(offline.py)"]
    PK --> D["data/<br/>services · changes · tickets<br/>KB · policies · approvers"]
    PK --> O["outputs/ (git-ignored)<br/>outbox · approvals.jsonl<br/>change_decisions.jsonl"]
    CLI["approval_cli.py"] --> DB[("outputs/m09_sessions.db<br/>SQLite session store")]
    CLI --> PK

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PK fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style M fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OF fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style D fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style O fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style CLI fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DB fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `notebooks/` · `solutions/` | One starter and one solution notebook per lab; every check cell is identical in both | You complete the `TODO`s; reference given |
| `incident_team/workflows.py` | Lab 01: intake, classify, route, the four evidence sources, the four routes, three builders | Given |
| `incident_team/team.py` · `comms.py` | Lab 02 and 03: the specialists, the Triage supervisor, the single agent, the gated `send_stakeholder_update` | Given; you write the supervisor's instruction and `authorise` |
| `incident_team/change_review.py` | Lab 04: the dynamic change-review workflow (an ADK `App`) and its injectable helpers | Given; you write four helpers |
| `incident_team/approvals.py` | The approval policy as code, the audit log, expiry and escalation | Given (reference for Lab 03 Part 3) |
| `incident_team/runtime.py` · `timeline.py` | `Team`: run, stop at a pause, answer it, restart; the live trace | Given |
| `incident_team/harness.py` · `benchmark/m09_cases.jsonl` | Seven incident cases, scoring, the single-against-team table | Given (Module 10 extends it) |
| `incident_team/offline.py` | The scripted stand-in for Gemini (not a model) | Given |
| `demo.py` · `approval_cli.py` · `adk_apps/` | The demo console, the pause-in-one-process answer-in-another tool, `adk web` apps | Given |
| `lg_supervisor.py` | The supervisor as a LangGraph (Lab 04 Part 6) | Given (guide §7.1) |
| `data/` · `templates/` | Synthetic scenario data and the ADR, autonomy and demo-observation templates | Given |
| `adr/` · `solutions/adr-0001-incident-team.md` | Where your ADR goes · a reference ADR | You · given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` | repo-root `.env` | Every agent. `offline-stand-in` forces the scripted model |
| `TRIAGE_MODEL` · `DIAGNOSTICS_MODEL` · `CHANGE_RISK_MODEL` · `COMMUNICATIONS_MODEL` · `DRAFTER_MODEL` · `PLANNER_MODEL` · `WRITER_MODEL` | environment *(optional)* | One agent's model, e.g. Module 7's tuned model for Diagnostics |
| `LATENCY_SCALE` | environment *(optional)* | Multiplier for the simulated source latencies in Labs 01 and 04 (`0` makes tests instant) |
| `GOOGLE_API_KEY` · `LAB_AUTH` | repo-root `.env` | As in Module 1: a Gemini API key instead of ADC |

### Everyday commands

```bash
# (terminal) - from the repo root
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-09/notebooks/        # or open the folder in VS Code

# (terminal) - from labs/module-09
python demo.py show                          # the whole story, no prompts
python approval_cli.py start                 # pause in one process ...
python approval_cli.py approve --by eng-221  # ... answer from another (needs sqlalchemy + aiosqlite)
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the instructor only (the demo console).

> **About the offline stand-in.** It is a scripted rule-follower, not a model. Offline runs prove the **control flow**
> (delegation order, shared state, the pause, refusals, the dynamic plan, the loop cap) and give the same answer every time.
> Token counts and seconds are estimates, and nothing about answer quality is measured. On Gemini the same checks are
> `expect(...)` soft checks or are written to tolerate variation: read the trace instead of trusting a tick.

---

## How these labs build the Solution Build

| Module | Adds to the incident team | Reuses from Module 9 |
| ------ | ------------------------- | -------------------- |
| 10 | The evaluation harness: golden sets, trajectory and routing metrics, an LLM judge, a scorecard and a model swap | `benchmark/m09_cases.jsonl`, `harness.py`, the ADR's evidence table |
| 11 | Guardrails, red-teaming (the injected note on CR-3330 is the first case), who may approve what | `approvals.py`, `validate_plan`, the audit log |
| 12 | Traces and cost per incident; a `context_cache_config` for the team | `Team.usage()`, the per-author token split |
| 13 | Deployment behind a CI gate | The pause-restart-resume and refusal tests become release blockers |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `google.auth.exceptions.RefreshError: Reauthentication is needed` | Your Application Default Credentials expired, so the first model call fails | `gcloud auth application-default login`, or run offline with `AGENT_MODEL=offline-stand-in` |
| `AssertionError: Part 2: Communications ran before the findings existed` | The supervisor's instruction has no *only after you have the findings* rule | Add rule 3 (Lab 02 Part 2); on Gemini, measure the order over several runs |
| `AttributeError: 'NoneType' object has no attribute 'get'` in a `RequestInput` step | An optional field the approver omitted (`edits`, `reason`) arrives as `None`, not its default | Read it as `reply.get("edits") or {}` (Lab 04 Part 4) |
| `Node execution failed … Invalid JSON … Finding` | A specialist with an `output_schema` replied in prose; offline, the stand-in did not recognise the agent's role sentence | Keep the instruction's first line (`You are the … specialist`); on Gemini, tighten the instruction |
| `Node '…' has conditional/DEFAULT edges but none were matched` | A router emitted a route no edge handles; that branch ends silently | Print the route; add a `DEFAULT_ROUTE` edge to a human queue (Lab 01 Part 3) |
| `Nothing is waiting for approval in this session` | The pause was already answered, or `start` was not run | `python approval_cli.py reset`, then `start` |
| `This needs pip install "sqlalchemy[asyncio]" aiosqlite` | The optional `google-adk[db]` extra is not installed | Install it, or use the notebook's in-process restart (Lab 03 Part 4) |
| `Dropping function calls with no matching function response` or *can transfer between agents … no context_cache_config* | ADK warnings at a pause and for supervisors; both expected here | The notebooks silence them; Module 12 sets a cache |

---

## Cleaning up after the module

- **Keep** `incident_team/`, `benchmark/m09_cases.jsonl` and your `adr/0001-incident-team.md`: they are the committed Solution Build.
  Module 10 reads the benchmark and the harness.
- **Delete** `outputs/` (git-ignored) to reset the demo: the outbox, the approval audit and the change decisions are all in it.
  `python approval_cli.py reset` removes the outbox and the SQLite session store only.
- Nothing is created in Google Cloud by these labs.
