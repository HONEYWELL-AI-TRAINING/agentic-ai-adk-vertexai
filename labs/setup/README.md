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

## 2. Google Cloud access

The labs call Gemini on Google Cloud through **Application Default Credentials (ADC)**.
They need no API key.

```bash
# (terminal) - skip the login on the lab VM: its service account already provides ADC
gcloud auth application-default login
gcloud config set project <lab-project-id>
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

Then set `GOOGLE_CLOUD_PROJECT` to the project on your lab sheet. Leave the other values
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

> **Common trap:** Committing `.env`. The repo's `.gitignore` excludes `.env*` (except
> `.env.example`); `git status` should never list it.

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

## 5. Jupyter

```bash
# (terminal) - from the repo root
python -m ipykernel install --user --name agentic-course --display-name "Python (agentic-course)"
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
| `❌ Application Default Credentials missing` | `gcloud auth application-default login`, or use the offline stand-in |
| `❌ Model ping ... NotFound` / 404 | The model is not served in that location: use `GOOGLE_CLOUD_LOCATION=global` |
| `❌ Model ping ... PermissionDenied` / 403 | The Vertex AI API is not enabled for the project, or your account lacks the Vertex AI User role: tell your trainer |
