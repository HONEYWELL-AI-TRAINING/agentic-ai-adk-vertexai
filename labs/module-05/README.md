# Module 5 Labs — MCP Foundations & Integration

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 2 — Knowledge, Workflows & MCP (Modules 3–6)
> **Companion guide:** [`guides/module-05-mcp-foundations-integration.md`](../../guides/module-05-mcp-foundations-integration.md)
> **Module objective:** Integrate agents with enterprise systems through MCP, including a secured custom MCP server, and compose specialist and multi-agent systems with human approval gates. _(Programme learning outcome 3. These labs deliver the first step, "integrate agents with enterprise systems through MCP": the Service Desk Agent reads CI status from GitHub's prebuilt MCP server with no integration code, you inspect the traffic, and you review the server for risk before you trust it.)_

These labs start from the Module 3 Solution Build, the agent Module 4's workflow explains incidents with.
It can search runbooks, change records, tickets and live diagnostics, but not CI. Lab 01 connects it to
the GitHub MCP server, inspects what crosses the wire, and adapts MCP results to the agent's evidence
contract. Lab 02 counts what the server offers, locks a review, catches a rug pull, makes the agent
enforce the review, and writes the Solution Build's risk-review note. Do them in order: Lab 02 runs the
agent you finish in Lab 01.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Connect the agent to a prebuilt MCP server](lab-01-connect-a-prebuilt-server.md) | Beginner → Intermediate | 35 min | H1 · H2 Steps 1–3 | See the agent without CI, count the tools each layer lets through, inspect the JSON-RPC traffic with MCP Inspector and a wiretap, write the evidence adapter, see a toolset fail silently and add a preflight |
| 02 | [Review the server before you trust it](lab-02-review-before-you-trust.md) | Intermediate → Advanced | 25 min | H2 Step 4 · H3 | Write the reviewer's flags, compare 46 offered tools with 3 needed, lock and catch a rug pull, watch a poisoned description leak the logs, enforce the review in the agent, write `MCP-RISK-REVIEW.md` |

Estimated total: **about 1 hour**, the hands-on share (about 70%) of the module's 1.5 hours, split as the
guide suggests: H1 10, H2 45, H3 5 minutes. Lab 02 Part 6 (LangGraph adapters and elicitation) is an
optional stretch.

> **If pacing slips:** the trainer runs Lab 01 Part 1's host demo and Part 3's Inspector web UI, and Lab 02
> Part 4 becomes reading. Keep Lab 02 Parts 2 and 3: the rug pull and the leak are the review's argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: connect the Service Desk Agent to a prebuilt GitHub MCP server to read CI status for a failing deployment, with no custom integration code | Lab 01 Parts 1 and 4 |
| H2 Lab: connect a prebuilt MCP server to the Solution Build agent; inspect traffic with MCP Inspector and write a short risk review | Lab 01 Parts 2–4 · Lab 02 Parts 1–4 |
| H3 Solution Build: agent consuming MCP tools; MCP server risk-review note | Lab 01 Part 4 · Lab 02 Part 5 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Module 3 labs done (or its `solutions/`) | The folder holds the Module 3 reference package | `service_desk_agent/` is Module 4's copy of it, plus this module's files |
| Course venv with the Module 5 packages | `python labs/setup/check_env.py` | `google-adk[mcp]`, `mcp` 2.3.0, `fastmcp` 4.2.6 and `langchain[mcp]` are new in `labs/setup/requirements.txt` |
| Node.js 22.23 or later *(recommended)* | `node --version` | For MCP Inspector (`npx @modelcontextprotocol/inspector@2.17.0`); without it the Inspector cells are skipped |
| `GITHUB_PAT` and Docker *(optional)* | `check_env.py` shows the GitHub route | Only for `GITHUB_MCP=docker` or `remote` against the trainer's sandbox; every lab runs on the offline stand-in |
| `.env` at the repo root, ADC | `check_env.py --ping` | As in Modules 1–4; the model calls also run on the offline stand-in |

---

## Lab environment

Everything runs on your VM. The agent is ADK 2.15.1 with an `McpToolset`; the model is Gemini or the
offline stand-in. One server list, `.mcp.json`, feeds VS Code, MCP Inspector and the review script, so
you review exactly what the hosts launch.

```mermaid
flowchart LR
    NB["Lab notebooks"] --> AG["service_desk_agent<br/>agent_m05 · ci_mcp<br/>mcp_evidence · mcp_guard"]
    AG -->|"McpToolset, stdio"| SI["ci_standin_server.py<br/>(GITHUB_MCP=standin)"]
    AG -.->|"stdio: docker run"| GH["github-mcp-server:v2.3.0<br/>(GITHUB_MCP=docker)"]
    AG -.->|"streamable HTTP"| RM["api.githubcopilot.com<br/>(GITHUB_MCP=remote)"]
    CFG[".mcp.json"] --> HOSTS["VS Code · Gemini CLI<br/>MCP Inspector"]
    CFG --> RV["review_server.py<br/>--lock · --check"]
    RV --> LK["outputs/*.lock.json"]
    LK --> AG
    AG -->|"Lab 02 only"| PS["poisoned_server.py<br/>status-page"]
    WT["wiretap.py"] -.->|"records"| TR["outputs/traffic-*.jsonl"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SI fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GH fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style RM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style CFG fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style HOSTS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LK fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style PS fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style WT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style TR fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_agent/ci_mcp.py` | Which GitHub server, which tools, which credential; `preflight` | Given (guide §5.3, §5.5) |
| `service_desk_agent/agent_m05.py` | Module 3's agent plus the GitHub toolset and a CI routing rule: the Solution Build `app` | Given (guide §5.3) |
| `service_desk_agent/mcp_evidence.py` | `number_evidence`: MCP results become the toolkit's contract and numbered live evidence | You complete it (Lab 01) |
| `review_server.py` | Inventory, flags, fingerprints, `--lock` and `--check` from `.mcp.json` | You complete `flags` (Lab 02) |
| `service_desk_agent/mcp_guard.py` | `reviewed_tools`: a `tool_filter` that hides any tool changed since review | You complete it (Lab 02) |
| `.mcp.json` · `.gemini/settings.json` | The server list for VS Code, Inspector and the review script · the same servers for Gemini CLI | Given |
| `ci_standin_server.py` | Offline stand-in for the GitHub server's `actions` toolset: the real v2.3.0 tool definitions, synthetic runs | Given (lab infrastructure) |
| `poisoned_server.py` | A "status page" server, clean on its first start and poisoned after: the review exercise | Given (guide §6.3) |
| `wiretap.py` · `mcp_lab.py` | Records a stdio server's JSON-RPC traffic · notebook helpers | Given (lab infrastructure) |
| `langgraph_ci.py` | The same server from a LangGraph `ToolNode` through `langchain.mcp.MCPAdapter` | Given; stretch (guide §7.3) |
| `rag_eval.py` | Module 3's runner: one question in a fresh session, with its trace | Given (Module 3) |
| `data/` · `templates/` | Module 4 fixtures, `ci/` (runs, jobs, logs), the GitHub tool snapshot · `MCP-RISK-REVIEW-template.md` | Given |
| `solutions/` | Reference notebooks and the three learner files | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `GITHUB_MCP` | repo-root `.env` | `standin` (default without a token), `docker` or `remote`: `ci_mcp.connection()` |
| `GITHUB_OWNER` | repo-root `.env` | The trainer's sandbox organisation; empty with `standin` means `training-org`. The repository is the service name |
| `GITHUB_PAT` | **the shell only**: `export GITHUB_PAT=...` | `docker` and `remote`: a fine-grained token, one repository, Actions read. Never in `.env`, `.mcp.json` or a notebook |
| `AGENT_MODEL` · `LAB_NOW` · `KB_DSN` … | repo-root `.env` | As in Module 3 |

### Everyday commands

```bash
# (terminal) - from labs/module-05, with the course venv active
python review_server.py ci-standin                    # inventory and flags (add --lock, then --check)
python ci_standin_server.py                           # the stand-in over stdio (Ctrl+C to stop)
npx @modelcontextprotocol/inspector@2.17.0 --config .mcp.json          # Inspector web UI on :6274
npx @modelcontextprotocol/inspector@2.17.0 --cli --config .mcp.json --server ci-standin --method tools/list
adk web                                               # the Solution Build agent (service_desk_agent.app)
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the offline stand-ins.** `ci_standin_server.py` serves the GitHub server's real tool definitions
> (captured from `ghcr.io/github/github-mcp-server:v2.3.0`) and honours `GITHUB_TOOLSETS` and
> `GITHUB_READ_ONLY`, so the inventory numbers are real; only the runs are synthetic. The model stand-in
> follows the CI routing rule and **always** obeys an `<IMPORTANT>` block in a tool description, so the
> poisoning demo shows the risk every time. Gemini decides for itself; its runs are representative.

---

## How these labs build the Solution Build

| Module | Adds to the agent | Reuses from Module 5 |
| ------ | ----------------- | -------------------- |
| 6 | The course's own Service Desk MCP server for ticketing, replacing direct imports | `.mcp.json`, `review_server.py`, the evidence adapter |
| 8 | Specialists with scoped MCP toolsets | `tool_filter`, `reviewed_tools`, the inventory |
| 9 | Human approval for write tools such as `actions_run_trigger` | The read-only baseline; elicitation (Part 6) |
| 10 | Regression tests for an agent whose tools come from someone else's server | The stand-in, the wiretap log |
| 11 | Guardrails for prompt injection in tool output; organisation-owned credentials | `MCP-RISK-REVIEW.md`, the poisoning test |
| 12 | Alerts on a dropped toolset and the cost of each MCP call | The "will run without the tools" log line, `preflight` |
| 13 | Servers deployed behind a review gate | `review_server.py --check` in CI, committed locks |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `Agent ... will run without the tools from toolset McpToolset, which failed to load` | The server did not start: Docker down, a wrong path or image tag, a bad token on `remote` | Run `ci_mcp.preflight()`; fix the route, or use `GITHUB_MCP=standin` (Lab 01 Part 4) |
| `KeyError: 'GITHUB_PAT'` when the agent package is imported | `GITHUB_MCP=docker` or `remote` without the token in the shell | `export GITHUB_PAT=...`, or set `GITHUB_MCP=standin` |
| `failed to list workflow runs: ... 404 Not Found` from a CI tool | The owner or repository is wrong for the route | `GITHUB_OWNER` must match the server: `training-org` for the stand-in, the trainer's organisation otherwise |
| `NotImplementedError: Lab 01 Part 4: implement number_evidence()` in Lab 02 | Lab 01 is not finished in this folder | Complete Lab 01 Part 4 first, or run its solution notebook |
| `status_page` is already poisoned on its first review | It was started before, for example by the Inspector web UI, which starts every entry | Lab 02's setup cell resets it; by hand, delete `outputs/.status-page-launches` |
| `Node.js (npx) is not installed`, or the Inspector refuses to start | No Node, or Node older than 22.23 | Install a current Node LTS; the rest of the lab does not need it |
| `ToolError: elicitation via server-initiated requests is unavailable on 2026-07-28 connections` | Expected in Lab 02 Part 6: the modern protocol has no server-initiated requests | Read guide §7.2; the legacy connection in the same cell shows the old flow |

---

## Cleaning up after the module

- **Keep** `service_desk_agent/ci_mcp.py`, `mcp_evidence.py`, `agent_m05.py`, `mcp_guard.py`, `.mcp.json`,
  `review_server.py` and `MCP-RISK-REVIEW.md`: they are the committed Solution Build. Copy a reviewed lock
  from `outputs/` into `reviews/` on purpose (Lab 02 Part 5).
- `outputs/` (traffic logs, locks, what `status-page` received) is git-ignored; delete it to start afresh.
- If you pulled the GitHub server's image, `docker image rm ghcr.io/github/github-mcp-server:v2.3.0` frees it.
  Revoke the fine-grained token when the course ends.
