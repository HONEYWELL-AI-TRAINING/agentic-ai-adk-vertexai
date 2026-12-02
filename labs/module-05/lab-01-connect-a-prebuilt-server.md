# Lab 01 — Connect the agent to a prebuilt MCP server

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~35 minutes |
| **Covers** | H1 (use case) · H2 Steps 1–3 (connect the toolset, inspect the traffic, wire the agent) |
| **Guide sections** | §1 · §2.1 · §3.1–§3.3 · §4.1–§4.2 · §5.1–§5.5 · §6.4 · §8.1–§8.2 |
| **Notebook** | [`notebooks/lab-01-connect-a-prebuilt-server.ipynb`](notebooks/lab-01-connect-a-prebuilt-server.ipynb) · solution in [`solutions/`](solutions/lab-01-connect-a-prebuilt-server.ipynb) |
| **You will need** | The Module 3 labs (this folder holds their reference package). No GitHub token: `GITHUB_MCP=standin` is the default. Node.js 22.23+ for the MCP Inspector cells (skipped without it). |

## Learning objectives

By the end of this lab you will be able to:

1. Explain the N × M problem with the use case, and say what "no custom integration code" leaves for you to write.
2. Connect a prebuilt MCP server to an ADK agent with `McpToolset`, and count what each control layer lets through.
3. Read an MCP session on the wire: the handshake, `tools/list`, `tools/call`, and what the model will see.
4. Swap stdio for streamable HTTP and show that only the pipe changes.
5. Adapt MCP results to the agent's evidence contract, so CI status is cited like any other source.
6. Detect a toolset that failed to load, which ADK otherwise skips without telling the user.

---

## Part 1 — The use case: an agent that cannot see CI (8 min)

07:40 UTC, Saturday 28 November. DEP-8812's rollout is stalled, and the engineer asks: "Did CI for last
night's payments-api deployment fail, and why?" (guide §1). Module 3's Solution Build routes across the
knowledge base, change records, tickets and live diagnostics. None of them is CI.

```python
# (notebook)
from service_desk_agent import agent_m03

before = await m5.ask(agent_m03.build_app())
```

**Expected (offline stand-in):**

```text
   → search_tickets({"service": "payments-api"})
   ← search_tickets: 2 tickets ["INC-2041[1]", "INC-2017[2]"]
   → run_diagnostic({"service": "payments-api", "check": "pipeline"})
   ← run_diagnostic: [3] Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness pro...

Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s,
and container start-up takes 41 s (DEP-8812 [3], INC-2041 [1]). Next step: compare the failing
deployment's settings with the last good release.
✅ Module 3's agent has no CI tool: it answers from diagnostics and tickets, and cannot name a run or a job
```

The diagnosis is right, but it cannot name the failed run, the job or the step, or quote the job's log.
Adding that by hand means a GitHub client, auth, pagination, retries and a log download, written again
for every host: the agent, VS Code and Gemini CLI. That is the **N × M problem** (guide §2.1).

**Trainer demo (5 min, guide §8.1).** The same GitHub server, configured once, in three hosts:

| Host | Configuration | What to point out |
| ---- | ------------- | ----------------- |
| VS Code | The workspace's `.mcp.json` (`mcpServers`, guide §5.1) | Three tools offered, not 46; each call asks for approval |
| Gemini CLI | `.gemini/settings.json` in this folder (`includeTools`, `trust: false`, guide §5.2) | `/mcp` lists the server and its tools |
| The agent | `adk web` from `labs/module-05` | Three MCP calls, three cite numbers, a Sources footer (after Part 4) |

---

## Part 2 — Connect the toolset (Step 1, 7 min)

`service_desk_agent/ci_mcp.py` (given, guide §5.3) has no GitHub code. It chooses **which server, which
tools and which credential**:

| `GITHUB_MCP` | Server | Transport | Credential |
| ------------ | ------ | --------- | ---------- |
| `standin` (default without a token) | `ci_standin_server.py`, this folder | stdio | None |
| `docker` | `ghcr.io/github/github-mcp-server:v2.3.0`, pinned | stdio, a container per session | `GITHUB_PAT`, passed explicitly in `env` |
| `remote` | `https://api.githubcopilot.com/mcp/x/actions/readonly` | streamable HTTP | `GITHUB_PAT` as a bearer token |

The stand-in serves the real server's tool definitions and honours the same `GITHUB_TOOLSETS` and
`GITHUB_READ_ONLY` settings, so you can measure each control layer without a token:

```python
# (notebook)
layers = {
    "server defaults (no settings)": await offered(standin()),
    "GITHUB_TOOLSETS=actions": await offered(standin(GITHUB_TOOLSETS="actions")),
    "  + GITHUB_READ_ONLY=1": await offered(standin(GITHUB_TOOLSETS="actions", GITHUB_READ_ONLY="1")),
    "actions + tool_filter=CI_TOOLS": await offered(standin(GITHUB_TOOLSETS="actions"), ci_mcp.CI_TOOLS),
}
```

**Expected:**

```text
server defaults (no settings)     46 tools   CI tools: False  actions_run_trigger: False
GITHUB_TOOLSETS=actions            4 tools   CI tools: True   actions_run_trigger: True
  + GITHUB_READ_ONLY=1             3 tools   CI tools: True   actions_run_trigger: False
actions + tool_filter=CI_TOOLS     3 tools   CI tools: True   actions_run_trigger: False
GITHUB_MCP=standin: ['actions_get', 'actions_list', 'get_job_logs']
```

| Layer | Where it lives | Protects |
| ----- | -------------- | -------- |
| `GITHUB_TOOLSETS=actions` | Server configuration | Every host: unrelated tools are never offered |
| `GITHUB_READ_ONLY=1` | Server configuration | Every host: `actions_run_trigger` (re-run, cancel, delete logs) disappears |
| `tool_filter=CI_TOOLS` | This agent's `McpToolset` | This agent, even when someone loosens the server's settings |
| The token's permissions | GitHub | Everything: the only layer that is an authorisation boundary (guide §6.1) |

Two surprises worth saying out loud: the defaults offer 46 tools and **none** of the CI ones, and
`ci_mcp.py` uses the server setting and the client filter together on purpose. The last line is
`preflight` (guide §5.5): the start-up check you will need in Part 4.

> **Common trap:** Exporting `GITHUB_PAT` and expecting the stdio server to see it. The MCP SDK passes a
> server only `HOME`, `LOGNAME`, `PATH`, `SHELL`, `TERM` and `USER`, plus what you put in `env`. That is
> why `ci_mcp.py` passes the token explicitly (guide §5.3).

---

## Part 3 — Inspect the traffic (Step 2, 10 min)

MCP Inspector is the protocol's own client: it shows the descriptions the model will read and the raw
JSON of each call, unfiltered by any model (guide §6.4). Open its web UI:

```bash
# (terminal) - from labs/module-05, with the course venv active
npx @modelcontextprotocol/inspector@2.17.0 --config .mcp.json      # http://localhost:6274
```

Pick `ci-standin`, read each tool's description and schema, call `actions_list` with
`list_workflow_runs`, then `list_workflow_jobs` for the failed run, and find both in the history. The
web UI starts **every** entry in `.mcp.json`: skip `github-ci` and `github-remote` without a token, and
leave `status-page` for Lab 02.

The notebook does the same through the Inspector's CLI:

```python
# (notebook)
listing = m5.inspector("--server", "ci-standin", "--method", "tools/list", "--format", "json")
```

**Expected (needs Node.js):**

```text
actions_get    readOnlyHint=True  description  166 chars  params ['method', 'owner', 'repo', 'resource_id']
actions_list   readOnlyHint=True  description  177 chars  params ['method', 'owner', 'page', 'perPage', 'repo', 'resource_id', 'workflow_jobs_filter', 'workflow_runs_filter']
get_job_logs   readOnlyHint=True  description  236 chars  params ['failed_only', 'job_id', 'owner', 'repo', 'return_content', 'run_id', 'tail_lines']
```

Then one session by hand, with `wiretap.py` between client and server recording every message:

```mermaid
sequenceDiagram
    participant C as ClientSession (notebook)
    participant W as wiretap.py
    participant S as ci_standin_server.py
    C->>W: initialize (2025-11-25)
    W->>S: initialize
    S-->>C: capabilities, instructions
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: 3 tools
    C->>S: tools/call actions_list (list_workflow_runs)
    S-->>C: runs
    C->>S: tools/call actions_list (list_workflow_jobs)
    S-->>C: jobs
    Note over W: every line appended to<br/>outputs/traffic-session.jsonl
```

**Expected:**

```text
protocol: 2025-11-25 | server: github-ci-standin v2.3.0-standin
instructions: The GitHub MCP Server provides tools to interact with GitHub platform. Tool selection guidance: 1. Use 'list_* ...

failed run 88120412 (#412) 'DEP-8812 payments-api release', ended 2026-11-28T01:10:47Z
  build           success
  contract-tests  success
  rollout         failure  kubectl rollout status --timeout=15m

--- what crossed the wire (outputs/traffic-session.jsonl) ---
  0.002s → initialize (request, id=1) protocolVersion=2025-11-25 client=mcp
  0.409s ← result id=1: protocolVersion=2025-11-25 server=github-ci-standin v2.3.0-standin capabilities=['tools']
  0.410s → notifications/initialized (notification)
  0.410s → tools/list (request, id=2)
  0.411s ← result id=2: 3 tools ['actions_get', 'actions_list', 'get_job_logs']
  0.412s → tools/call (request, id=3) actions_list {"method": "list_workflow_runs", "owner": "training-org", ...}
  0.413s ← result id=3: isError=False, 2,092 chars of text
  0.414s → tools/call (request, id=4) actions_list {"method": "list_workflow_jobs", ...}
  0.415s ← result id=4: isError=False, 2,439 chars of text
```

Timings vary; the sequence does not. Answer these for your write-up:

| Question | Where to look |
| -------- | ------------- |
| Which parts of a tool definition does the model read? | `tools/list`: name, description, `inputSchema` (the annotations guide the host, guide §3.2) |
| What else does the server put in front of the model? | `instructions` in the `initialize` result |
| Which part of a job's log answers the CI question? | The tail: the failed step and the error lines, which is why the agent asks for `tail_lines=40` |
| Which protocol era did this session use? | `protocolVersion=2025-11-25`: the legacy handshake (guide §3.3) |

Last, the transport (guide §4.1). The same server over streamable HTTP:

```python
# (notebook)
async with m5.http_server(8765, GITHUB_TOOLSETS="actions", GITHUB_READ_ONLY="1") as url:
    async with streamable_http_client(url) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            http_init = await session.initialize()
```

**Expected:**

```text
http://127.0.0.1:8765/mcp: protocol 2025-11-25, tools ['actions_get', 'actions_list', 'get_job_logs']
```

Same messages, different pipe: the host starts a stdio server itself, while an HTTP server is already
listening and may be shared. That is the choice between `docker` and `remote` in `ci_mcp.py`.

---

## Part 4 — Wire the agent, then make MCP results evidence (Step 3, TODO, 10 min)

`agent_m05.py` (given, guide §5.3) clones Module 3's agent with the GitHub toolset and a CI routing rule,
and keeps Module 3's self-check. First run it with Module 3's callback, `grade_and_number`:

**Expected:**

```text
   → actions_list({"method": "list_workflow_runs", "owner": "training-org", "repo": "payments-api", "perPage": 5})
   ← actions_list: {"content": [{"type": "text", "text": "{\"total_count\":3,\"workflow_runs\":[{\"id\":88...
   → actions_list({"method": "list_workflow_jobs", ..., "resource_id": ...)
   → get_job_logs({"owner": "training-org", "repo": "payments-api", "run_id": 88120412, "failed_only": true, ...)
   ⟲ REVISE (brief to the agent): self-check failed: DEP-8812 appears in no evidence

Jobs build and contract-tests passed; the rollout job failed at step "kubectl rollout status --timeout=15m".
Its log shows start-up taking 41.0s, then the readiness probe timing out, then the deployment exceeding
its progress deadline. Next step: ...
✅ MCP results carry no cite numbers, so the answer has no CI sources
```

The model received the CI results as MCP's `CallToolResult` (`content`, `isError`), not the toolkit's
`{"status": ...}` contract. `grade_and_number` skipped them, they got no cite numbers, and the self-check
removed the claim it could not support: the run itself (guide §5.4).

```mermaid
flowchart LR
    MT["McpTool result<br/>content, isError"] --> CB{"number_evidence"}
    NT["Native tool result<br/>status: success"] --> CB
    CB -->|"MCP error"| ER["status: error<br/>error_message"]
    CB -->|"MCP success"| EV["live evidence [n]<br/>last 4,000 chars"]
    CB -->|"native"| GR["Module 3<br/>grade_and_number"]
    EV --> L["temp:evidence"]
    GR --> L
    L --> V["verify_answer"]

    style MT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style NT fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CB fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style ER fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style EV fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style V fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

Complete the `TODO` in `service_desk_agent/mcp_evidence.py` (the `%%writefile` cell):

| `number_evidence` must | Why |
| ---------------------- | --- |
| Pass native tools to `grade_and_number` | Given in the starter |
| Turn `{"error": ...}` (ADK) and `isError: true` (the server) into `{"status": "error", "error_message": ...}` | The Module 3 rules already tell the model to read `error_message` and fix its arguments once |
| Keep the last `MAX_CHARS` (4,000) characters of a long result, prefixed `[truncated]` | A job log can be megabytes; its failure is at the end (Module 2 §5.3) |
| Record a success as `live` evidence, `github <tool>(<key args>)`, with its retrieval time | The Sources footer must say what was read and when |
| Return `{"status": "success", "cite": ..., "result": ...}` | The model cites the number; the self-check verifies it |

The check cell calls your function with a real `get_job_logs` tool from the stand-in:

```text
✅ Part 4 checks passed: github get_job_logs(repo="payments-api", run_id="88120412")
```

Then the Solution Build. **Representative output** (the stand-in's wording; Gemini's differs):

```text
CI agrees with the stall: run 412 of the deploy workflow (DEP-8812 payments-api release, commit 3f9c2e1)
failed at 01:10 UTC [1]. Jobs build and contract-tests passed; the rollout job failed at step
"kubectl rollout status --timeout=15m" [2]. Its log shows start-up taking 41.0s, then the readiness probe
timing out, then the deployment exceeding its progress deadline [3]. Next step: compare the readiness
probe timeout with the start-up time before anyone re-runs the job; my tools are read-only (POL-004).

Sources:
[1] github actions_list(method="list_workflow_runs", repo="payments-api") (live, retrieved 2026-11-28T07:40:00+00:00)
[2] github actions_list(method="list_workflow_jobs", repo="payments-api", resource_id="88120412") (live, retrieved 2026-11-28T07:40:00+00:00)
[3] github get_job_logs(repo="payments-api", run_id="88120412") (live, retrieved 2026-11-28T07:40:00+00:00)
```

Record what the agent itself sent: the next cell starts its GitHub server through `wiretap.py`.

**Expected (stand-in):**

```text
  0.003s → initialize (request, id=1) protocolVersion=2025-11-25 client=google-adk
  0.397s → tools/list (request, id=2)
  0.398s ← result id=2: 3 tools ['actions_get', 'actions_list', 'get_job_logs']
  0.439s → tools/call (request, id=3) actions_list {"method": "list_workflow_runs", ...}
  0.482s → tools/call (request, id=4) actions_list {"method": "list_workflow_jobs", ...}
  0.529s → tools/call (request, id=5) get_job_logs {"owner": "training-org", ..., "tail_lines": 40}
  0.530s ← result id=5: isError=False, 2,003 chars of text
3 tools/call and 1 tools/list: ADK lists a server's tools once per turn, then calls them
```

One `tools/list` per turn matters in Lab 02: a server that changes its tools reaches the model on the
next turn, not at the next deployment (guide §6.3).

Last, the failure nobody sees. A toolset whose server does not start (Docker down, a bad token):

**Expected:**

```text
   → search_tickets({"service": "payments-api"})
   → run_diagnostic({"service": "payments-api", "check": "pipeline"})

Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: ...

log: Agent ci_agent_blind will run without the tools from toolset McpToolset, which failed to load: Failed to create MCP session: ...
preflight: ConnectionError Failed to create MCP session: Failed to create MCP session: Connection closed
✅ the agent answered without CI, as though it did not exist: only the log says otherwise
```

ADK runs the agent without a toolset that failed to load, and the answer reads as though CI did not
exist. `preflight` turns that into a failed start-up (guide §5.5).

> **Production baseline:** Define the `McpToolset` synchronously at module level (as `agent_m05.py` does),
> pin the server version, run `preflight` at start-up, and alert on the "will run without the tools" log
> line. Module 12 turns it into a metric.

---

## Checkpoint questions

<details>
<summary>1. "No custom integration code" — so what did you write?</summary>

A connection (which server, version and credential), an allow-list, a result adapter and a preflight.
The server removed the GitHub client, not the integration work: choosing, scoping and adapting a
server is still engineering (guide §2.2, §8.1).
</details>

<details>
<summary>2. Why does `ci_mcp.py` set `GITHUB_READ_ONLY=1` and also pass a `tool_filter`?</summary>

They protect different things. The server setting removes write tools for every host that starts the
server that way; the client filter protects this agent even if someone changes the server's settings or
a new release adds tools. Neither is an authorisation boundary: the token's permissions are.
</details>

<details>
<summary>3. The CI results reached the model in Part 4's first run. Why could the answer not cite them?</summary>

They arrived as MCP's `CallToolResult`, not the toolkit's `{"status": "success"}` contract, so Module 3's
callback skipped them and gave them no cite numbers. The self-check then rejected the claims that
depended on them. The adapter converts at the boundary, in the same callback slot.
</details>

<details>
<summary>4. What changes, and what does not, when you move from stdio to streamable HTTP?</summary>

The JSON-RPC messages, tools and results are identical. What changes is who starts the server (the host
for stdio; it is already listening for HTTP), how it authenticates (process environment vs HTTP
headers), and how it scales (one process per client vs load-balanced and shared).
</details>

<details>
<summary>5. In production, Docker is down when the agent starts. What does the user see, and what should happen instead?</summary>

Without a preflight, the user gets a confident answer built from the other tools, with no hint that CI
was never consulted; only a log line records it. With `preflight`, the deployment or readiness check
fails before any user is served, and the alert names the missing server.
</details>

---

## Clean up

Keep `service_desk_agent/mcp_evidence.py`: Lab 02 and the Solution Build use it. Keep
`outputs/traffic-agent.jsonl` too; Lab 02's risk note quotes it. Everything else in `outputs/` can go.

**Next:** [Lab 02 — Review the server before you trust it](lab-02-review-before-you-trust.md)
