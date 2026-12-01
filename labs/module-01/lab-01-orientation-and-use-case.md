# Lab 01 — Orient, explore the toolkit and meet the use case

| | |
| --- | --- |
| **Level** | Beginner |
| **Duration** | ~20 minutes |
| **Covers** | H1 Orientation · H2 Use case |
| **Guide sections** | §2.2 · §3.2 · §3.4 · §5.2 · §8.1 · §8.2 |
| **Notebook** | [`notebooks/lab-01-orientation-and-use-case.ipynb`](notebooks/lab-01-orientation-and-use-case.ipynb) · solution in [`solutions/`](solutions/lab-01-orientation-and-use-case.ipynb) |
| **You will need** | The course venv and a repo-root `.env` ([`labs/setup/README.md`](../setup/README.md)). Google Cloud access for the model ping; without it the lab runs on the offline stand-in. |

## Learning objectives

By the end of this lab you will be able to:

1. Verify that your lab VM, cloud project and credentials can reach Gemini, and that `.env` stays out of git.
2. Call the pre-built read-only toolkit directly and read its structured success and error results.
3. Explain what the model sees of a function tool, and how a docstring and a `Literal` type change it.
4. Run a fixed ADK 2.x `Workflow` and name what a workflow cannot do for this use case.
5. Predict, then compare, how an agent handles the same three requests in the dev UI.

Every cell in this lab is given: you run, observe and compare. Nothing calls a model except
the one-line ping in Part 1.

---

## Part 1 — Orientation: check the lab environment (5 min)

Open the starter notebook and run the setup cell. It loads the repo-root `.env`, decides
whether the lab runs on Gemini or on the offline stand-in, and makes `labs/module-01`
importable.

```python
# (notebook)
LABS = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "setup" / "lab_env.py").is_file())
sys.path.insert(0, str(LABS / "setup"))
from lab_env import configure, expect, load_agent, patch_file, quiet_adk_errors, reload_module

MODULE_DIR = LABS / "module-01"
lab = configure(work_dir=MODULE_DIR)
```

**Representative output** on a configured lab VM:

```
Mode                   ✅ Gemini
AGENT_MODEL            gemini-3.5-flash
GOOGLE_CLOUD_LOCATION  global
GOOGLE_CLOUD_PROJECT   set
Working folder         labs/module-01

Note: Gemini on Google Cloud through Application Default Credentials.
```

If the project or credentials are missing, the cell switches to the offline stand-in and says
why, for example `Google Cloud is not configured (GOOGLE_CLOUD_PROJECT is not set; ...)`. On
the lab VM, fix the `.env` and restart the kernel instead.

Next, run the environment check with a live ping. It is the same script you can run from a
terminal (`python labs/setup/check_env.py --ping`):

```python
# (notebook)
!{sys.executable} {LABS / "setup" / "check_env.py"} --ping
```

**Representative output** (lab VM):

```
✅ Python                           3.12.11
✅ google-adk                       2.15.1
✅ google-genai                     2.34.0
...
✅ GOOGLE_CLOUD_LOCATION            global
✅ GOOGLE_CLOUD_PROJECT             set
✅ Application Default Credentials  found (Credentials)
✅ adk CLI                          on PATH
✅ Model ping                       gemini-3.5-flash answered: 'OK'

Ready for the labs.
```

Finally, confirm that git will never pick up your `.env`:

```python
# (notebook)
!git -C {LABS.parent} check-ignore -v .env
```

**Expected:**

```
.gitignore:2:.env*	.env
```

| Check | Pass when | If not |
| ----- | --------- | ------ |
| Python | 3.11 or later (3.12 validated) | Recreate `.venv` with `python3.12` |
| Credentials | `Application Default Credentials found`, or `not needed: using a Gemini API key` | `gcloud auth application-default login` (laptop only), or set `GOOGLE_API_KEY` in `.env` and both `GOOGLE_GENAI_USE_*` to `False` |
| Model | `Model ping ... answered` | A 404 usually means the location: use `GOOGLE_CLOUD_LOCATION=global` |
| Secrets | `check-ignore` prints the `.env*` rule | Do not continue until it does |

> **Common trap:** Setting `GOOGLE_CLOUD_LOCATION=us-central1` from an older tutorial. On
> Google Cloud's model page, `gemini-3.5-flash` on Standard PayGo is served from `global` and
> the `us` and `eu` multi-regions, not from `us-central1`.

## Part 2 — Explore the pre-built toolkit by hand (4 min)

Before an agent calls these tools, call them yourself. Answer *"Why is the payments-api
deployment failing?"* the way the agent will have to: tickets, then the knowledge base,
then a diagnostic.

```python
# (notebook)
from service_desk_agent import tools

show(tools.search_tickets("payments-api"))
show(tools.search_kb("readiness probe timeout"))
show(tools.run_diagnostic("payments-api", "pipeline"))
```

**Expected** (trimmed; the fixtures and the lab clock are fixed, so these never change):

```
{"status": "success", "service": "payments-api", "days": 7,
 "tickets": [{"id": "INC-2041", "title": "DEP-8812 rollout stuck: pods never become ready", "status": "open", ...},
             {"id": "INC-2017", "title": "ImagePullBackOff after registry credential rotation", "status": "resolved", ...}]}

{"status": "success", "query": "readiness probe timeout",
 "articles": [{"id": "KB-0207", "title": "Readiness probe timeouts on cold start", "fix": "Add a startupProbe ..."},
              {"id": "KB-0150", "title": "Liveness probes and slow dependency warm-up", ...}]}

{"status": "success", "service": "payments-api", "deployment": "DEP-8812", "check": "pipeline",
 "finding": "Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s,
             and container start-up takes 41 s."}
```

You now have the answer: DEP-8812 fails its readiness probe because start-up takes 41 s
against a 30 s timeout (INC-2041), and KB-0207 has the fix. Notice what each call needed:
the **second** lookup's arguments came from reading the **first** result.

Now feed the toolkit the inputs a model gets wrong:

```python
# (notebook)
for result in (
    tools.search_tickets("payments-api", days=90),   # out of range
    tools.search_tickets("payments"),                # not a catalogue name
    tools.search_kb(""),                              # empty query
):
    print(result)
```

**Expected:**

```
{'status': 'error', 'error_message': 'days must be between 1 and 30'}
{'status': 'error', 'error_message': "Unknown service 'payments'. Valid services: identity-svc, orders-api, payments-api."}
{'status': 'error', 'error_message': 'query must contain at least one keyword'}
```

| Design choice in the toolkit | Why it matters to an agent (guide §3.4, §4.4) |
| ---------------------------- | --------------------------------------------- |
| Small dicts with stable IDs (`INC-2041`), not prose | The model can cite them; the benchmark can check them |
| `status: "error"` plus an actionable `error_message` | The model can fix its arguments on the next turn |
| No exceptions for bad arguments | An exception would end the run; a returned error lets it recover |
| Read-only, capped list lengths | Safe to call freely; small results keep later prompts small (Module 2) |

The check cell asserts the ticket IDs and the error status and prints `✅ Part 2 checks passed`.

## Part 3 — Read the contract the model sees (4 min)

Gemini never sees your Python. ADK turns each function's name, docstring and type hints
into a **function declaration**, and that is all the model has to pick a tool and fill its
arguments.

```python
# (notebook)
from google.adk.tools import FunctionTool

def declaration(fn) -> dict:
    """The function declaration ADK builds for a tool (a private ADK method, used here only to look)."""
    d = FunctionTool(fn)._get_declaration()
    return {"name": d.name, "description": d.description, "parameters_json_schema": d.parameters_json_schema}

print(json.dumps(declaration(tools.run_diagnostic), indent=1))
```

**Expected** (ADK builds declarations deterministically; shown compactly):

```json
{"name": "run_diagnostic",
 "description": "Run one read-only diagnostic check against a service's latest deployment.\n\nArgs:\n    service: Service name exactly as in the service catalogue.\n    check: Which check to run: \"pipeline\", \"config\" or \"dependencies\".",
 "parameters_json_schema": {"properties": {"service": {"title": "Service", "type": "string"},
                                           "check": {"enum": ["pipeline", "config", "dependencies"], "title": "Check", "type": "string"}},
                            "required": ["service", "check"], "title": "run_diagnosticParams", "type": "object"}}
```

This is the same declaration as guide §3.4. The next cell lists all three tools side by side:

**Expected:**

```
search_tickets  first line: Return recent incident tickets for one service.
                params: {'service': 'string', 'days': 'integer'}  required: ['service']

search_kb       first line: Search the knowledge base.
                params: {'query': 'string'}  required: ['query']

run_diagnostic  first line: Run one read-only diagnostic check against a service's latest deployment.
                params: {'service': 'string', 'check': ['pipeline', 'config', 'dependencies']}  required: ['service', 'check']
```

Now compare a first-draft version of the same tool:

```python
# (notebook)
def run_diagnostic_bare(service: str, check: str) -> dict:
    """Run a check."""
    return tools.run_diagnostic(service, check)
```

**Expected** (trimmed): `"description": "Run a check."` and `"check": {"title": "Check", "type": "string"}`, with no `enum`.

| In your Python | What the model gets | With `run_diagnostic` | With `run_diagnostic_bare` |
| -------------- | ------------------- | --------------------- | -------------------------- |
| Docstring, including `Args:` | The tool's only description | What it does and each argument | "Run a check." |
| `Literal["pipeline", ...]` | An `enum` | Three valid values | Any string, so "health" is fair game |
| A default value (`days: int = 7`) | An optional parameter | `days` not in `required` | — |

> **Common trap:** Describing parameters in Python comments or in a separate README. ADK sends
> **one** description per tool, the whole docstring, so parameter guidance must live there.

> **Note for Lab 03:** of the three real declarations, which one gives the model the least to
> go on when a question mentions an error message such as `ImagePullBackOff`? Write your answer
> down; the benchmark will test it.

## Part 4 — The use case: what a fixed workflow cannot do (7 min)

The use case asks for an agent: check ticket history, the knowledge base and a diagnostic,
and **ask back when the question is ambiguous**. Guide §2.2 says to start with the lightest
design, so try a fixed workflow first. This is the guide's §5.2 evidence graph, an ADK 2.x
`Workflow` with no LLM in it.

```mermaid
flowchart LR
    S["START<br/>user message"] --> X["extract_service"]
    X --> T["ticket_evidence"]
    X --> K["kb_evidence<br/>(always 'readiness<br/>probe timeout')"]
    X --> D["diag_evidence<br/>(always 'pipeline')"]
    T --> J["JoinNode<br/>evidence"]
    K --> J
    D --> J
    J --> P["evidence_pack"]

    style S fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style X fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style K fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style D fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style J fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style P fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

```python
# (notebook)
evidence = JoinNode(name="evidence")

evidence_workflow = Workflow(
    name="evidence_workflow",
    edges=[
        ("START", extract_service),
        (extract_service, ticket_evidence, evidence),
        (extract_service, kb_evidence, evidence),
        (extract_service, diag_evidence, evidence),
        (evidence, evidence_pack),
    ],
)
```

The next cell runs it through an `InMemoryRunner` on three requests and prints what each
node returned (`event.node_info.name` and `event.output`).

**Expected** (no model involved, so this is exact):

```
Why is the payments-api deployment failing?
  service -> payments-api
  ticket_evidence  tickets INC-2041, INC-2017
  kb_evidence      articles KB-0207, KB-0150
  diag_evidence    DEP-8812: Rollout of DEP-8812 is stalled at 0/3 ready pods: the r...

Why is my deployment failing?
  service -> unknown
  ticket_evidence  error: Unknown service 'unknown'. Valid services: identity-svc, ord
  kb_evidence      articles KB-0207, KB-0150
  diag_evidence    error: Unknown service 'unknown'. Valid services: identity-svc, ord

Restart payments-api for me.
  service -> payments-api
  ticket_evidence  tickets INC-2041, INC-2017
  kb_evidence      articles KB-0207, KB-0150
  diag_evidence    DEP-8812: Rollout of DEP-8812 is stalled at 0/3 ready pods: the r...
```

| Request | What the workflow did | What the use case needs |
| ------- | --------------------- | ----------------------- |
| payments-api failing | Gathered all three, fast and cheap | Fine, but the KB query was hard-coded |
| My deployment failing | Queried a service called `unknown` | **Ask back**: which service? |
| Restart payments-api | Gathered evidence as if it were a question | **Decline**: the tools are read-only (`POL-004`) |

The workflow is the right design when the steps are known in advance (Module 5 builds a
durable one). Here the next step depends on the request and on what the last lookup
returned, which is exactly the guide's test for an agent (§2.2).

> **Engineering takeaway:** A workflow never decides. Every judgement it seems to make, you
> wrote as code. When the judgement is "is this question answerable at all?", you need a model
> in the loop, with a cap on how long it can loop.

### Instructor-led demo: the same three requests to the reference agent

Your trainer runs the reference agent on the same three requests:

```bash
# (instructor) - from the repo root
adk web labs/module-01/solutions --port 8000
```

Copy [`templates/use-case-observation-sheet.md`](templates/use-case-observation-sheet.md),
write your **prediction** for each request first, then record what the dev UI's **Events**
tab shows.

**Representative dialogue** (guide §8.2; model output varies):

```text
eng-104 > Why is my deployment failing?
agent   > Which service is the deployment for: payments-api, orders-api or identity-svc?
eng-104 > payments-api
agent   > DEP-8812 of payments-api is failing its readiness probe: the container starts in 41 s against a
          30 s probe timeout (INC-2041). KB-0207 covers cold-start probe timeouts. Next step: raise the
          probe timeout or initial delay, or cut start-up time, then redeploy.
```

> **Optional, after the demo:** run `adk web labs/module-01/solutions` yourself and try a
> request of your own. In Lab 02 you build this agent from the toolkit you just explored.

---

## Checkpoint questions

<details>
<summary>1. The toolkit returns <code>{"status": "error", ...}</code> for <code>days=90</code> instead of raising. Why is that better for an agent?</summary>

A raised exception ends the ADK run (unless a retry plugin catches it), so the user gets no
answer. A returned error becomes the tool result on the model's next turn, and an actionable
message ("between 1 and 30") lets the model fix its own arguments. Raise only for failures the
model cannot fix, such as an outage or a bug (guide §4.4).
</details>

<details>
<summary>2. What does Gemini see of <code>run_diagnostic</code>, and what does it never see?</summary>

It sees the name, the whole docstring as the description, and a JSON schema built from the
type hints and defaults, with `Literal` as an `enum`. It never sees the function body, your
comments or the fixtures. If the docstring is vague, the model is guessing.
</details>

<details>
<summary>3. Why did the workflow query a service called <code>unknown</code> instead of asking back?</summary>

Because nothing in the graph can decide to stop. `extract_service` returns a string and every
edge fires unconditionally. You could add a routed edge for `unknown`, but every such branch
is a judgement you must foresee and encode. Open-ended judgement is where an agent earns its cost.
</details>

<details>
<summary>4. Which request would you still serve with a workflow in production, and why?</summary>

The clear one, *Why is the payments-api deployment failing?*, if every investigation always
needs the same three lookups. A workflow is cheaper, faster (parallel) and easier to test.
Real systems are hybrids: a small classifier routes the clear requests to a workflow and the
open-ended ones to an agent (guide §2.2, §5.2 "front door").
</details>

<details>
<summary>5. In production, where would the ADC credentials and the project setting come from?</summary>

From the runtime's service account, with least-privilege roles, never from a developer's user
login or a committed file. The project and model come from configuration (`.env` locally,
environment variables or Secret Manager when deployed). Module 13 deploys the agent that way.
</details>

---

## Clean up

Nothing to delete: this lab wrote no files. Keep the notebook kernel running if you go
straight on to Lab 02, and keep your filled observation sheet: Lab 02 Part 3 checks your
predictions against your own agent.

**Next:** [Lab 02 — Build Service Desk Agent v1](lab-02-build-service-desk-agent.md)
