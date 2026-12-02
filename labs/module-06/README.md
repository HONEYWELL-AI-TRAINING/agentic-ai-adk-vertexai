# Module 6 Labs — Custom MCP Server Development

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6)
> **Companion guide:** [`guides/module-06-custom-mcp-server-development.md`](../../guides/module-06-custom-mcp-server-development.md)
> **Module objective:** Integrate agents with enterprise systems through MCP, including a secured custom MCP server, and compose specialist and multi-agent systems with human approval gates. _(Programme learning outcome 3. These labs deliver "a secured custom MCP server": you design, build, serve and secure the course's own Service Desk MCP server over the ticketing system, then move the agent, an IDE host and Module 4's escalation step onto it.)_

These labs build the **Service Desk MCP server** around two realistic use cases and one rule: every agent and assistant uses one
governed access path to the ticketing system. **Use case 1, incident research:** the Service Desk Agent (and an engineer in
VS Code) asks whether `payments-api` has had a stuck rollout before. **Use case 2, approved escalation:** after a human approves,
Module 4's workflow raises INC-2041 to P1 and pages the owning team. Lab 01 designs and builds the tools and their error handling.
Lab 02 serves them over HTTP and replaces the agent's direct import. Lab 03 secures the server and reviews it like a third party's.
Do them in order: each lab continues in the files the previous one finished.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Build and test the Service Desk server](lab-01-build-and-test-the-server.md) | Intermediate | 35 min | H1 · H2 Steps 1–2 | Design five intent-level tools, write `get_ticket` with typed input and structured output, prove parity with Module 1, map errors for the model and the operator, time a retry budget, show keyed writes are safe to repeat |
| 02 | [Serve over HTTP and connect the agent and an IDE host](lab-02-serve-and-connect-the-agent.md) | Intermediate | 25 min | H2 Steps 3 and 5 | Probe the HTTP front door, replace the agent's import with an `McpToolset`, add a preflight, keep Module 3's citations, drive the server as VS Code does, compare stdio with HTTP |
| 03 | [Secure the server and review it before you commit](lab-03-secure-and-review-the-server.md) | Intermediate → Advanced | 25 min | H2 Step 4 · H3 | Add the audience check and scope allow-lists, run the approved escalation twice, redact the audit log, review per identity, lock and catch a change, write `SERVER-REVIEW.md` |

Estimated total: **about 1 h 25 min**, the hands-on share (about 70%) of the module's 2 hours, split as the guide suggests: H1 10,
H2 65, H3 10 minutes. Parts that are demonstrated rather than built (VS Code in Lab 02 Part 4) have a notebook equivalent, so nobody is blocked.

> **If pacing slips:** the trainer runs Lab 01 Part 4 (timeouts and idempotency) and Lab 02 Part 4's VS Code steps as demos.
> Keep Lab 03 Parts 1 and 2: the audience check and the hidden escalate tool are the module's security argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: a Service Desk MCP server wraps the ticketing API (search, create, update, escalate) so every agent and assistant uses one governed access path | Lab 01 Part 1 · Lab 03 Part 2 (the escalation) |
| H2 Lab: build and test the server from starter code; connect the Solution Build agent and one IDE host, replacing direct tool imports | Lab 01 Parts 2–4 · Lab 02 · Lab 03 Parts 1–3 |
| H3 Solution Build: custom Service Desk MCP server; agent refactored to use it | Lab 02 Part 3 · Lab 03 Part 4 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages | `python labs/setup/check_env.py` | `fastmcp` 4.2.6 and `mcp` 2.3.0 came with Module 5; **no new packages**: FastAPI, uvicorn and httpx come with `google-adk`, PyJWT and `cryptography` with `fastmcp` |
| Modules 1–5 files in this folder | `ls service_desk_agent/agent_m05.py` | This folder carries the Module 5 package; Lab 02 builds `agent_m06.py` on it |
| Gemini (API key or ADC) *(optional)* | `check_env.py` shows ✅ | As in Modules 1–5. Without it the notebooks switch to the offline stand-in and say so; the server, the tests and the checks never call a model |
| Node.js 22.18 or later *(optional)* | `node --version` | Only for the guide's TypeScript stretch (§7.2), which has no lab. MCP Inspector (Module 5) needs 22.23 |
| VS Code *(optional)* | `code --version` | Lab 02 Part 4's live host steps; the notebook plays the same steps without it |

---

## Lab environment

Everything runs on your VM. The notebooks start the mock ticketing API and the server as child processes and stop them again; the
agent is ADK 2.15.1 with an `McpToolset`. No secret is written to a file you edit: the ticketing keys and the lab IdP's key pair live in
`outputs/` (git-ignored), and tokens exist only in memory or in your shell.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>desk_lab.py"] --> AG["service_desk_agent<br/>agent_m06 · desk_mcp"]
    NB --> TC["test_service_desk_server.py"]
    AG -->|"McpToolset, HTTP<br/>agent token"| S["service_desk_mcp<br/>server.py"]
    VS["VS Code · Gemini CLI<br/>.mcp.json"] -->|"HTTP, engineer token<br/>or stdio, read-only key"| S
    WF["approval_mcp.py<br/>workflow token"] -->|"HTTP"| S
    IDP["lab_idp.py<br/>mints tokens"] -.->|"public key"| S
    S -->|"server's API key"| API["ticketing_api.py<br/>mock REST API :8081"]
    S -->|"mode=ro"| DB["outputs/catalogue.db"]
    S --> AUD["outputs/audit.jsonl"]
    AG --> CI["ci_standin_server.py<br/>(Module 5's CI tools)"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style TC fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style VS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style WF fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style IDP fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style API fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style DB fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AUD fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style CI fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_mcp/` | The server: `server.py`, `models.py`, `ticketing.py`, `catalogue.py`, `audit.py`, `settings.py` | You complete `get_ticket` (Lab 01), `_result` (Lab 01), the audience check, the escalate scope and `_redact` (Lab 03) |
| `service_desk_agent/desk_mcp.py` · `agent_m06.py` | The agent's toolset and the Module 6 Solution Build `app` | `desk_mcp.py` given; you complete `number_desk_evidence` (Lab 02) |
| `ticketing_api.py` | The mock ticketing REST API: synthetic tickets, one key per account, `Idempotency-Key`, `TICKETING_DELAY_S` | Given (lab infrastructure) |
| `lab_idp.py` | A stand-in identity provider: an RSA key pair under `outputs/` and short-lived tokens | Given (lab infrastructure) |
| `approval_mcp.py` | Module 4's escalation step, through the server | Given (guide §5.4) |
| `test_service_desk_server.py` | Contract, error, identity, idempotency and audit tests | Given (guide §3.5) |
| `review_server.py` · `service_desk_agent/mcp_guard.py` | Module 5's review script and `tool_filter`, unchanged (the completed versions) | Given (Module 5) |
| `.mcp.json` · `.gemini/settings.json` | The server list for VS Code, Inspector, the review script and Gemini CLI | Given |
| `desk_lab.py` | Notebook helpers: start and stop processes, mint tokens, reload your edits | Given (lab infrastructure) |
| `ci_standin_server.py` · `data/` | Module 5's CI stand-in (the agent keeps its CI tools) · synthetic tickets, services, policies, KB | Given |
| `templates/` | `tool-design-sheet.md` (Lab 01) · `SERVER-REVIEW-template.md` (Lab 03) | Given |
| `solutions/` | Reference notebooks and the four learner files; see [`solutions/README.md`](solutions/README.md) | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` · `GOOGLE_*` | repo-root `.env` | The Gemini model, or the offline stand-in without them (Lab 02 Part 3 only) |
| `TICKETING_URL` | `.env` or the shell; default `http://127.0.0.1:8081` | The server, the tests and `desk_lab.py`; change the port if 8081 is taken |
| `DESK_MCP_URL` | `.env` or the shell; default `http://127.0.0.1:8765/mcp` | The server (its port), the agent, `approval_mcp.py`; **also the audience of every token**; change the port if 8765 is taken |
| `TICKETING_API_KEY` | **the shell only** (the server's process) | `service_desk_mcp.server`; the notebooks pass it to the child process in memory |
| `TICKETING_READ_KEY` | **the shell only** | The stdio entry in `.mcp.json` (the read-only `reporting` key) |
| `DESK_MCP_TOKEN` · `DESK_WORKFLOW_TOKEN` | **the shell only**: `export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)` | The agent and VS Code · the escalation step. Never in `.env`, `.mcp.json` or a notebook output |
| `TICKETING_DELAY_S` | The mock API's environment | Lab 01 Part 4 (the notebook sets it for you) |
| `DESK_JWKS_URI` | Production only | Replaces the lab IdP's public key with the real provider's published keys |

### Everyday commands

```bash
# (terminal) - from labs/module-06, with the course venv active
jupyter lab notebooks/                                # or open the folder in VS Code
python test_service_desk_server.py                    # the six tests (API and server must be running)
python review_server.py service-desk-local --check    # exit 1 if a definition changed since --lock
python lab_idp.py service-desk-agent tickets:read     # print a token (keep it in the shell: export DESK_MCP_TOKEN=$(...))
```

By hand, in three terminals, instead of the notebooks' helper (Lab 02 Part 1 has the commands): the mock API
(`uvicorn ticketing_api:app --port 8081`), the server (`python -m service_desk_mcp.server`) and `adk web` for the agent.

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the offline stand-in.** Without Gemini, the model is a scripted stand-in that follows Module 3's routing rules, so it
> calls `search_tickets` and cites it, but not `get_ticket`. The server, the tests, the review and the security checks are real
> either way; only the agent's wording (and its choice to call `get_ticket`) depends on the model.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `RuntimeError: DESK_MCP_TOKEN is not set` when `service_desk_agent` is imported | The agent package builds its toolset on import | In the shell: `export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)`; the notebooks set it in the kernel before importing |
| `Agent ... will run without the tools from toolset McpToolset, which failed to load` | The server is down, or the token is for another server or lacks `tickets:read` | `desk_mcp.preflight(service_desk_toolset())` names which (Lab 02 Part 2) |
| `Error calling tool 'get_ticket'` and nothing else | An operator error, masked on purpose: usually the server's `TICKETING_API_KEY` is wrong, or `get_ticket` is still the stub | Read `outputs/server.log`; the 401 or `NotImplementedError` is there |
| `NotImplementedError: Lab 01 Part 3: implement the error mapping in _result()` | `ticketing._result` is still the starter | Complete it (Lab 01 Part 3), then rerun |
| `MCPError: Server returned an error response` on connect | A 401: the token is expired, forged or for another audience | Mint a fresh one; check `DESK_MCP_URL` is the same in the server and the minting shell |
| `Unknown tool: 'escalate_ticket'` | Correct for any token without `tickets:escalate`; it is the Lab 03 Part 2 check | Use the workflow token (`tickets:read tickets:escalate`) |
| `RuntimeError: A mock ticketing API you started elsewhere holds the port` | You started `uvicorn` in a terminal, and Lab 01 Part 4 needs to restart it with a delay | Stop it (Ctrl+C) and rerun the cell: the notebook starts its own |
| `Service Desk MCP server already running` but tokens are refused, or `Address already in use` | A server from a crashed kernel (or another lab on the same machine) still holds the port, with an old key pair | Stop it (`pkill -f service_desk_mcp.server`), or move this lab with `TICKETING_URL` and `DESK_MCP_URL` ports |
| `Rate limit exceeded for client: …` | More than about 20 quick calls on one identity (2 per second, burst 20) | Wait a moment; it is the Lab 03 Part 3 behaviour, by design |

---

## Cleaning up after the module

- **Keep** `service_desk_mcp/`, `service_desk_agent/desk_mcp.py`, `agent_m06.py`, `approval_mcp.py`, `.mcp.json`,
  `test_service_desk_server.py` and `SERVER-REVIEW.md`: they are the committed Solution Build (Lab 03 Part 4).
- `outputs/` (the ticketing keys, the lab IdP's **private key**, `catalogue.db`, the audit log, locks and logs) is git-ignored; delete it to
  start afresh. The next run recreates the keys and the key pair, and tokens minted earlier stop working.
- Revoke nothing else: no real credential was used. The tokens and keys here are lab-only and never leave your machine.
- Module 7 starts a different thread (a tuned model for tickets). Module 8 gives each specialist its own token on this server, Module 9
  moves approval into the system of record, Module 10 regression-tests the contract and scopes, and Module 13 deploys the server behind
  `review_server.py --check`.
