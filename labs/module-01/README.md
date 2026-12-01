# Module 1 Labs — Code-Based Agent Development

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 1 — Agents, Context & Memory (afternoon · Modules 1–2)
> **Companion guide:** [`guides/module-01-code-based-agent-development.md`](../../guides/module-01-code-based-agent-development.md) · **Deck:** [`presentations/module-01-code-based-agent-development.html`](../../presentations/module-01-code-based-agent-development.html)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. These labs deliver its first step: a code-based ADK agent with a measured baseline.)_

You build the first component of the Solution Build, **Service Desk Agent v1**, and the
**15-question benchmark** that measures it. Lab 01 orients you and shows why the use case
needs an agent rather than a fixed workflow. Lab 02 builds the agent on the pre-built toolkit.
Lab 03 measures it, fixes one failure at a time and freezes the baseline that Modules 10 and 13
reuse. Do the labs in order: each one starts from the files the previous one wrote.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Orient, explore the toolkit and meet the use case](lab-01-orientation-and-use-case.md) | Beginner | 20 min | H1 · H2 | Check the VM and project, call the tools by hand, read tool declarations, run a fixed workflow, watch the agent demo |
| 02 | [Build Service Desk Agent v1](lab-02-build-service-desk-agent.md) | Beginner → Intermediate | 20 min | H3 (build) | Write `agent.py`, run it through a `Runner`, compare two instructions, trip and size `max_llm_calls`, use the dev UI |
| 03 | [Run the 15-question benchmark and record the baseline](lab-03-benchmark-baseline.md) | Intermediate | 25 min | H3 (benchmark) · H4 | Implement the outcome classifier, run the baseline, triage from traces, change one thing, freeze v1 |

Estimated total: **about 65 minutes**, the hands-on share (about 70%) of the module's
1.5 hours. Each lab marks optional **stretch** parts (callbacks, token analysis) for fast finishers.

> **If pacing slips:** run Lab 03 Part 3 on eight cases in class (`cases[:8]`) and finish the
> other seven before Module 2; skip the stretch parts.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Orientation: lab VM, cloud project and starter repository | Lab 01 Part 1 |
| H2 Use case: a Service Desk Agent answers "Why is my deployment failing?" - checks ticket history, the knowledge base and a diagnostic tool, and asks back when the question is ambiguous | Lab 01 Parts 2–4 |
| H3 Lab: build the agent in ADK on the pre-built toolkit; run a 15-question benchmark and log where it succeeds, loops or picks the wrong tool | Lab 02 · Lab 03 Parts 1–5 |
| H4 Solution Build: Service Desk Agent v1; benchmark set (reused in M10) | Lab 03 Part 6 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 (or 3.11–3.13) and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md), or use this folder's uv project (below) |
| Course packages (`google-adk` 2.15.1 …) | `python labs/setup/check_env.py` | Pinned in `labs/setup/requirements.txt` |
| `.env` at the repo root | `check_env.py` shows ✅ `.env` | `cp labs/setup/.env.example .env`, then set `GOOGLE_CLOUD_PROJECT` |
| Application Default Credentials **or** a Gemini API key | `check_env.py --ping` shows ✅ Model ping | The lab VM's service account, `gcloud auth application-default login`, or `GOOGLE_API_KEY` in `.env` (see [`labs/setup/README.md`](../setup/README.md) §2) |
| No cloud access? | Setup cell prints *offline stand-in* | Every lab runs offline; see [`labs/setup/README.md`](../setup/README.md) §4 |

---

## Lab environment

Everything runs on your VM: the notebooks, the agent, the toolkit and its JSON fixtures.
The only remote call is to Gemini on Google Cloud. The trainer's demo in Lab 01 uses the
reference agent in `solutions/`.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>notebooks/*.ipynb"] -->|"%%writefile"| PKG["service_desk_agent/<br/>agent.py · tools.py"]
    NB --> H["harness.py<br/>run_benchmark.py"]
    H --> PKG
    UI["adk web<br/>dev UI"] --> PKG
    PKG --> T["data/*.json<br/>tickets · KB · diagnostics"]
    PKG -->|"AGENT_MODEL"| G["Gemini on<br/>Google Cloud"]
    PKG -.->|"offline-stand-in"| OFF["Offline stand-in<br/>(scripted)"]
    H --> OUT["outputs/*.jsonl<br/>(git-ignored)"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PKG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style UI fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OFF fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_agent/tools.py` | The pre-built read-only toolkit: `search_tickets`, `search_kb`, `run_diagnostic` | Given; you edit one docstring in Lab 03 |
| `service_desk_agent/agent.py` | `root_agent`, the Service Desk Agent | You, in Lab 02 |
| `service_desk_agent/_offline.py` | The offline stand-in model (lab infrastructure, not part of the agent) | Given |
| `harness.py` · `run_benchmark.py` | Benchmark harness and its terminal entry point | You complete `classify_outcome()` in Lab 03 |
| `benchmark/m01_benchmark.jsonl` | B01–B15 with expectations | Given; frozen after Lab 03 |
| `data/` · `templates/` | Synthetic fixtures (`INC-`, `KB-`, `DEP-`, `POL-`) · worksheets | Given |
| `solutions/` | Reference notebooks plus the reference v1 (`service_desk_agent/`, `harness.py`) | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` | repo-root `.env` | `agent.py` reads it; `offline-stand-in` selects the stand-in |
| `GOOGLE_CLOUD_PROJECT` · `GOOGLE_CLOUD_LOCATION=global` | repo-root `.env` | The Gemini client, through ADC |
| `GOOGLE_GENAI_USE_ENTERPRISE` · `GOOGLE_GENAI_USE_VERTEXAI` | repo-root `.env` | ADK 2.x and LangChain respectively (both `True` for ADC, both `False` for an API key) |
| `GOOGLE_API_KEY` | repo-root `.env` | Option B: a Gemini API key instead of ADC; wins over the project settings |

### Everyday commands

```bash
# (terminal) - from the repo root
source .venv/bin/activate
python labs/setup/check_env.py --ping
jupyter lab labs/module-01/notebooks/        # or open the folder in VS Code
cd labs/module-01 && adk web --port 8000     # dev UI for your agent (Lab 02 Part 5)
python run_benchmark.py --label v1 --compare outputs/m01_baseline.jsonl   # from labs/module-01
```

### Or run everything with uv

This folder is also a [uv](https://docs.astral.sh/uv/) project. `pyproject.toml` and `uv.lock` pin
the same packages as `labs/setup/requirements.txt` (Module 1 and notebooks), and `.python-version`
selects Python 3.12. uv creates `labs/module-01/.venv/` (git-ignored) on first use, so no manual
venv or `pip install` is needed:

```bash
# (terminal) - from labs/module-01
uv sync                                       # once: builds .venv/ from uv.lock
uv run python ../setup/check_env.py --ping    # the same check, inside the uv environment
uv run jupyter lab notebooks/                 # the notebooks' python3 kernel is this .venv
uv run adk web --port 8000                    # dev UI (Lab 02 Part 5)
uv run python run_benchmark.py --label v1 --compare outputs/m01_baseline.jsonl
```

In VS Code, open a notebook and pick `labs/module-01/.venv/bin/python` as the kernel. The
repo-root `.env` is still where settings live. This environment holds Module 1 only, so
`check_env.py` shows ⚠️ (not ❌) for the Module 2 package `google-cloud-agentplatform`.

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only (the Lab 01 demo).

---

## How these labs build the Solution Build

Each module's labs start from the previous module's finished state, so the Enterprise
Operations Copilot grows one layer at a time. Module 2 starts from **your** `service_desk_agent/`
(or `solutions/service_desk_agent/` if you need a clean start), and the benchmark stays frozen.

| Module | Adds to the Service Desk Agent | Reuses from Module 1 |
| ------ | ------------------------------ | -------------------- |
| 2 | Context policy, trimmed tool output, long-term memory | `agent.py`, `tools.py`, the harness's `prompt_tokens` |
| 3 | Agentic retrieval over the KB and ticket history | `search_kb` (it becomes a retrieval tool) |
| 6–7 | The toolkit behind MCP servers instead of imports | The three tool contracts |
| 8–9 | Specialists and an incident team with an approval gate | `root_agent` as the first specialist |
| 10 · 13 | The evaluation harness; the CI evaluation gate | B01–B15, `harness.py`, `run_benchmark.py --compare` |

### Baseline record

Fill this in at the end of Lab 03 (guide §8.4). Later modules compare against it.

| Run | Model | success / 15 | Failures (case: outcome) | Notes |
| --- | ----- | ------------ | ------------------------ | ----- |
| Baseline (Lab 02 agent) | | | | |
| After change 1 | | | | |
| v1 (frozen) | | | | |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| Setup cell prints `offline stand-in` on the lab VM | `.env` missing, or `GOOGLE_CLOUD_PROJECT` empty | `cp labs/setup/.env.example .env` at the repo root; set the project; restart the kernel |
| A `404` / `NOT_FOUND` error that names the model | `GOOGLE_CLOUD_LOCATION=us-central1` | Use `global` (or `us`): the model is not served from `us-central1` on Standard PayGo |
| `KeyError: 'AGENT_MODEL'` when `adk web` loads the agent | No `.env` above `labs/module-01` | Create the repo-root `.env`, or run `AGENT_MODEL=offline-stand-in adk web` |
| `AssertionError: Register the three toolkit functions` | `tools=[]` still in `agent.py` | Complete the Lab 02 Part 1 TODOs and rerun the `%%writefile` cell |
| `NotImplementedError: ... classify_outcome()` | Lab 03 Part 2 TODO not done | Implement the five rules, rerun the `%%writefile` cell, then `reload_module("harness")` |
| `LlmCallsLimitExceededError: Max number of llm calls limit of '3' exceeded` | The cap is below the legitimate path (intended in Lab 02 Part 4) | Size the cap: about 1.5 × the longest legitimate path |
| A question passes in `adk web` but fails in the benchmark | The dev UI session carries earlier turns | The harness uses a fresh session per case; start a new session in the UI to compare |
| `adk web` shows no agents | Started from the wrong folder | Run it from `labs/module-01` (or pass the folder: `adk web labs/module-01`) |

---

## Cleaning up after the module

- **Keep** `service_desk_agent/`, `harness.py`, `run_benchmark.py`, `benchmark/` and this README's
  baseline record: they are the committed Solution Build.
- **Keep** `outputs/m01_baseline.jsonl` and `outputs/m01_v1.jsonl` locally for Module 2. They are
  git-ignored, so commit only the numbers in the table above.
- **Delete** if you want a clean slate: `outputs/`, and `service_desk_agent/.adk/`, the
  dev UI's local session store.
- Stop any `adk web` server (`Ctrl+C`).
