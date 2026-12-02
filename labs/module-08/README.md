# Module 8 Labs — Specialist Agents

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10)
> **Companion guide:** [`guides/module-08-specialist-agents.md`](../../guides/module-08-specialist-agents.md)
> **Module objective:** Compose specialist and multi-agent systems with human approval gates. _(Programme learning outcome 3, second half. These labs deliver the specialists: you split a tool-heavy generalist by domain, toolset and risk, give each specialist a scoped MCP credential, expose them under a router, and measure routing accuracy, task success and cost per call against the generalist. Module 9 puts the specialists under a supervisor with a human approval gate.)_

These labs start from the Module 6 Solution Build: the Service Desk Agent with its ticketing tools behind the
course's own MCP server. It now carries 13 tool definitions and picks the wrong one often enough to measure. You work
two realistic incidents throughout, **the stalled payments-api rollout** (DEP-8812) and **identity-svc restarting after
every deploy** (INC-2038): Lab 01 baselines the generalist on them, Lab 02 builds Change-Risk, Diagnostics and Knowledge
with one MCP credential each, Lab 03 measures the split and commits the baseline, and Lab 04 serves a specialist over A2A.
Do them in order: each lab runs the files you finish in the one before.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Baseline the generalist on two incidents](lab-01-baseline-the-generalist.md) | Beginner → Intermediate | 20 min | H1 · H2 Step 1 | Meet the two incidents, count the 13 definitions in one prompt, trace three questions, run the 26-case routing set, read why the generalist fails |
| 02 | [Build the three specialists](lab-02-build-three-specialists.md) | Intermediate | 35 min | H2 Steps 2–3 | Split the catalogue, see each token's scope on the server, build Change-Risk and Knowledge, write four-part descriptions, put a router over them |
| 03 | [Measure the split and commit the baseline](lab-03-measure-the-split.md) | Intermediate → Advanced | 25 min | H2 Step 4 · H3 | Implement the routing metrics, compare router and generalist, edit two descriptions from the confusion matrix, hold out cases, write the scorecard and commit |
| 04 | [Stretch: serve a specialist over A2A](lab-04-serve-a-specialist-over-a2a.md) | Advanced (stretch) | 15 min | H2 Step 5 | Read the card ADK builds, serve Diagnostics, route to it remotely, call a LangGraph specialist, gate an A2A endpoint |

Estimated total: **about 1 h 35 min**. Labs 01–03 are the core, **80 minutes**; with Lab 04 Parts 1–2 in class (6 minutes)
that matches the guide's 85 minutes of hands-on (H1 10, H2 65, H3 10). Lab 04 Parts 3–5 are optional take-home work.

> **If pacing slips:** the trainer runs Lab 01 Part 3 as a demo (the traces are the point, not the typing) and Lab 03
> Part 4's tempting-fix cell becomes reading. Keep Lab 02 Parts 2 and 4 and Lab 03 Part 3: the scoped token, the
> description contract and the scorecard are the module's argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: the Service Desk Agent now carries dozens of tools and keeps picking the wrong one; splitting the work into Change-Risk, Diagnostics and Knowledge specialists makes routing measurable | Lab 01 Parts 1–3 |
| H2 Lab: build the three specialists with scoped MCP toolsets, using your tuned model; register them as tools and measure routing accuracy and task success against the single generalist | Lab 01 Parts 4–5 · Lab 02 Parts 1–5 · Lab 03 Parts 1–4 · Lab 04 |
| H3 Solution Build: Change-Risk, Diagnostics and Knowledge specialists; routing test set | Lab 03 Part 5 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Module 6 labs done (or its `solutions/`) | `service_desk_mcp/` and `service_desk_agent/agent_m06.py` exist here | This folder holds the Module 6 Solution Build; Module 8 never edits the server except its rate limit (below) |
| Course venv with the Module 8 packages | `python labs/setup/check_env.py` | `google-adk[mcp,a2a]` and `a2a-sdk` 1.4.0 are new in `labs/setup/requirements.txt`: re-run `pip install -r labs/setup/requirements.txt` |
| `.env` at the repo root, ADC or a Gemini API key | `check_env.py --ping` | As in Modules 1–7; every lab also runs on the offline stand-in |
| Module 7's tuned endpoint *(optional)* | `TUNED_MODEL_ENDPOINT` in `.env` | The outline says "using your tuned model": set `SPECIALIST_MODEL` (or one `<ROLE>_MODEL`) to it. Empty: every specialist uses `AGENT_MODEL` |
| Free ports 8081, 8765 *(and 8002, 8011 for Lab 04)* | `lsof -i :8765` | The notebooks start the mock ticketing API and the Service Desk MCP server themselves |

---

## Lab environment

Everything runs on your VM. The notebooks start the mock ticketing API and the Service Desk MCP server as child
processes, mint **one token per caller** in the kernel, and run ADK agents on Gemini or the offline stand-in. The
GitHub server is the Module 5 stand-in, started per toolset over stdio.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>lab08.py"] --> RT["service_desk_router<br/>agent_m08"]
    NB --> GN["service_desk_generalist<br/>13 tools"]
    RT --> CR["change_risk"]
    RT --> DG["diagnostics"]
    RT --> KN["knowledge"]
    CR -->|"token: specialist-change-risk"| DESK["Service Desk<br/>MCP server :8765"]
    DG -->|"token: specialist-diagnostics"| DESK
    DG --> GH["GitHub MCP<br/>stand-in (stdio)"]
    KN --> LOCAL["knowledge base<br/>runbooks, no MCP"]
    GN -->|"token: service-desk-agent"| DESK
    DESK --> API["mock ticketing<br/>API :8081"]
    DESK -.->|"outputs/audit.jsonl"| AUD["who asked for what"]
    DG -.->|"Lab 04: A2A"| REM["serve_diagnostics :8002<br/>lg_specialist :8011"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style GN fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style CR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DG fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style KN fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DESK fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style GH fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style LOCAL fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style API fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AUD fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style REM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_agent/specialists.py` | The typed `Request`/`Finding` contract, scoped toolsets, three `build_...` functions | Diagnostics given; you write Change-Risk and Knowledge (Lab 02) |
| `service_desk_agent/descriptions.py` | What the router reads about each specialist: `V1` and the dictionary it uses | You write it (Lab 02 Part 4), edit it (Lab 03 Part 4) |
| `service_desk_agent/agent_m08.py` | `build_generalist`, `build_router`, `build_app`: the two agents the benchmark compares | Given (guide §5.1) |
| `routing_harness.py` | Routing accuracy, task success and cost per call; `run_routing_case` | Given except `summarise` and `confusion` (Lab 03 Part 2) |
| `run_routing.py` · `measure_tools.py` | Run the set through one agent and write `outputs/` · definition characters per agent | Given (guide §2.1, §6.3) |
| `benchmark/m08_routing.jsonl` | The routing set: 26 cases, 19 `dev`, 7 `holdout`, two use cases | Given; the Solution Build commits it |
| `lab08.py` | Notebook helpers: services, tokens, `trace`, `run_alone`, audit log, scorecard | Given (lab infrastructure) |
| `cards.py` · `serve_diagnostics.py` · `lg_specialist.py` · `service_desk_agent/remote.py` | The A2A stretch: card builder, ADK server, LangGraph server, `RemoteA2aAgent` | Given; Lab 04 (guide §4.3, §5.2, §7.2) |
| `service_desk_mcp/` · `ticketing_api.py` · `lab_idp.py` · `desk_lab.py` | Module 6's server, mock API, identity provider and helpers | Given (Module 6 Solution Build) |
| `service_desk_agent/_offline_m08.py` | The stand-in's router and specialist behaviour | Given (lab infrastructure) |
| `templates/` · `solutions/` | `specialist-design-sheet.md`, `ROUTING-SCORECARD-template.md` · reference notebooks and the three learner files | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` | repo-root `.env` | The router, the generalist and every specialist without its own setting |
| `SPECIALIST_MODEL` · `CHANGE_RISK_MODEL` · `DIAGNOSTICS_MODEL` · `KNOWLEDGE_MODEL` | repo-root `.env` | `specialists.model_for(role)`: role setting, then `SPECIALIST_MODEL`, then `AGENT_MODEL` |
| `DESK_MCP_TOKEN` · `DESK_TOKEN_CHANGE_RISK` · `DESK_TOKEN_DIAGNOSTICS` | **the shell, or the kernel**: never `.env` | The generalist and the two specialists that call the desk server. The notebooks mint them; `adk web` needs `eval "$(python lab08.py shell-env)"` |
| `DESK_RATE_PER_SECOND` · `DESK_RATE_BURST` | set by `lab08.setup()` to 100 and 400 | The desk server's rate limit. Module 6's default (2 per second) is for people; a benchmark would trip it |
| `GITHUB_MCP` · `GITHUB_OWNER` | repo-root `.env` | As in Module 5: empty means the offline stand-in server |

### Everyday commands

```bash
# (terminal) - from the repo root
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-08/notebooks/          # or open the folder in VS Code

# (terminal) - from labs/module-08
python run_routing.py --agent generalist       # the baseline: writes outputs/generalist.jsonl
python run_routing.py --agent router --descriptions V2    # the router with a description set from descriptions.py
python lab08.py serve                          # leave the API and the desk server up in this terminal
eval "$(python lab08.py shell-env)"            # in the other terminal: the three tokens, for adk web
adk web                                        # the router (service_desk_agent.app)
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the offline stand-in.** It is a scripted rule-follower, not a model. As a router it splits a compound
> question at "and", commas and colons and, for each part, calls every specialist whose description **matches the
> question's words and is not vetoed by its "not for" clause**, so descriptions change its routing the way they change
> a real model's. As a specialist it calls its own tools and fills the `Finding` from what they returned. The single
> generalist runs on the Module 3 rules. Offline numbers are exact and repeatable; **Gemini's will differ and are
> non-deterministic: measure yours.** The stand-in's timings mean nothing: do not compare seconds offline.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `RuntimeError: DESK_TOKEN_CHANGE_RISK is not set` | A specialist was built before `lab08.setup()` minted the tokens, or in a shell without them | Run the notebook's setup cell first; in a terminal, `eval "$(python lab08.py shell-env)"` |
| `Unknown tool: 'escalate_ticket'` | Expected in Lab 02 Part 2: a `tickets:read` token cannot see the tool, so a call to it is "unknown" | Read the guide's §3.2: that is the server enforcing the scope |
| `MCPError: Rate limit exceeded for client: service-desk-agent` | You started the desk server yourself with Module 6's limit of 2 calls per second | Stop it and let `lab08.setup()` start it, or set `DESK_RATE_PER_SECOND=100` before starting it |
| `Agent ... will run without the tools from toolset McpToolset, which failed to load` | The desk server or the stand-in GitHub server did not start, or the token is wrong | `curl http://127.0.0.1:8765/health`; rerun `lab08.setup()`; read `outputs/server.log` |
| `NotImplementedError: Lab 02 Part 2: build the Change-Risk specialist` in Lab 03 or 04 | The earlier lab is not finished in this folder | Finish `specialists.py` and `descriptions.py`, or run the earlier solution notebook |
| `ValidationError: Agent 'knowledge' already has a parent agent` | You built one set of specialists and put it under two routers | An agent has one parent: call `build_specialists()` again for each router |
| `ValueError: LlmAgent as root agent must have mode='chat' or 'task', but got mode='single_turn'` | You ran a specialist as the root agent | Use `lab08.run_alone(specialist, question)`, which wraps it in a chat-mode clone |
| `address already in use` on 8081, 8765, 8002 or 8011 | A server from an earlier run is still up | `lsof -i :<port>` and stop it; the notebooks reuse a healthy server, so leftovers are harmless unless they were started with other settings |
| `RefreshError: Reauthentication is needed` | Your ADC expired | `gcloud auth application-default login`, or set `AGENT_MODEL=offline-stand-in` |

---

## Cleaning up after the module

- **Keep** `service_desk_agent/specialists.py`, `descriptions.py`, `agent_m08.py`, `benchmark/m08_routing.jsonl`,
  `routing_harness.py` and `run_routing.py`: they are the committed Solution Build. Copy
  `outputs/ROUTING-SCORECARD.md` somewhere you will find it (Module 10 starts from it); `outputs/` is git-ignored.
- `outputs/` (results, the audit log, the IdP key pair, server logs) is safe to delete to start afresh. The notebooks
  recreate it.
- Stop leftover servers: `python lab08.py serve` stops with Ctrl+C; the notebooks stop theirs when the kernel exits.
- **Module 9** puts these specialists under a supervisor with an approval gate. **Module 10** turns your scorecard
  into the evaluation harness's baseline, and tests moving Diagnostics to a cheaper model.
