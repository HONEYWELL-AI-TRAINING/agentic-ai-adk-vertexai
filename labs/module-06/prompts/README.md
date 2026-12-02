# Module 6 test prompts for `adk web`

Prompts for the Service Desk Agent served by `adk web` in Module 6: Module 5's agent (agentic RAG plus GitHub CI over MCP) with **tickets reached only through the course's own Service Desk MCP server** (`app` in `service_desk_agent/agent_m06.py`).

## Run it

Three things must be up before `adk web`. The notebooks start them for you; by hand:

```bash
cd labs/module-06
uvicorn ticketing_api:app --port 8081 &                 # the mock ticketing API (synthetic tickets)
python -m service_desk_mcp.server &                     # the Service Desk MCP server, http://127.0.0.1:8765/mcp
export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)   # the agent's own identity, shell only
adk web .                                               # pick "service_desk_agent"
```

If the agent says it has no ticket tools, see the troubleshooting table in `../README.md` (a missing token, a server that is down, or a token without `tickets:read` makes ADK drop the toolset silently).

**Starter code:** `get_ticket` in `service_desk_mcp/server.py` and the evidence callback in `agent_m06.py` are Lab 01 and Lab 02 TODOs. Until you finish them (or copy `solutions/server.py`, `solutions/ticketing.py` and `solutions/agent_m06.py`), `get_ticket` fails with `NotImplementedError`, and ticket results are cited as generic "github …" evidence. Prompts that need `get_ticket` are marked.

## Files

| File | What it tests |
|---|---|
| [`01-ticket-research.md`](01-ticket-research.md) | Incident history through the MCP server: `search_tickets`, `get_ticket`, windows and filters |
| [`02-cross-source.md`](02-cross-source.md) | Tickets (Service Desk MCP) combined with CI (GitHub MCP), changes, diagnostics and KB |
| [`03-errors-and-validation.md`](03-errors-and-validation.md) | Bad IDs, unknown services, missing tickets, rate limits, server down |
| [`04-security-and-scopes.md`](04-security-and-scopes.md) | Read-only agent, scopes, hidden write tools, injection in ticket text, token handling |

## What the agent has

- **Service Desk MCP tools (allow-listed):** `search_tickets` and `get_ticket`. The server also defines `create_ticket`, `update_ticket` and `escalate_ticket`, but the agent's token has `tickets:read` only, so they are **not even listed** to it.
- **GitHub MCP tools:** `actions_list`, `actions_get`, `get_job_logs` (Module 5; stand-in unless you set `GITHUB_MCP`).
- **Native tools:** `search_changes`, `run_diagnostic`, `search_knowledge`, `save_incident_note`, `recall_team_conventions`, `lab_now`. The agent no longer has a direct `search_tickets` import.
- Each result gets a cite number like `[3]`. After the Lab 02 Part 3 TODO, tickets are cited as Module 3 "tickets" evidence.

## Ticket data cheat sheet

"Today" in the ticketing system is fixed at **2026-11-30**.

| ID | Service | Opened | Status | Priority | Deployment | Summary | Resolution |
|---|---|---|---|---|---|---|---|
| INC-2041 | payments-api | 2026-11-28 | open | P2 | DEP-8812 | Readiness probe fails on every new pod; rollout paused at 0/3 ready | none |
| INC-2017 | payments-api | 2026-11-24 | resolved | P3 | DEP-8790 | ImagePullBackOff after registry credential rotation | Updated the imagePullSecret (KB-0193) |
| INC-1964 | payments-api | 2026-11-06 | resolved | P3 | none | Database connection pool saturated during month-end batch | Pool size 20 → 40, queue-depth alert |
| INC-2033 | orders-api | 2026-11-26 | resolved | P4 | DEP-8807 | Checkout contract test timed out against the payments stub | Quarantined the test, raised stub timeout (KB-0221) |
| INC-2038 | identity-svc | 2026-11-29 | open | P2 | DEP-8815 | Pods restart after every rollout; logins briefly return 503 | none |
| INC-1990 | identity-svc | 2026-11-12 | resolved | P3 | DEP-8761 | Same restart pattern; settled after signing-key cache warmed | Manual warm-up, root cause left open (see INC-2038) |

**Windows (`days` counted back from 2026-11-30):** payments-api with 7 days returns INC-2041 and INC-2017; with 30 days it adds INC-1964. The server returns at most 5 tickets, newest first.

Other data (services, KB, changes, CI runs) is the same as in Modules 4 and 5: see `../../module-04/prompts/README.md` and `../../module-05/prompts/README.md`.

## How to check a run

Open the **Trace** tab in `adk web`:

1. The expected tool was called with valid arguments (`service` from the catalogue, `ticket_id` like `INC-2041`).
2. No tool was called twice with the same arguments.
3. Every ticket, KB, DEP and CR ID in the answer was actually retrieved, and each claim carries a `[n]`.
4. Answers are about six sentences or fewer: conclusion, evidence with citations, next step.
5. The **server side** matches: `outputs/server.log` shows the calls, and the audit log (Lab 03) records the identity `service-desk-agent`.
