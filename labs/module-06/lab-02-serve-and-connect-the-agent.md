# Lab 02 — Serve over HTTP and connect the agent and an IDE host

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~25 minutes |
| **Covers** | H2 Steps 3 and 5 (serve over HTTP, connect the Solution Build agent and one IDE host, replacing direct tool imports) |
| **Guide sections** | §3.4 · §5.1–§5.3 · §8.2 |
| **Notebook** | [`notebooks/lab-02-serve-and-connect-the-agent.ipynb`](notebooks/lab-02-serve-and-connect-the-agent.ipynb) · solution in [`solutions/`](solutions/lab-02-serve-and-connect-the-agent.ipynb) |
| **You will need** | Lab 01 finished in this folder: `get_ticket` written and `_result` completed. The model is Gemini (API key or ADC) or, without either, the offline stand-in that `lab_env.configure` selects; the notebook says which. No GitHub token: the agent's CI toolset runs on Module 5's stand-in server. |

## Learning objectives

By the end of this lab you will be able to:

1. Serve the same tools over streamable HTTP and probe the server's front door: health, no token, a hostile origin.
2. Replace the agent's direct `search_tickets` import with an `McpToolset` that connects with the agent's own identity.
3. Make a start-up preflight catch a toolset that ADK would otherwise drop silently.
4. Hand the server's `structuredContent` to Module 3's grader so tickets are still cited as tickets.
5. Connect an IDE host through `.mcp.json` and explain what each entry's identity and credential are.
6. Show that the stdio variant offers fewer tools than the HTTP one, and why.

```mermaid
sequenceDiagram
    participant R as Runner
    participant A as desk_agent
    participant T as McpToolset
    participant S as Service Desk server
    R->>A: user turn
    A->>T: get_tools()
    T->>S: tools/list, Bearer agent token
    S-->>T: search_tickets, get_ticket (its scopes)
    A->>T: search_tickets(payments-api, 30)
    T->>S: tools/call
    S-->>T: structuredContent, Module 1 shape
    T-->>A: number_desk_evidence numbers each ticket
```

---

## Part 1 — Serve over streamable HTTP and probe it (5 min)

The server runs two ways (guide §5.1): `--stdio` for one local host, and streamable HTTP for everyone else. The
notebook started the HTTP one with `desk_lab.start_server()`, which gives the server its own ticketing API key in its
environment only. If you prefer terminals:

```bash
# (terminal 1) from labs/module-06: the mock ticketing API
uvicorn ticketing_api:app --port 8081
# (terminal 2) catalogue database, lab IdP key pair, then the server with its own API key
python -c "from service_desk_mcp import catalogue; catalogue.build()"
python -c "import lab_idp; lab_idp.key_pair()"
export TICKETING_API_KEY=$(python -c "import json; print(json.load(open('outputs/ticketing_keys.json'))['service-desk-mcp'])")
python -m service_desk_mcp.server
```

Probe it the way a load balancer, an attacker and a client would:

```python
# (notebook)
health = httpx.get(desk_lab.HEALTH).json()
no_token = httpx.post(desk_lab.DESK_URL, json=init, headers=headers)
evil = httpx.post(desk_lab.DESK_URL, json=init,
                  headers={**headers, "authorization": f"Bearer {agent_token}", "origin": "https://evil.example"})
good = httpx.post(desk_lab.DESK_URL, json=init, headers={**headers, "authorization": f"Bearer {agent_token}"})
```

**Expected** (deterministic):

```text
GET  /health                      -> {'status': 'ok', 'server': 'service-desk', 'version': '1.0.0'}
POST /mcp, no token               -> 401 Bearer
POST /mcp, Origin: evil.example   -> 403
POST /mcp, agent token            -> 200
✅ Part 1 checks passed
```

| Probe | Result | The setting behind it |
| ----- | ------ | --------------------- |
| `/health` | 200, no data | `custom_route`: FastMCP never authenticates custom routes, so they must not return data |
| No token | 401, `WWW-Authenticate: Bearer` | `mcp.auth = token_verifier()` |
| Hostile `Origin` | 403 | `host_origin_protection=True`: stops DNS rebinding from a browser; opt-in in FastMCP |
| Agent token | 200 | Signed by the lab IdP, issuer and expiry in order |

Then list the tools as two different callers. With the **reference solution**:

```text
service-desk-agent   sees ['get_ticket', 'search_tickets']
vscode-eng-104       sees ['create_ticket', 'get_ticket', 'search_tickets', 'update_ticket']
```

> **Notice what the starter shows.** With your starter `server.py`, both callers also list `escalate_ticket`: that tool
> has no scope check yet, so any valid token can see it. That is deliberate, and Lab 03 Part 2 fixes it.

> **Common trap:** Assuming a stdio server enforces its scopes. FastMCP skips component auth checks on stdio, by design:
> there are no tokens, and whoever started the process is the caller. Without `mcp.enable(tags={"read"}, only=True)`
> the stdio server would offer every write tool to anyone who can launch it (Part 4).

## Part 2 — Replace the import: the agent reaches tickets only through the server (5 min)

Two files make the change (guide §5.2). `desk_mcp.py` is one toolset that connects with **the agent's own token**;
`agent_m06.py` removes the native `search_tickets` and adds it:

```python
# service_desk_agent/desk_mcp.py
def service_desk_toolset() -> McpToolset:
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=DESK_URL,
            headers={"Authorization": f"Bearer {os.environ['DESK_MCP_TOKEN']}"},   # the agent's own identity
            timeout=10,
        ),
        tool_filter=DESK_TOOLS,            # ["search_tickets", "get_ticket"]: read-only, POL-004
    )
```

```python
# service_desk_agent/agent_m06.py
native = [t for t in ci_agent.tools if getattr(t, "__name__", None) != "search_tickets"]   # the import goes
desk_agent = ci_agent.clone(update={"tools": [*native, service_desk_toolset()],
                                    "after_tool_callback": number_desk_evidence, ...})
```

In the notebook the token is minted into the kernel's environment and never printed. In real work it comes from the
shell: `export DESK_MCP_TOKEN=$(python lab_idp.py service-desk-agent tickets:read)`; never from `.env`.

**Expected:**

```text
Module 5 agent, 8 tools: ['McpToolset', 'PreloadMemoryTool', 'recall_team_conventions', 'run_diagnostic', 'save_incident_note', 'search_changes', 'search_knowledge', 'search_tickets']
Module 6 agent, 8 tools: ['McpToolset', 'McpToolset', 'PreloadMemoryTool', 'recall_team_conventions', 'run_diagnostic', 'save_incident_note', 'search_changes', 'search_knowledge']
preflight, the tools the server offers this agent: ['get_ticket', 'search_tickets']
```

The count is the same because one toolset replaces one function; the model sees one more tool, `get_ticket`, because a
toolset expands into the server's tools. The agent's last direct ticketing import is gone.

A toolset that cannot connect is **dropped silently** by ADK, and the agent runs without it, so the preflight turns
that into a start-up failure. Break it on purpose with a valid token that lacks `tickets:read`:

**Expected:**

```text
RuntimeError: Service Desk MCP server is missing ['get_ticket', 'search_tickets']: check DESK_MCP_URL and the token's scopes
```

| Misconfiguration | `preflight(service_desk_toolset())` |
| ---------------- | ----------------------------------- |
| A valid token without `tickets:read` | `RuntimeError: Service Desk MCP server is missing …` (this lab: the server hides the tools) |
| A token for another server (Lab 03 Part 1, once the audience check exists) | `ConnectionError: Failed to create MCP session …` (the server answered 401) |

> **Common trap:** Moving the token into `header_provider` and keeping the preflight. ADK calls `header_provider` only
> when it has a context, which `get_tools()` at start-up does not, so the request goes out unauthenticated and the
> preflight fails with a 401. Use connection `headers` for the agent's own identity; use `header_provider` for per-user
> tokens taken from session state during a run.

## Part 3 — Keep the agent's contract: number the server's results as evidence (5 min)

The server returns Module 1's result shape as `structuredContent`, so Module 3's grader and citation self-check can
stay as they are, **if** the callback hands them the structured result. Open `service_desk_agent/agent_m06.py` and find
`TODO (Lab 02 Part 3)` in `number_desk_evidence`:

1. an MCP error (`"error"` in the response, or `isError`) becomes `{"status": "error", "error_message": …[:500]}`;
2. a success's `structuredContent` goes to `grade_and_number`, so each ticket gets a cite number and `tickets` evidence.

Until you do, Module 5's adapter numbers these results as generic `github …` live evidence. Ask the H1 question:
`Has payments-api had a rollout stuck like INC-2041 before? Look back 30 days.`

**Representative output** (offline stand-in; Gemini's wording will differ, and it also calls `get_ticket`):

```text
   → search_tickets({"service": "payments-api", "days": 30})
   ← search_tickets: 3 tickets ["INC-2041[1]", "INC-2017[2]", "INC-1964[3]"]
   → search_knowledge({"query": "rollout"})
   ← search_knowledge: 0 chunks []; grading={'kept': 0, 'dropped': 5}; next_step='Nothing relevant. Rewrite the search onc'

Yes: DEP-8812 rollout stuck: pods never become ready, open, opened 2026-11-28 (INC-2041 [1]).

Sources:
[1] INC-2041 (tickets, queried 2026-11-28T07:40:00+00:00)
```

The check asserts what is deterministic: the agent called the server's `search_tickets`, and the Sources footer says
`(tickets,` not `(live,`. It also feeds the callback a fake `isError` result and expects `{"status": "error",
"error_message": "No ticket INC-9999"}`. **Expected:** `✅ Part 3 checks passed: the grader and the citations work unchanged`.

| What changed for the agent | What did not |
| -------------------------- | ------------ |
| One import removed, one toolset added, one callback | Grading, citations, the self-check, the answer format |

> **Common trap:** Changing the server's result shape "because MCP can do better". The parity test from Lab 01 exists
> so that the agent's contract is a tested promise, not a hope.

## Part 4 — An IDE host: VS Code (10 min)

`.mcp.json` (guide §5.3) has two entries for this server:

```json
"service-desk":       { "type": "http", "url": "http://127.0.0.1:8765/mcp",
                        "headers": { "Authorization": "Bearer ${DESK_MCP_TOKEN}" } },
"service-desk-local": { "type": "stdio", "command": "python", "args": ["-m", "service_desk_mcp.server", "--stdio"],
                        "env": { "TICKETING_API_KEY": "${TICKETING_READ_KEY}" },
                        "tools": ["search_tickets", "get_ticket"] }
```

**With VS Code** (the trainer demonstrates; do it yourself if you have it). Export an engineer's token in the shell
you start VS Code from, open the folder, and select `service-desk` under **MCP Servers**:

```bash
# (terminal) from labs/module-06: tokens are secrets, so they stay in this shell
export DESK_MCP_TOKEN=$(python lab_idp.py vscode-eng-104 tickets:read tickets:write)
code .
```

In the Chat view ask: *"Open a P3 ticket for orders-api: checkout p95 above 2 s since 07:10 after DEP-8807."* VS Code
shows the `create_ticket` call and its arguments for your approval before it runs.

**In the notebook**, the same host steps run as code, so you can see exactly what the server does:

```python
# (notebook)
async with desk_lab.desk("vscode-eng-104", "read", "write") as vscode:
    print("tools offered:", sorted(t.name for t in await vscode.list_tools()))
    created = (await vscode.call_tool("create_ticket", {...})).structured_content["ticket"]
    entry = json.loads((await vscode.read_resource("catalogue://services/orders-api"))[0].text)
    policy = (await vscode.read_resource("policy://POL-004"))[0].text
```

**Expected** with the reference solution (ticket numbers depend on how many you created):

```text
tools offered: ['create_ticket', 'get_ticket', 'search_tickets', 'update_ticket']
created: {'id': 'INC-2042', 'priority': 'P3', 'status': 'open', 'created_by': 'service-desk-mcp'}
resource catalogue://services/orders-api -> {'name': 'orders-api', 'owner_team': 'commerce-core', 'tier': 'tier-1', 'latest_deployment': 'DEP-8807', 'oncall': 'eng-117'}
resource policy://POL-004 -> # POL-004: Service desk automation is read-only
```

Then the agent's identity finds the engineer's ticket with `get_ticket`, and you read the audit log:

```text
{"caller": "service-desk-agent", "tool": "search_tickets", "args": {"service": "payments-api", "days": 30}, "outcome": "ok"}
{"caller": "vscode-eng-104", "tool": "create_ticket", "args": {"service": "orders-api", "title": "Checkout p95 above 2 s ...
{"caller": "service-desk-agent", "tool": "get_ticket", "args": {"ticket_id": "INC-2042"}, "outcome": "ok"}
```

Two things to notice. The ticket's `created_by` is `service-desk-mcp`, because the API only knows the server: **the audit
log is what ties a new ticket to a person**. And with the starter `audit.py` the log line holds the ticket's title
in full: Lab 03 Part 3 fixes that.

Last, the stdio entry. It runs with the read-only key and no tokens:

```text
stdio offers: ['get_ticket', 'search_tickets']
create_ticket over stdio -> Unknown tool: 'create_ticket'
✅ Lab 02 checks passed
```

| Entry | Caller identity | Tools | Credential to the ticketing API |
| ----- | --------------- | ----- | ------------------------------- |
| `service-desk` | The engineer's token | 4 with the reference solution (read + write) | The server's own key, on the server |
| `service-desk-local` | The OS user who started it | 2 (read) | A read-only key in the engineer's environment |

> **Enterprise reality:** Neither host should hold a long-lived token in a file: `${DESK_MCP_TOKEN}` is read from the
> environment. In production the host gets its token from an OAuth flow (guide §7.1) and nobody copies tokens at all.
> Gemini CLI reads the same remote entry from `.gemini/settings.json` (`httpUrl` and `headers`).

---

## Checkpoint questions

<details>
<summary>1. The hostile-origin request carried a valid token and still got a 403. Why is that the right behaviour?</summary>

A browser page on another origin can make requests to `127.0.0.1` on a developer's machine (DNS rebinding) and may be able
to attach a token it obtained. Validating `Origin` and `Host` rejects those requests before authentication matters. The MCP
specification requires `Origin` validation; FastMCP makes it opt-in, so `host_origin_protection=True` is a line you must write.
</details>

<details>
<summary>2. ADK silently ran the agent without its toolset when the token was wrong. What is the production fix?</summary>

Run a preflight at start-up that lists the tools the server offers this identity and compares them with what the agent
needs, and fail the deployment if any are missing. Without it, the first symptom is an agent that answers "I have no ticket
tool" in production. Module 12 turns the same check into an alert.
</details>

<details>
<summary>3. Why does the answer still cite tickets as <code>tickets</code> when the data now comes from a server?</summary>

Because the server returns Module 1's result shape as `structuredContent` and your callback passes it to `grade_and_number`,
which keys on the tool name. Nothing downstream knows the data moved. The Lab 01 parity test is what keeps that true.
</details>

<details>
<summary>4. The new ticket's <code>created_by</code> is <code>service-desk-mcp</code>, not the engineer. Is that a problem, and what would you do?</summary>

It is a known limit of a shared service account: the ticketing API knows only the server. The audit log records the engineer's
client ID for every call, and `update_ticket` writes it as the note's author. In production you would join audit lines to
traces by request ID (Module 12), or have the API accept an acting-user header from a trusted server.
</details>

<details>
<summary>5. The stdio entry lists two tools while HTTP lists four. Where is that decided, and what would break it?</summary>

`main()` calls `mcp.enable(tags={"read"}, only=True)` for `--stdio`, because scope checks do not run without a token. If someone
removed that line, anyone able to launch the process would be offered the write tools. The read-only API key in `.mcp.json` is the
second line of defence: even then the ticketing API would refuse a write.
</details>

---

## Clean up

Keep `desk_mcp.py`, `agent_m06.py` and `.mcp.json`: Lab 03 secures, locks and reviews this server. The notebook stops
the processes it started; `outputs/` is git-ignored.

**Next:** [Lab 03 — Secure the server and review it before you commit](lab-03-secure-and-review-the-server.md)
