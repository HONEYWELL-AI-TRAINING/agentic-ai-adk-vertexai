# Lab environment setup

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Used by:** every module's labs under `labs/module-NN/`

You set this environment up once. The lab VM comes with it pre-built; on your own
laptop it takes about ten minutes. Every module adds its packages to the same
`requirements.txt`, so you never maintain one environment per module.

| File | What it is for |
| ---- | -------------- |
| [`requirements.txt`](requirements.txt) | Pinned course packages, grouped by module |
| [`.env.example`](.env.example) | Settings template: copy it to the repo root as `.env` |
| [`check_env.py`](check_env.py) | Prints a ✅ / ⚠️ / ❌ table of the environment; `--ping` sends one request to Gemini |
| [`lab_env.py`](lab_env.py) | Notebook helpers: `.env` loading, Gemini-or-offline mode, reloading code written by `%%writefile` |

---

## 1. Python and the virtual environment

Use Python 3.12 (validated) or 3.13. `google-adk` 2.x needs at least 3.11.

```bash
# (terminal) - from the repo root
python3.12 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r labs/setup/requirements.txt
```

`.venv/` is git-ignored. Check that `adk --version` prints `2.15.1`.

> **Using uv instead:** `labs/module-01/` is also a uv project with the same pins in a
> lockfile. From that folder, `uv sync` builds a Module 1 environment and `uv run jupyter lab
> notebooks/` runs the notebooks in it. See the Module 1 README, *Or run everything with uv*.

## 2. Google Cloud access

The labs reach Gemini in one of two ways, and **every lab runs on either**:

| Option | Use it when | You need |
| ------ | ----------- | -------- |
| **A. Google Cloud + ADC** (default) | The lab VM, or your Google account has access to the lab project | A project and Application Default Credentials |
| **B. Gemini API key** | ADC or the project is not available to you | A free key from <https://aistudio.google.com/apikey>; no `gcloud`, no project |

Option B: put `GOOGLE_API_KEY=<your key>` in `.env` and set both `GOOGLE_GENAI_USE_*` lines to
`False` (see section 3). The notebooks and scripts then use the key automatically. The
Gemini API free tier has low rate limits; Lab 03 (the benchmark) runs 15 questions, so
use a key from a billing-enabled project if you hit `429` errors. Memory Bank (Module 2)
and the ranking API (Module 3) exist only on Google Cloud; with a key the labs use their
local fallbacks and nothing else changes.

The rest of this section is Option A.

```bash
# (terminal) - skip the login on the lab VM: its service account already provides ADC
gcloud auth login
gcloud auth application-default login

gcloud config set project <lab-project-id>
gcloud auth application-default set-quota-project <lab-project-id>

gcloud config list
gcloud auth list
```

| Situation | What provides credentials |
| --------- | ------------------------- |
| Lab VM | The VM's service account; nothing to do |
| Your laptop | `gcloud auth application-default login` (your user account) |
| No Google Cloud access | The offline stand-in (section 4) |

## 3. The `.env` file

One `.env` at the **repo root** serves every module. ADK's CLI (`adk web`, `adk run`)
finds it by walking up from the agent's folder, and the notebooks find it by walking up
from the notebook's folder.

```bash
# (terminal) - from the repo root
cp labs/setup/.env.example .env
```

Then pick your option. **Option A:** set `GOOGLE_CLOUD_PROJECT` to the project on your lab sheet.
**Option B:** set `GOOGLE_API_KEY`, change both `GOOGLE_GENAI_USE_*` lines to `False`, and ignore
the project and location (a leftover `True` overrides the key in `adk web`; the notebooks and scripts
correct it for you, `adk web` does not). If both a key and a project are present, the key wins; set
`LAB_AUTH=adc` to force ADC. `.env` is git-ignored: never commit a key.

For Option A, leave the other values Leave the other values
as they are unless your trainer says otherwise:

| Variable | Value | Why |
| -------- | ----- | --- |
| `GOOGLE_GENAI_USE_ENTERPRISE` | `True` | The name ADK 2.x documents for Gemini on Google Cloud |
| `GOOGLE_GENAI_USE_VERTEXAI` | `True` | The older name; LangChain's Gemini integration reads only this one |
| `GOOGLE_CLOUD_PROJECT` | your lab project | Billing and quota |
| `GOOGLE_CLOUD_LOCATION` | `global` | `gemini-3.5-flash` on Standard PayGo is served from `global`, `us` or `eu`, not `us-central1` |
| `AGENT_MODEL` | `gemini-3.5-flash` | Every agent reads its model from here, so a model swap is a config change |

From Module 2, four optional settings are added. Each has a fallback, so leaving them empty never blocks a lab:

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `SUMMARY_MODEL` | A cheaper Gemini model for compaction summaries | `AGENT_MODEL` |
| `MEMORY_BANK_ID` | The ID printed by `labs/module-02/create_memory_bank.py` (trainer-run) | ADK's in-memory memory store |
| `PRICE_INPUT_PER_MTOK` · `PRICE_OUTPUT_PER_MTOK` | USD per 1M tokens for `AGENT_MODEL`, from the Vertex AI pricing page | Placeholder prices of 1 and 4, labelled as such |

From Module 3, five more optional settings are added:

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `KB_DSN` | The pre-built knowledge base, `postgresql://<user>:<password>@<host>:5432/opskb` (trainer-provided) | An in-memory copy of the same chunks |
| `EMBED_MODEL` | `gemini-embedding-001` | The offline hashing stand-in (also used whenever `AGENT_MODEL` is offline) |
| `RANKER_MODEL` | A pinned ranking API model, for example `semantic-ranker-default-005` (needs the Discovery Engine API) | No re-ranking |
| `GRADER_MODEL` | A cheaper model for the grading step | `AGENT_MODEL` |
| `LAB_NOW` | `2026-11-28T07:40:00+00:00`, the use case's clock | The same value |

From Module 4, one more optional setting:

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `CHECKPOINT_DSN` | PostgreSQL for LangGraph checkpoints, e.g. `postgresql://postgres:lab@127.0.0.1:5432/opskb` (the Module 3 container works) | `labs/module-04/outputs/checkpoints.sqlite`: survives a restart, on one machine only |

From Module 10, four optional settings are added:

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `LAB_JUDGE` | `gemini` to calibrate and use the live LLM judge | The offline rule-based stand-in judge |
| `JUDGE_MODEL` | A different, stronger Gemini model than the agent's | `AGENT_MODEL` |
| `DIAGNOSTICS_MODEL` | The model for the Diagnostics specialist in a live swap evaluation (`labs/module-09` reads `<ROLE>_MODEL`) | `AGENT_MODEL` |
| `PRICE_INPUT_PER_MTOK` | As above; used for cost in a live `--system m09` run | A placeholder of 1 |

To run your own knowledge base instead of the trainer's, start pgvector in Docker and load it
(use another host port, such as 55432, if a local PostgreSQL already listens on 5432):

```bash
# (terminal) - from labs/module-03
docker run -d --name opskb -e POSTGRES_PASSWORD=lab -e POSTGRES_DB=opskb \
  -p 127.0.0.1:5432:5432 pgvector/pgvector:0.8.7-pg17
# then set KB_DSN=postgresql://postgres:lab@127.0.0.1:5432/opskb in the repo-root .env
python load_kb.py
```

From Module 5, two settings pick the GitHub MCP server the agent reads CI status from. The token is
the exception to "everything in `.env`": it is exported in the shell only, never written to a file.

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `GITHUB_MCP` | `standin` (offline), `docker` (`ghcr.io/github/github-mcp-server:v2.3.0` over stdio) or `remote` (GitHub's hosted server) | `standin`, unless `GITHUB_PAT` is set |
| `GITHUB_OWNER` | The trainer's sandbox organisation; the repository is the service name (`payments-api`) | `training-org`, the stand-in's organisation |
| `GITHUB_PAT` *(shell only)* | `export GITHUB_PAT=...`: a fine-grained token for the sandbox repository, Actions read | Not needed for `standin` |

```bash
# (terminal) - only for GITHUB_MCP=docker; MCP Inspector needs Node.js 22.23 or later
docker pull ghcr.io/github/github-mcp-server:v2.3.0
npx @modelcontextprotocol/inspector@2.17.0 --version
```

> **Common trap:** Committing `.env`. The repo's `.gitignore` excludes `.env*` (except
> `.env.example`); `git status` should never list it.

From Module 8, four optional settings pick the model of each specialist. Each falls back to the next, so leaving all of them empty never blocks a lab:

| Variable | Value | Fallback when empty |
| -------- | ----- | ------------------- |
| `CHANGE_RISK_MODEL` · `DIAGNOSTICS_MODEL` · `KNOWLEDGE_MODEL` | The model for that one specialist, for example a cheaper Flash-tier model for Diagnostics | `SPECIALIST_MODEL` |
| `SPECIALIST_MODEL` | One model for all three specialists, for example Module 7's tuned endpoint | `AGENT_MODEL` |

The specialists' MCP tokens (`DESK_TOKEN_CHANGE_RISK`, `DESK_TOKEN_DIAGNOSTICS`) are exported in the shell, never written to `.env`: the Module 8 notebooks mint them in the kernel, and `adk web` needs `eval "$(python lab08.py shell-env)"` (Module 8 README). Module 8 also needs the A2A extra: `pip install -r labs/setup/requirements.txt` installs `google-adk[mcp,a2a]` and `a2a-sdk` 1.4.0.

## 4. Offline fallback

Every lab also runs without Google Cloud. Set `AGENT_MODEL=offline-stand-in`, or simply
leave the project or credentials unset: the notebooks then switch to the stand-in and print
a note saying so.

The stand-in is a **scripted rule-follower, not a model**. It reacts to the same levers the
labs teach (instruction rules, tool docstrings, the LLM-call cap), and it is deterministic,
so offline outputs match the lab guides exactly. Gemini output is non-deterministic and
usually stronger. When you have cloud access, use Gemini.

From Module 2 the stand-in also imitates lost-in-the-middle (above 8,000 tokens it reads only
the start and the end of the conversation), acts as a compaction summariser that keeps only what
the summary prompt names, and simulates explicit context caching with ADK's own cache manager.
Memory falls back to ADK's in-memory store, and team memory to a local in-process store.
From Module 3 the stand-in also routes retrieval across tools, grades search results, embeds
text by hashing words with a small synonym table, re-ranks by word coverage, and "reads"
generated figures from a metadata tag; the knowledge base falls back to an in-memory copy.
From Module 5 it follows the CI routing rule over MCP tools, and it always obeys an `<IMPORTANT>`
block in a tool description, so the tool-poisoning lab shows the risk on every run. The GitHub
server falls back to `labs/module-05/ci_standin_server.py`, which serves the real server's tool
definitions with synthetic CI runs.
From Module 8 it routes between specialists by reading their descriptions (a "not for" clause counts
against a match), and as a specialist it calls its own tools and fills the typed `Finding` from what
they returned. The single generalist still runs on the earlier modules' rules.

## 5. Jupyter

```bash
# (terminal) - from the repo root
python -m ipykernel install --user --name agentic-course --display-name "Python (agentic-course)"
$env:JUPYTER_RUNTIME_DIR = "$env:USERPROFILE\jupyter_runtime"
New-Item -ItemType Directory -Force $env:JUPYTER_RUNTIME_DIR | Out-Null
jupyter lab labs/                       # or open the repo in VS Code
```

In VS Code, pick the `.venv` interpreter (or the **Python (agentic-course)** kernel) for each
notebook. Notebooks use top-level `await`, which Jupyter supports natively.

## 6. Check everything

```bash
# (terminal) - from the repo root
python labs/setup/check_env.py          # local checks, no model call
python labs/setup/check_env.py --ping   # plus one short Gemini request
```

**Expected** on a configured lab VM (versions and credential type may differ):

```
✅ Python                           3.12.11
✅ google-adk                       2.15.1
✅ google-genai                     2.34.0
✅ pydantic                         2.14.4
✅ python-dotenv                    1.2.4
✅ langgraph                        1.2.24
✅ langchain                        1.5.2
✅ langchain-google-genai           4.4.3
✅ nbformat                         5.11.1
✅ .env                             loaded from the repo root
✅ AGENT_MODEL                      gemini-3.5-flash
✅ GOOGLE_GENAI_USE_ENTERPRISE      True
✅ GOOGLE_GENAI_USE_VERTEXAI        True
✅ GOOGLE_CLOUD_LOCATION            global
✅ GOOGLE_CLOUD_PROJECT             set
✅ Application Default Credentials  found (Credentials)
✅ adk CLI                          on PATH
✅ gcloud CLI                       on PATH
✅ Model ping                       gemini-3.5-flash answered: 'OK'

Ready for the labs.
```

| Symptom | Fix |
| ------- | --- |
| `❌ Python ... needs 3.11 or later` | Recreate `.venv` with `python3.12` |
| `❌ google-adk not importable` | Activate `.venv`, then `pip install -r labs/setup/requirements.txt` |
| `⚠️ .env not found` | `cp labs/setup/.env.example .env` at the repo root |
| `❌ Application Default Credentials missing` | `gcloud auth application-default login`, **or use a Gemini API key (Option B)**, or the offline stand-in |
| `❌ Model ping ... API key not valid` (400) | The `GOOGLE_API_KEY` is wrong or has a trailing space; create a new one in AI Studio |
| `❌ Model ping ... 429` | Free-tier rate limit: wait a minute, or use a key from a billing-enabled project |
| Setup cell still says `ADC (Google Cloud)` with a key set | `GOOGLE_API_KEY` is empty in `.env`, or `LAB_AUTH=adc` is set; restart the kernel after editing `.env` |
| `❌ Model ping ... NotFound` / 404 | The model is not served in that location: use `GOOGLE_CLOUD_LOCATION=global` |
| `❌ Model ping ... PermissionDenied` / 403 | The Vertex AI API is not enabled for the project, or your account lacks the Vertex AI User role: tell your trainer |
