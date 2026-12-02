# `incident_team/`: Module 9 support code

Plain Python modules the notebooks, `demo.py` and `adk web` import. Nothing here is the learner's work except where a lab
says a function in a notebook replaces one here (Labs 02 to 04 pass your function in; the defaults are the reference).

| Module | Lab | What it holds |
| ------ | --- | ------------- |
| `workflows.py` | 01 | Intake, rule classifier, router, four simulated evidence sources, four routes, `build_sequential` / `build_parallel` / `build_router` |
| `team.py` | 02 | Diagnostics and Change-Risk specialists, the Triage supervisor and its reference instruction, the single agent |
| `contracts.py` | 02, 04 | Pydantic hand-offs: `Finding`, `UpdateRequest`, `Draft`, `SendResult`, `Plan` |
| `comms.py` | 02, 03 | The draft-only and the gated Communications agents; the gated `send_stakeholder_update` tool, outbox and audit |
| `approvals.py` | 03, 04 | `authorise`, `authorise_change`, `escalation_after`, `AuditLog`, `approval_stats` |
| `change_review.py` | 04 | The dynamic change-review `App` and its injectable helpers (`validate_plan`, `dependents_of`, `find_unsupported`, `gate_for`) |
| `runtime.py` · `timeline.py` | all | `Team` (ask, pause, answer, restart, usage) and the live trace |
| `harness.py` | 02, 04 | Run and score the seven cases for the single agent and the team |
| `tools.py` | all | Read-only tools over `data/` (they return `error_message`, never raise) |
| `offline.py` | all | The scripted stand-in for Gemini, registered for `AGENT_MODEL=offline-*` |
| `settings.py` | all | Data paths, `model_for(role)`, `LATENCY_SCALE` |

Design rules: tools are read-only except `send_stakeholder_update` and the decision record, and both are gated and idempotent; every
write goes under `outputs/`; every refusal is audited; an unknown input fails closed.
