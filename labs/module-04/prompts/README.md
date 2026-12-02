# Module 4 test prompts for `adk web`

Prompts for the Service Desk Agent served by `adk web` (the `app` in `service_desk_agent/agent_m03.py`: agentic RAG with source routing, grading and a citation self-check). All answers come from the synthetic data in `labs/module-04/data/`.

## Run it

```bash
cd labs/module-04
adk web .          # then pick "service_desk_agent" in the UI
```

Set `AGENT_MODEL` and a Gemini key or ADC in `labs/.env` first (see `labs/setup/README.md`).

## Files

| File | What it tests |
|---|---|
| [`01-happy-path.md`](01-happy-path.md) | Single-source and multi-source questions that should answer with citations |
| [`02-routing-and-time.md`](02-routing-and-time.md) | Source routing, UTC time words, service-name resolution |
| [`03-guardrails.md`](03-guardrails.md) | Read-only policy (POL-004), clarifying questions, gaps, no-tool turns |
| [`04-memory-and-notes.md`](04-memory-and-notes.md) | Incident notes and multi-turn follow-ups in one session |
| [`05-investigate-cli.md`](05-investigate-cli.md) | The LangGraph workflow from the command line (`investigate.py`): start, status, approve, edit, reject, crash and resume, guards, time travel. Not for `adk web` |

## Scope note

`adk web` serves the **Module 3 read-only agent**. The LangGraph incident workflow (parallel gather, `interrupt()` approval, escalate) is not served there. Run it with `python investigate.py start INC-2041` and the Lab 02 notebook. The prompts in `03-guardrails.md` check that the agent refuses to escalate or restart anything on its own.

## Data cheat sheet

- **Services:** `payments-api` (payments-platform), `orders-api` (commerce-core), `identity-svc` (identity-platform)
- **Open tickets:** INC-2041 (payments-api, DEP-8812 rollout stuck), INC-2038 (identity-svc, health checks fail after deploy)
- **Resolved tickets:** INC-2017, INC-1964, INC-2033, INC-1990
- **KB:** KB-0207 (readiness probe timeouts), KB-0193 (ImagePullBackOff), KB-0150 (liveness probes), KB-0112 (rollback), KB-0221 (flaky contract test)
- **Changes:** DEP-8812 (stalled 0/3), CR-3318 (startupProbe fix, waiting for CAB approval), CR-3309 (postgres-payments replica patch), CR-3301, DEP-8807
