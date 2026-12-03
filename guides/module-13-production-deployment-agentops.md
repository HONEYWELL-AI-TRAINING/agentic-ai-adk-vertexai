# Module 13 — Production Deployment & AgentOps

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 4 — Secure, Operate & Ship (Modules 11–13 · 8 hours)
> **Duration:** 2.5 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Ship the Enterprise Operations Copilot and keep it shippable: deploy the incident team and the MCP server, and put a CI evaluation gate in front of every change so that a prompt, model, adapter or tool edit that lowers task success blocks the release instead of reaching users. _(The outline gives the module no objective line of its own; its use case is "a prompt change looks better on three hand-picked tickets; the CI gate runs the full benchmark, catches a drop in task success and blocks the release".)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Deployment targets: Agent Engine, Cloud Run and GKE](#2-deployment-targets-agent-engine-cloud-run-and-gke)
3. [Deploying the agent team and the MCP server](#3-deploying-the-agent-team-and-the-mcp-server)
4. [Versioning prompts, models, adapters and tools](#4-versioning-prompts-models-adapters-and-tools)
5. [The evaluation gate in CI](#5-the-evaluation-gate-in-ci)
6. [Safe releases: canary, shadow and rollback](#6-safe-releases-canary-shadow-and-rollback)
7. [Running in production: identities, secrets, quotas and rate limits](#7-running-in-production-identities-secrets-quotas-and-rate-limits)
8. [Drift monitoring and feedback loops](#8-drift-monitoring-and-feedback-loops)
9. [Stretch: Terraform for the agent stack and online evaluation](#9-stretch-terraform-for-the-agent-stack-and-online-evaluation)
10. [Hands-on lab: deploy, gate, and watch the gate block a regression](#10-hands-on-lab-deploy-gate-and-watch-the-gate-block-a-regression)
11. [Bridging to the rest of the course](#11-bridging-to-the-rest-of-the-course)
12. [Key takeaways](#12-key-takeaways)
13. [Glossary](#13-glossary)
14. [References](#14-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 12 — Observability, AI Economics & Cost Engineering](./module-12-observability-ai-economics-cost-engineering.md).
> This module assumes the golden set, paired scorecard and `gate()` function of [Module 10 — Evaluating Agents & Tuned Models](./module-10-evaluating-agents-tuned-models.md) (§4.5, §6.4), the red-team suite and least-privilege rules of [Module 11 — Security, Guardrails & Governance](./module-11-security-guardrails-governance.md), the spans and cost levers of Module 12 (§2, §5), the incident team of [Module 9](./module-09-multi-agent-systems-human-in-the-loop.md) and the secured MCP server of [Module 6](./module-06-custom-mcp-server-development.md). It focuses on where those artefacts run, and on the pipeline that decides which change may reach them.

> **Outline note:** The outline numbers the modules in teaching order, so this is Module 13, as the Module 9 to 12 guides already say. The outline gives the module **2.5 hours** and one lab bullet with no minutes; the split in §10 is a suggestion. The outline's term "Agent Engine" is the name the ADK command (`adk deploy agent_engine`) and the resource path (`reasoningEngines`) still use, but Google's current documentation presents the product as **Agent Runtime**, part of the Gemini Enterprise Agent Platform. Expect both names, as the Module 8 guide already does.

---

## 1. Why this module matters

Modules 10 to 12 gave you a number for quality, a layer of protection and a view of cost, all measured on a laptop or a test project. Nothing yet answers the question an operations team asks first: **who is allowed to change this, and what stops a bad change?** An agent has more things that behave like code than a service does. The prompt is code. The model ID is a dependency. A tuned adapter is a binary artefact. A tool's name and description are part of the prompt the model reads. Any of them can be edited by someone who believes it is a small improvement.

The outline's use case is the realistic failure. Someone rewrites the Diagnostics instruction, tries three tickets they chose, and all three look better. The change is merged. Two days later the cases they did not try are failing. The remedy is not more care; it is a **pipeline** that runs the full benchmark on every change, compares it with the released version on the same cases, and refuses to merge when a specialist's task success drops by more than a margin written down in advance. You already built that comparison in Module 10. This module moves it into CI, deploys the system it protects, and adds the habits that keep a deployed agent healthy: separate identities, secrets that are not in the image, retries that do not multiply cost, and monitoring that notices the world drifting away from the golden set.

```mermaid
flowchart LR
    A["Module 12:<br/>traced and priced"] --> B["Module 13:<br/>deployed behind<br/>an eval gate"]
    B --> C["Wrap-up:<br/>lessons and<br/>roadmap"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

| Topic group | Outline topics | Hands-on (minutes, suggested) | Tools |
| ----------- | -------------- | ----------------------------- | ----- |
| Deployment targets (§2) | T1 | Concept input (25) | Agent Engine, Cloud Run, GKE |
| Deploying the team and the MCP server (§3) | T2 | H1 Deploy the incident team (30); H2 Deploy the MCP server (25) | `adk deploy`, `gcloud run deploy` |
| CI/CD for agents (§4, §5) | T3 | H3 Wire the evaluation gate (40) | CI pipeline, Module 10 harness |
| Safe releases (§6) | T4 | H4 Push a regressed prompt and watch the gate block it (30) | Cloud Run revisions, release record |
| Running in production (§7, §8) | T5 | Folded into H1 and H2 (identities, secrets); discussion | Secret Manager, IAM, Cloud Monitoring |
| Stretch (§9) | T6 | Optional | Terraform, online evaluation |

By the end of this module you will be able to:

- Choose between Agent Engine, Cloud Run and GKE for a given workload, and deploy the incident team and the MCP server with the right identity and flags.
- Write a **release record** that names the prompt, model, tuned adapter, tool version and golden-set hash, so any behaviour change can be traced to a commit.
- Run the Module 10 harness as a CI stage that exits non-zero when task success regresses, and explain why three hand-picked tickets cannot replace it.
- Release with a canary or a shadow run, know what each exposes, and roll back with a procedure you have tested.
- Give each workload its own service account, keep secrets out of images, and handle `429` responses without multiplying cost.
- Monitor for drift on sampled traffic and turn confirmed failures into new golden cases.

---

## 2. Deployment targets: Agent Engine, Cloud Run and GKE

```mermaid
flowchart TB
    Q{"What are you<br/>deploying?"} -->|"An ADK agent,<br/>managed runtime"| AE["Agent Engine<br/>(Agent Runtime)"]
    Q -->|"A container: your own<br/>HTTP service, or the agent<br/>as an API server"| CR["Cloud Run"]
    Q -->|"Cluster control,<br/>open models"| GKE["GKE<br/>(awareness only)"]

    style Q fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style AE fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style CR fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style GKE fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

You already make this choice for services: a managed platform, a container platform or a cluster. For agents the question is how much of the runtime you want to own.

### 2.1 The three targets compared

| | **Agent Engine (Agent Runtime)** | **Cloud Run** | **GKE** |
| - | -------------------------------- | ------------- | ------- |
| What you hand over | An ADK agent; the platform builds and runs the container | A container image, or source Google builds for you | A container and a cluster you operate |
| Good for | The agent team: sessions and scaling are managed | The MCP server and any HTTP service; also an agent as an API server | Control over the network and nodes; running open models |
| ADK command | `adk deploy agent_engine` | `adk deploy cloud_run` or `gcloud run deploy` | `adk deploy gke` (needs a cluster name) |
| Identity | Shared platform service agent by default; set a custom `service_account` | Per-service runtime service account | Workload identity per pod |
| In this course | **The incident team (§3.1)** | **The MCP server (§3.2)** | Awareness only; name it, do not deploy it |

The ADK CLI in the course environment (2.15.1) offers four deploy subcommands: `agent_engine`, `cloud_run`, `docker` (a local container, useful for testing an image) and `gke`.

> **Outline vs current API:** The outline says "Vertex AI Agent Engine". The ADK command, the `agent_engine` name and the resource path `projects/{project}/locations/{location}/reasoningEngines/{id}` keep that name; the Google Cloud documentation now describes the product as **Agent Runtime** inside the Gemini Enterprise Agent Platform, and its Python SDK page uses `client.runtimes.create(...)`. This guide teaches the outline's name and uses the CLI, because the CLI flags can be checked against the installed `adk --help`, while SDK method names differ between Google pages. If you script deployment in Python, read the current SDK page for your version first.

> **Enterprise reality:** Choose the target the platform team already knows how to secure and pay for. An agent on Agent Engine is a new kind of workload for your cloud estate, with its own service agent, quotas and billing line. Raise it with them before the first deployment, not after.

### 2.2 What does not move between environments

Three things from the labs do not survive the move unchanged.

| In the lab | In production | Consequence |
| ---------- | ------------- | ----------- |
| `sys.path` points at the lab folder (the Module 9 `agent.py` does this) | The image has no lab folder | Stage the package with `--extra_packages` and test the image before trusting it |
| Credentials come from `.env` and `gcloud auth application-default login` | The runtime has a service account | The identity needs the roles in §7.1 |
| The MCP server runs over stdio or `127.0.0.1` | Cloud Run hosts **streamable HTTP**, not stdio | The server must serve HTTP (Module 6 already does) and requests must be authenticated |
| In-memory sessions | Instances are recycled | Use a persistent session service, or accept that sessions end (§6.3) |

> **Common trap:** Deploying an agent whose MCP connection is a stdio command. It worked in Module 5 because the agent started the server as a child process. On Cloud Run a stdio server cannot be reached at all. The Module 6 server's HTTP transport is what you deploy.

---

## 3. Deploying the agent team and the MCP server

```mermaid
sequenceDiagram
    participant U as User or CI
    participant AE as Agent Engine<br/>incident team
    participant MCP as Cloud Run<br/>service-desk-mcp
    participant API as Ticketing API

    U->>AE: "INC-2071: payments-api timeouts"
    AE->>AE: supervisor routes to Diagnostics
    AE->>MCP: tool call + Google ID token<br/>(audience = service URL)
    MCP->>MCP: check invoker role, then MCP token scopes (Module 6)
    MCP->>API: ticketing request
    API-->>MCP: result
    MCP-->>AE: tool result
    AE-->>U: answer (spans flow to Cloud Trace, Module 12)
```

This is the Solution Build in production: the Module 9 team on Agent Engine, the Module 6 server on Cloud Run. The hop that changes is agent to MCP server. Locally it was a function call or a port on your machine; now it is an authenticated HTTPS request, and there are **two** checks on it: Cloud Run's IAM check (can this identity invoke the service?) and the server's own token and scope check from Module 6 §6. Neither replaces the other.

### 3.1 The incident team on Agent Engine

The flags below are from the installed `adk deploy agent_engine --help` (ADK 2.15.1). Project and region come from the environment; nothing is hard-coded.

```bash
# (terminal) deploy the incident team; PROJECT, REGION and the service account come from your environment
adk deploy agent_engine \
  --project="$GOOGLE_CLOUD_PROJECT" --region="$GOOGLE_CLOUD_LOCATION" \
  --display_name="incident-response" \
  --otel_to_cloud \
  --service_account="incident-agent@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com" \
  --extra_packages=labs/module-09/incident_team \
  labs/module-09/adk_apps/incident_response

# redeploy over the same instance instead of creating a new one: add --agent_engine_id=<resource id>
```

| Flag | What it does | Why it matters here |
| ---- | ------------ | ------------------- |
| `--display_name` | The name shown in the console | Several agents share a project; name them for people |
| `--otel_to_cloud` | Sends spans to Cloud Trace | Module 12's traces keep flowing; the older `--trace_to_cloud` is deprecated |
| `--service_account` | The runtime identity (an email, not a resource URI) | Without it the agent runs as the **shared** platform service agent (§7.1) |
| `--extra_packages` | Stages a local package into the image and makes it importable | The lab's `agent.py` finds `incident_team` through `sys.path`; the image has no such path |
| `--agent_engine_id` | Updates an existing instance | A redeploy is an update to a named resource, which is what a release record points at (§4.2) |
| `--worker_pool` | Builds the image on a private Cloud Build pool | Needed for private-network or VPC-SC environments |

The environment variables the deployed agent needs (model IDs per role, the MCP server URL, the price table path) go in the deployment configuration, not in the image. Google's documentation for the Python SDK lists names you must not set (for example `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` and `PORT`), because the platform sets them. Secrets use a different mechanism from plain variables (§7.2).

Documented runtime controls (marked Preview on the page I read) are `min_instances` (default 1), `max_instances` (default 100), `resource_limits` (default 4 CPU and 4 GiB), `container_concurrency` (default 9, recommended `2 × CPU + 1`) and a keep-alive probe that scales idle instances down after 900 seconds by default. Treat these as the dials for §7.3, and tune them from your own load test: I did not find a published requests-per-minute quota for Agent Engine.

> **Production baseline:** Test the *image*, not the folder. Run `adk deploy docker` (or the agent as an API server in a local container) and call it once before you deploy. A deployed `ModuleNotFoundError` is the commonest first failure, and it is cheaper to find locally.

> **Not executed:** Both deployments need a Google Cloud project. I have not run either deploy from this repository; the flags were checked against the installed CLI's help text and the documentation, and the lab runs them instructor-led (§10).

### 3.2 The MCP server on Cloud Run

Cloud Run's own documentation states that it hosts MCP servers using **streamable HTTP transport, but not stdio**. The Module 6 server already serves HTTP at `/mcp`, so what you add is a container and an identity.

```bash
# (terminal) deploy from source; private by default (illustrative: the lab adds the container definition)
gcloud run deploy service-desk-mcp \
  --source labs/module-06 \
  --region "$GOOGLE_CLOUD_LOCATION" \
  --port 8080 \
  --no-allow-unauthenticated \
  --service-account "desk-mcp@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com"
```

Three points from the Module 6 guide change when the server leaves your machine:

| Module 6 default | In the container | Reason |
| ---------------- | ---------------- | ------ |
| Bind to `127.0.0.1` (the MCP specification's advice for local servers) | Bind to `0.0.0.0` on the port Cloud Run provides | Cloud Run reaches the container from outside it; the network controls are now the platform's (Module 6 §5) |
| `DESK_MCP_URL` is also the audience of every token | Set it to the service's `https://….run.app` URL | A token minted for the old URL is rejected, which is the check working |
| The API key in `.env` | A Secret Manager secret exposed to the service (§7.2) | Module 6's own production baseline says exactly this |

The agent calls the server with a **Google-signed ID token** whose audience is the service URL. The documented Python pattern is `google.oauth2.id_token.fetch_id_token(request, audience)`, sent as `Authorization: Bearer <token>`. In an ADK agent this belongs in the MCP toolset's header provider so a fresh token is fetched when the old one expires (they last about an hour).

```python
# incident_team/mcp_auth.py: an ID token for the private Cloud Run MCP service (guide §3.2)
import os

import google.auth.transport.requests
import google.oauth2.id_token


def invoker_headers() -> dict[str, str]:
    """Headers that let this agent's service account call the private MCP service."""
    audience = os.environ["DESK_MCP_URL"].removesuffix("/mcp")   # the service URL, not the /mcp path
    token = google.oauth2.id_token.fetch_id_token(google.auth.transport.requests.Request(), audience)
    return {"Authorization": f"Bearer {token}"}
```

One header, one problem: the MCP server's own bearer token (Module 6 §6) also travels in `Authorization`. Cloud Run accepts the ID token in `X-Serverless-Authorization` instead, and checks that one if both are present, so send the Google ID token there and keep `Authorization` for the server's own token.

> **Common trap:** The agent gets `403` from the MCP service. Check in this order: the agent's runtime service account holds `roles/run.invoker` **on that service**; the ID token's audience is the service URL (a traffic-tag URL still uses the service URL as audience, and custom domains are not supported as audience); then the server's own token scopes. A `401` from the server after the `403` is gone means the second check, not the first, is refusing.

> **Common trap:** Scale-to-zero cold starts. A private MCP service with no minimum instances takes seconds to start, and the agent's first tool call of the morning pays for it. Set a minimum of one instance for the service the production agent depends on, and count the idle cost in the Module 12 report.

---

## 4. Versioning prompts, models, adapters and tools

```mermaid
flowchart TB
    R["Release record<br/>one per deployable version"] --> P["Prompt and instructions<br/>git commit"]
    R --> M["Model IDs per role<br/>full ID, never an alias"]
    R --> T["Tuned model or adapter<br/>endpoint and version"]
    R --> S["Tools and MCP server<br/>image digest, schema hash"]
    R --> G["Golden-set hash<br/>defines what 'pass' meant"]

    style R fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style P fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

### 4.1 Five things that change behaviour

| Input | Pin it by | How it changes silently |
| ----- | --------- | ----------------------- |
| **Prompt and instructions** | Git commit, in the same repository as the code | A "small wording fix" made in a console or a notebook |
| **Model** | The full model ID, per role (the `*_MODEL` variables of Module 9) | A floating alias, or a cheaper model arriving through a Module 12 cost lever |
| **Tuned model or adapter** | The tuned endpoint or version from Module 7 | Retuning on new data under the same name |
| **Tools and MCP server** | The image digest or Cloud Run revision | A tool description or schema edit (Module 6's review check exists for this): the description is part of the prompt |
| **Golden set** | The hash `golden.golden_hash()` already computes (Module 10) | Cases added or removed, so "pass" means something different |

The fifth is not deployed, but it is part of the release because it defines what passing meant. A score is only comparable with another score on the same golden set.

> **Engineering takeaway:** If a behaviour change can reach users without a commit, you cannot bisect it. Treat the console and the notebook as read-only for anything the five inputs name.

### 4.2 The release record

One small file, written by the pipeline, names all five inputs and carries the gate result. Rolling back (§6.3) means pointing traffic back at the previous record's artefacts.

```python
# release.py: write the release record the pipeline attaches to every deployable version (guide §4.2)
import hashlib
import json
import os
import subprocess
from pathlib import Path


def sha(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def release_record(gate_reasons: list[str]) -> dict:
    return {
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "prompts": {p: sha(p) for p in ("incident_team/prompts/triage.md", "incident_team/prompts/diagnostics.md")},
        "models": {k: v for k, v in os.environ.items() if k.endswith("_MODEL")},
        "tuned_model": os.environ.get("TUNED_MODEL", ""),
        "mcp_image": os.environ["MCP_IMAGE_DIGEST"],
        "golden_hash": sha("labs/module-10/golden.jsonl"),
        "gate": {"passed": not gate_reasons, "reasons": gate_reasons},
    }


if __name__ == "__main__":
    print(json.dumps(release_record([]), indent=2))
```

(The prompt file paths are placeholders: use the paths in your own Solution Build. Module 9's labs keep prompts under `labs/module-09/prompts/`.)

> **Common trap:** Recording `gemini-flash-latest`-style aliases in the record. An alias moves when the provider moves it, so the record no longer describes what ran. Record the full model ID, and treat an alias change as a release.

---

## 5. The evaluation gate in CI

```mermaid
flowchart LR
    PR["Pull request<br/>prompt, model, tool,<br/>or code change"] --> T["Unit and tool tests<br/>+ red-team suite<br/>(Module 11)"]
    T --> E["Run the golden set<br/>candidate, repeated"]
    E --> C["Compare with the<br/>released baseline<br/>(paired, per specialist)"]
    C --> D{"gate() returns<br/>any reasons?"}
    D -->|no| OK["Merge allowed,<br/>release record written"]
    D -->|yes| NO["Merge blocked,<br/>reasons in the log"]

    style PR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style E fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style D fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style OK fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style NO fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
```

There is nothing new to learn about evaluation here, which is the point. Module 10 gave you a paired scorecard and `scorecard.gate()`, which returns **the reasons a candidate must not ship**. The new work is running it on every pull request and turning a non-empty list into a failing exit code.

### 5.1 Why three tickets are not a test

| Check | Three hand-picked tickets | The full gate |
| ----- | ------------------------- | ------------- |
| Cases | Chosen by the author, who expects them to pass | The whole golden set (use the holdout split for the gate, Module 10) |
| Repeats | One run of each | Repeated, because model output varies run to run |
| Comparison | "Looks better" | **Paired** with the baseline on the same cases, with an interval |
| Granularity | Overall impression | Per specialist: an average hides a specialist that fell |
| Margin | None | A margin written in the ticket **before** looking |

This is the representative Module 10 swap result: a cheaper Diagnostics model moved the overall score a little and one specialist a lot. The shape is the lesson. The average moves a little, one specialist moves a lot, and only the per-specialist rows show it.

### 5.2 The gate as a pipeline stage

First the two runs, using the real Module 10 runner, then a few lines of glue. The runner and its flags are Module 10's; the glue is the only new code.

```bash
# (terminal) from labs/module-10: the baseline is the released version, the candidate is the pull request
python run_eval.py --label baseline  --repeats 3 --split holdout
python run_eval.py --label candidate --repeats 3 --split holdout
```

```python
# ci_gate.py: exit non-zero when the Module 10 gate returns reasons (guide §5.2)
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evalkit import scorecard  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--margin", type=float, required=True)   # fixed in the ticket BEFORE the run
    ap.add_argument("--report", default="gate-report.json")
    a = ap.parse_args()
    base, cand = scorecard.read(a.baseline), scorecard.read(a.candidate)
    reasons = scorecard.gate(base, cand, margin=a.margin)
    Path(a.report).write_text(json.dumps({"margin": a.margin, "reasons": reasons}, indent=2))
    for r in reasons:
        print("BLOCK:", r)
    print("gate:", "FAIL" if reasons else "PASS")
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
```

I ran this script against the repository's own Module 10 outputs (the baseline against the cheaper-Diagnostics candidate, margin 0.05). This is real output; it exited with status 1:

```text
BLOCK: ALL: success -0.057 (95% lower bound -0.106 < -0.05)
BLOCK: diagnostics: success -0.167 (95% lower bound -0.262 < -0.05)
gate: FAIL
```

Run against the baseline compared with itself, it printed `gate: PASS` and exited 0. A gate that cannot fail is not a gate, so make both runs part of the lab (§10.4).

`scorecard.gate()` applies **non-inferiority**: for the whole set and for each specialist, the lower bound of the 95% interval on the paired change in task success must stay above `−margin`, and p95 latency must not exceed 1.25 times the baseline's. Its parameters are `margin`, `max_p95_ratio` and `by`.

### 5.3 Wiring it into a pipeline

The pipeline syntax is the CI product's; the stages are the course's. A GitHub Actions job looks like this (illustrative: adapt it to your CI, and keep secrets in the platform's secret store):

```yaml
# .github/workflows/agent-gate.yml (illustrative)
name: agent-gate
on: { pull_request: { paths: ["labs/module-09/**", "labs/module-06/**", "prompts/**"] } }
permissions: { contents: read, id-token: write }     # id-token: write lets the job mint a short-lived OIDC token
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r labs/setup/requirements.txt
      - run: python labs/module-10/run_eval.py --label candidate --repeats 3 --split holdout
      - run: python labs/module-10/ci_gate.py --baseline labs/module-10/release/baseline.judged.jsonl
             --candidate labs/module-10/outputs/candidate.judged.jsonl --margin 0.05
      - run: python labs/module-11/run_redteam.py          # the same pipeline, the attack suite
```

Three decisions that are not in the YAML:

| Decision | Recommendation | Why |
| -------- | -------------- | --- |
| **Who owns the margin** | The person accountable for the agent's quality, recorded in the repository next to the golden set | A margin chosen after seeing the result is not a margin |
| **Where the baseline comes from** | The released version's judged results, stored as a build artefact | The baseline must not be re-run with today's model alias, or it moves too |
| **Is the gate required?** | Mark the job as a required status check on the protected branch | A check nobody has to pass is a suggestion |

If your pipeline reaches Google Cloud (to run live evaluation or to deploy), authenticate with **Workload Identity Federation**, not a downloaded key. Google's GitHub Actions auth action documents it as the recommended route over service-account keys: the job requests an OIDC token (hence `id-token: write`), and the pool and provider's attribute conditions (for example, the repository owner) decide which workflows may impersonate which identity.

> **Production baseline:** Run **three** things in the gate: the Module 10 harness (did quality hold), the Module 11 red-team suite (did safety hold) and the Module 12 cost report (did the saving or the bill hold). A change that passes quality by making the agent easier to inject, or by doubling the tokens, is still a regression.

> **Outline vs current API:** The outline says "an evaluation gate that fails the build". ADK has its own evaluation command, `adk eval <agent_dir> <evalset>` with `*.evalset.json` files and a `test_config.json` of criteria such as `tool_trajectory_avg_score` and `response_match_score`, and its documentation encourages running it in CI. It is a useful extra signal for tool trajectories. Keep the Module 10 gate as the **contract**, because it compares paired runs per specialist with an interval and ADK's criteria are per-metric thresholds.

> **Common trap:** A gate that always passes. Fix the margin before you look, run the same cases on both sides, keep the holdout split for the gate and the dev split for tuning the prompt (Module 10), and keep one deliberately regressed change in the repository so you can prove the gate still fails.

---

## 6. Safe releases: canary, shadow and rollback

```mermaid
flowchart LR
    G["Gate passed"] --> D["Deploy new revision<br/>with no traffic"]
    D --> S["Shadow:<br/>copy sampled requests,<br/>discard answers"]
    S --> C["Canary:<br/>5% of real traffic"]
    C --> W{"Watch Module 12<br/>metrics and judge score"}
    W -->|healthy| F["100%"]
    W -->|regression| RB["Rollback:<br/>traffic to the<br/>previous revision"]

    style G fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style W fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style F fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style RB fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
```

The gate tells you the change is not worse on the golden set. It cannot tell you the golden set represents tomorrow's traffic. A staged release limits the damage when it does not.

### 6.1 Canary and shadow

| | **Canary** | **Shadow** |
| - | ---------- | ---------- |
| Who sees the candidate's answer | The small share of traffic routed to it | Nobody: it is scored and discarded |
| What it costs | No extra requests | Every mirrored request is paid twice |
| What it risks | A small number of users get a worse answer | Side effects, if the mirrored run does real things |
| Rare failures | Too little traffic to see them | Sees them, if you sample enough |
| Mechanism | Cloud Run revision tags and traffic percentages | You build it: copy sampled requests to a dry-run candidate |

For an agent the shadow row's third cell is the dangerous one. A copied request that runs real tools is not a copy: it can send an email, restart a service or approve a change. A shadow run must use **read-only or dry-run tools, with the Module 9 approval gate closed** and the Module 11 allow-list denying every write. I found no Google guidance on shadow rollout for agents; treat this section's shadow design as an engineering pattern you own, not a platform feature.

> **Enterprise reality:** Decide what "healthy" means before you start. For a canary, name the metrics (Module 12's error rate, tool-failure rate, calls per run, cost per ticket, plus the sampled judge score from §8), the duration and the threshold that triggers rollback. A canary with no stated exit criterion is a slow full release.

### 6.2 Cloud Run: revisions and traffic

Cloud Run's documented commands for a gradual release (the service and revision names are examples):

```bash
# (terminal) deploy the candidate with no traffic and a tag, so you can test it at its own URL
gcloud run deploy service-desk-mcp --image "$IMAGE_URL" --no-traffic --tag cand

# send 5% of traffic to the tagged revision
gcloud run services update-traffic service-desk-mcp --to-tags cand=5

# regression seen: put all traffic back on the known-good revision
gcloud run services update-traffic service-desk-mcp --to-revisions service-desk-mcp-00042-abc=100
```

Cloud Run's page warns that a rollback updates routing immediately and that it does **not** re-run deployment health checks, so confirm the old revision is still healthy. The tag URL is reachable for your own tests; its token audience is still the service URL (§3.2).

### 6.3 Agent Engine, and rolling back safely

For Agent Engine the pages I read cover create, update, query and delete. The presentation for this module notes that a revision traffic split is documented as Preview; I could not confirm that on the pages I fetched, so **check the current Agent Runtime documentation before you plan a canary on it**. Without a platform split, the canary is yours to build: deploy the candidate as a *second* Agent Engine instance (a new `--display_name`, no `--agent_engine_id`), and let your caller or gateway send a percentage to it. The rollback is then to stop sending traffic to it, which is the same pointer move.

| Rollback hazard | Why | What to do |
| --------------- | --- | ---------- |
| **Code rolled back, data not** | Sessions, memory and a tuned adapter written by the new version may not suit the old one | Keep session and memory formats backward compatible for one release; test the way back |
| **Rolling back the agent but not the tool** | The agent and the MCP server are released separately (§3) | The release record (§4.2) lists both; roll back the pair, or keep tool changes additive |
| **A paused approval** | A Module 9 approval waiting across the deploy may not resume on the old version | Test pause, restart and resume across a rollout (Module 9 §6) |
| **Old revision deleted** | Cloud Run keeps revisions until you delete them | Keep the previous two; a rollback you cannot perform is a hope |

> **Common trap:** A rollback you have never practised. Put it in the lab (§10.4): roll forward, roll back, and run the Module 10 harness against the rolled-back version to prove it behaves like the baseline.

---

## 7. Running in production: identities, secrets, quotas and rate limits

```mermaid
flowchart TB
    CI["CI identity<br/>deploy only"] -->|"update agent"| AGT["Agent<br/>runtime service account"]
    AGT -->|"roles/run.invoker"| MCP["MCP service<br/>runtime service account"]
    MCP -->|"secretAccessor"| SEC[("Secret Manager<br/>ticketing API key")]
    AGT -->|"telemetry writer"| TR["Cloud Trace"]

    style CI fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style AGT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style MCP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SEC fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style TR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

### 7.1 One identity per workload

Least privilege, which Module 11 applied to tools, now applies to infrastructure. Create a runtime service account for each workload: the agent, the MCP service and the pipeline.

| Grant | Role or permission | Why it is narrow |
| ----- | ------------------ | ---------------- |
| Agent → MCP service | `roles/run.invoker` **on that service**, with an ID token whose audience is the service URL | Only the agent can call the tools |
| MCP service → its secret | `roles/secretmanager.secretAccessor` on that secret | The key is supplied at run time, never baked into the image |
| Agent → traces | `roles/telemetry.writer` (Module 12 §2.2) | Write-only telemetry |
| CI → agent | `aiplatform.reasoningEngines.update` | See the warning below |
| Deployer → Cloud Run | `roles/run.admin` on the service and `roles/iam.serviceAccountUser` on the runtime identity | Documented prerequisites for deploying with a custom identity |

By default an agent on Agent Engine runs as a **shared** platform service agent, and the documentation warns against granting secret access to it, since every agent in the project would inherit the grant. Set `--service_account` (§3.1), or use the documented agent identity option, so that each agent holds only its own permissions.

> **Enterprise reality:** The permission to update an agent is the permission to run code as that agent's identity. The CI identity is therefore a high-value target. Give it that one permission, use Workload Identity Federation so it holds no long-lived key (§5.3), and restrict which branch and repository may assume it.

### 7.2 Secrets

| Where | How the secret reaches the workload | Notes |
| ----- | ----------------------------------- | ----- |
| **Cloud Run** | `--set-secrets "ENV_VAR=SECRET:VERSION"` (or `--update-secrets` to add without clearing) | Pin a version for environment variables: they resolve when the instance starts, and an instance cannot start if the secret cannot be read |
| **Agent Engine** | A secret reference in the deployment's `env_vars`: `{"NAME": {"secret": SECRET_ID, "version": VERSION_ID}}` | The secret must be in the same project; the plain-list form of `env_vars` does not support secrets; grant the accessor role to the agent's own identity |

```python
# the agent or server reads the secret as an ordinary environment variable at run time
import os

TICKETING_API_KEY = os.environ["TICKETING_API_KEY"]   # injected from Secret Manager, absent from the image and the repository
```

```bash
# (terminal) Cloud Run: expose a secret to the MCP service
gcloud run deploy service-desk-mcp --image "$IMAGE_URL" \
  --update-secrets=TICKETING_API_KEY=ticketing-api-key:3
```

> **Common trap:** Baking `.env` into the image, or setting the key as a plain environment variable. Both put the secret in an artefact many people can read (the image, the revision's configuration). The Module 6 guide's production baseline already says the key belongs in a secret manager, and this is where it moves.

### 7.3 Quotas, rate limits and `429`

```mermaid
flowchart LR
    CALL["Model call"] --> R{"Response"}
    R -->|"200"| OK["Continue"]
    R -->|"429"| WHICH{"Which message?"}
    WHICH -->|"Resource exhausted,<br/>please try again later"| BO["Pay-as-you-go:<br/>backoff with jitter,<br/>capped attempts"]
    WHICH -->|"Too many requests.<br/>Exceeded the<br/>Provisioned Throughput"| SH["You passed what you bought:<br/>shed, queue or review<br/>the commitment"]

    style CALL fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style OK fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style WHICH fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style BO fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SH fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

Module 12 §6.1 explained dynamic shared quota and Provisioned Throughput. The operational question is what the agent *does* on a `429`. Google's error page gives two messages and different handling for each.

| You see | It means | First move |
| ------- | -------- | ---------- |
| `429` "Resource exhausted, please try again later." | Pay-as-you-go: shared capacity was busy | Retry with truncated exponential backoff; prefer the `global` endpoint; smooth traffic; ramp up gradually |
| `429` "Too many requests. Exceeded the Provisioned Throughput." | You passed the throughput you bought | Shed or queue the excess, or review the commitment (Module 12 §6.1) |
| Throttling at your own service | Cloud Run or Agent Engine instance limits | Tune minimum and maximum instances and per-instance concurrency from a load test |

The behaviour to teach is client-side. Backoff with **jitter** spreads retries so a burst does not return as a second burst, and a **cap** stops a retry loop from multiplying cost. This is the Module 12 iteration cap, applied to errors. ADK's model layer can retry for you in some configurations; whatever you rely on, test what happens when a `429` arrives on step three of five.

```python
# retry.py: capped exponential backoff with full jitter around a model or tool call (guide §7.3)
import os
import random
import time


class Throttled(Exception):
    """Raise this from your client wrapper when the service returns 429."""


def with_backoff(call, *, attempts: int | None = None, base_s: float = 0.5, cap_s: float = 8.0):
    attempts = attempts or int(os.environ.get("MAX_RETRIES", "4"))
    for n in range(attempts):
        try:
            return call()
        except Throttled:
            if n == attempts - 1:
                raise                                   # give up: a defined behaviour, not an endless loop
            time.sleep(random.uniform(0, min(cap_s, base_s * 2 ** n)))
```

> **Production baseline:** Count `429`s per minute (Module 12 §3.1) and alert on their rate. A rising rate with steady traffic means capacity or quota, and it is the signal to batch what can wait (Module 12 §5.5) or to buy capacity for the steady baseline.

> **Production baseline:** Quotas are checked in the console (Quotas and System Limits, filtered by the `aiplatform` metrics, with the API enabled). I did not find a published request quota for Agent Engine itself, so derive instance and concurrency settings from your own load test and record them in the release record.

---

## 8. Drift monitoring and feedback loops

```mermaid
flowchart LR
    LIVE["Live traffic"] --> SAMP["Sample N% of runs<br/>(redacted spans)"]
    SAMP --> J["Score with the<br/>calibrated judge<br/>(Module 10)"]
    J --> TR["Trend per specialist"]
    TR -->|"slipping"| AL["Alert + review queue"]
    AL --> H["Human confirms failure"]
    H --> GC["New golden case"]
    GC --> GATE["Next gate run<br/>includes it"]

    style LIVE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SAMP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style J fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style TR fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style AL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style H fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style GC fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GATE fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

### 8.1 What drift is

A golden set only knows the past. **Drift** is the world moving away from it: new incident types, new phrasing, a changed upstream tool, or a provider-side model update behind an alias. The gate passes, because the gate tests the golden set, while production quietly gets worse.

| Signal | From | What drift looks like |
| ------ | ---- | --------------------- |
| **Judge score on sampled traffic** | The Module 10 rubric over Module 12 spans | The trend slips while the golden set still passes |
| **Tool-error and loop rate; tokens per ticket** | Module 12 spans and metrics | New phrasing, new tools or a model update change the path the agent takes |
| **Input mix** | Counts per intent or specialist, compared with the golden set's mix | Traffic the benchmark barely covers |
| **User feedback and reopen rate** | The ticket system | Tickets the agent "resolved" come back |

### 8.2 A sampler you can build

The simplest drift monitor is a scheduled job: take a random sample of yesterday's runs, redact them, score them with the **calibrated** judge (Module 10 §5), and plot the mean per specialist. Sampling keeps the judge's cost bounded (judge calls are model calls, Module 12 §4.3), and a nightly judge run is a natural customer for batch prediction (Module 12 §5.5).

```python
# drift.py: sample runs, score them, and flag a specialist whose score slipped (guide §8.2)
import os
import random
import statistics


def sample_runs(runs: list[dict], share: float, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    k = max(1, int(len(runs) * share))
    return rng.sample(runs, k)


def drifted(scores_by_specialist: dict[str, list[float]], baseline: dict[str, float],
            tolerance: float | None = None) -> list[str]:
    tol = tolerance if tolerance is not None else float(os.environ.get("DRIFT_TOLERANCE", "0.08"))
    out = []
    for name, scores in scores_by_specialist.items():
        if scores and baseline[name] - statistics.mean(scores) > tol:
            out.append(f"{name}: mean {statistics.mean(scores):.2f} vs baseline {baseline[name]:.2f}")
    return out
```

Three rules keep this honest:

- **Redact first.** Sampled spans and prompts carry ticket text; put the Module 11 redaction in front of the sampler (Module 12 §2.4).
- **Use the calibrated judge.** An uncalibrated judge's trend is noise; Module 10's calibration set is the precondition.
- **Name an owner and a time limit** for the review queue. A low score that sits for a month is not monitoring.

### 8.3 The feedback loop closes at the gate

```mermaid
flowchart TB
    F["Production failure<br/>(low score, reopen, complaint)"] --> T["Triage:<br/>real failure?"]
    T -->|yes| C["Write a golden case<br/>(Module 10 §3)"]
    C --> S["Fix the prompt, tool or model"]
    S --> G["Gate runs the new case"]
    G --> R["Release"]
    T -->|no| N["Note: judge false alarm,<br/>recalibrate"]

    style F fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style T fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style R fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style N fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

Every confirmed failure becomes a golden case, and the golden-set hash in the release record (§4.2) changes. That is the one case where the hash *should* change, and the new baseline must be re-run on the new set before the next comparison.

> **Common trap:** Adding failures to the golden set and re-using the old baseline. The two sides then disagree on the case set, and `gate()` reports it ("case sets differ"). Re-run the baseline on the updated set.

---

## 9. Stretch: Terraform for the agent stack and online evaluation

Both topics are stretch. Compress this section if pacing slips; keep §5 and §10.4, because blocking a regression is the point of the module.

### 9.1 Terraform for the agent stack

```mermaid
flowchart LR
    TF["Terraform plan<br/>reviewed in a PR"] --> SA["Service accounts<br/>+ IAM bindings"]
    TF --> CR["Cloud Run service<br/>(MCP server)"]
    TF --> AE["Agent Engine resource<br/>(reasoning engine)"]
    TF --> SM["Secrets and<br/>alert policies"]

    style TF fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SA fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SM fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

The identities, bindings, secrets, Cloud Run service and alert policies of §3 and §7 are easier to review and reproduce as code than as console clicks. The Terraform Google provider has a `google_vertex_ai_reasoning_engine` resource for Agent Engine. I could not read the registry page's body when I checked (it returned only its title), so I have not confirmed which arguments it takes for service accounts, environment variables or secret references; read the provider documentation for your version before you write the module.

| Keep in Terraform | Keep out of Terraform |
| ----------------- | --------------------- |
| Service accounts and IAM bindings, the Cloud Run service shell, secret *containers*, alert policies, budgets | Secret *values* (they would land in state); the prompt text and model IDs, which the release record and the gate own |

> **Common trap:** Two systems changing the same revision. If Terraform and the pipeline both deploy the agent, each overwrites the other. Decide which one owns the deployable artefact (usually the pipeline) and which owns the surrounding infrastructure (Terraform).

### 9.2 Online evaluation on sampled traffic

§8.2's sampler is the do-it-yourself version of **online evaluation**: sample production traces, score them continuously, and watch the trend. Google's evaluation tooling describes managed monitors of this kind, with a choice of agent, trace filters, metrics and a sampling percentage. I could not confirm, from the pages available to me, the feature's current launch stage (Preview or generally available) or whether it alerts on drift by itself. Check both before you promise it, and wire your own alert on the score metric either way.

---

## 10. Hands-on lab: deploy, gate, and watch the gate block a regression

> **Status:** `labs/module-13/` does not exist yet. This section is a **preview** built from the outline's lab bullet and the earlier modules' labs. When the labs are written they become the runtime companion; reconcile the file names, minutes and outputs here with them. The Module 13 presentation says the same.

The outline's lab is one bullet: *deploy the incident team to Agent Engine and the MCP server to Cloud Run; wire a CI pipeline with an evaluation gate; push a regressed prompt and watch the gate block it.* The structure below follows it, and the two cloud deployments are **instructor-led**, because they need a Google Cloud project. The gate steps run offline against the Module 10 simulator.

| Lab | Title | Covers | Time |
| --- | ----- | ------ | ---- |
| — | Concept input | §2 to §8 walk-through | 25 min |
| 01 | Deploy the incident team to Agent Engine | H1: image test, deploy, service account, one traced ticket | 30 min |
| 02 | Deploy the MCP server to Cloud Run | H2: private service, invoker role, ID token, secret | 25 min |
| 03 | Wire the evaluation gate | H3: `ci_gate.py`, pipeline file, required check | 40 min |
| 04 | Push a regressed prompt | H4: the gate blocks it; fix it; practise a rollback | 30 min |

### 10.1 Planned layout

```text
labs/module-13/
├── README.md
├── lab-01-deploy-the-team.md
├── lab-02-deploy-the-mcp-server.md
├── lab-03-wire-the-gate.md
├── lab-04-regressed-prompt-and-rollback.md
├── ci_gate.py                  # §5.2: exit 1 when scorecard.gate() returns reasons
├── release.py                  # §4.2: the release record
├── retry.py                    # §7.3: capped backoff with jitter
├── drift.py                    # §8.2: sampler and drift check
├── ci/agent-gate.yml           # §5.3: the pipeline file (illustrative)
├── regressed/                  # the deliberately worse prompt for H4
├── outputs/                    # gate reports, release records
└── notebooks/, solutions/      # starter and solution notebooks, as in earlier modules
```

Keep the offline path, as Modules 9 to 12 did: the gate steps need no Google Cloud project, and the cloud steps are demonstrated by the instructor or run in a shared project.

### 10.2 H1 and H2 — Deploy the team and the server (30 + 25 min)

1. Build and run the incident team's image locally (`adk deploy docker`) and call it once. Fix any import failure here (§3.1).
2. Create three service accounts: agent, MCP service, pipeline. Grant only the roles in §7.1.
3. Deploy the MCP server to Cloud Run as a private service, with its secret from Secret Manager (§3.2, §7.2). Call it without a token and confirm the platform refuses; call it with an ID token and confirm the server then checks its own scopes.
4. Deploy the team to Agent Engine with `--service_account` and `--otel_to_cloud`. Send one ticket (`INC-2071`) and find its spans in Cloud Trace (Module 12 §2).
5. Check what the agent can *not* do: remove the invoker role and confirm the tool call fails with `403`, then restore it.

### 10.3 H3 — Wire the gate (40 min)

1. Produce the baseline and candidate runs with `run_eval.py` (§5.2) and write the margin in a file beside the golden set *before* you run anything.
2. Add `ci_gate.py`. Run it baseline-against-baseline (expect `PASS`, exit 0) and baseline-against-candidate.
3. Add the pipeline file (§5.3) and mark the job as a required check on the protected branch.
4. Write the release record (§4.2) from the passing run and attach `gate-report.json` to it.

### 10.4 H4 — Push a regressed prompt (30 min)

1. Make the "improvement": change the Diagnostics instruction so that three tickets you choose look better. Run those three and note that they pass.
2. Push the change. Watch the gate run the full holdout, repeated and paired, and **block** it with per-specialist reasons like the real output in §5.2. Read which specialist fell.
3. Fix the prompt (or revert it), push again, and watch the gate pass.
4. Practise the way back: deploy the passing version as a tagged revision with no traffic, send 5%, then shift traffic back to the previous revision (§6.2), and run the harness against the rolled-back version.
5. Add the failing case you found to the golden set (§8.3), re-run the baseline on the new set, and note the new golden-set hash.

### 10.5 What you should observe

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| Three chosen tickets pass; the full gate fails | A hand-picked sample confirms hope | §5.1 |
| The overall score moves little; one specialist moves a lot | Per-specialist non-inferiority | §5.2, Module 10 §6.4 |
| The gate passes baseline against itself | A gate must be able to pass and to fail | §5.2 |
| `403` from the MCP service after removing the invoker role | Two separate checks on one hop | §3.2, §7.1 |
| A `ModuleNotFoundError` in the first image test | The image has no lab `sys.path` | §2.2, §3.1 |
| Rolling back needs the old revision to still exist | Rollback is a pointer move | §6.2, §6.3 |
| The golden-set hash changes when you add a case | The hash defines what "pass" meant | §4.1, §8.3 |

### 10.6 Solution Build: the deployed copilot and the pipeline that guards it (template)

| Item | What to produce | Status |
| ---- | --------------- | ------ |
| Incident team deployed to Agent Engine, with its own service account | Resource name, service account, one traced ticket | |
| MCP server deployed to Cloud Run, private, secret from Secret Manager | Service URL, invoker binding, `403` test | |
| Release record | `outputs/release.json` naming prompts, models, adapter, image digest and golden-set hash | |
| CI pipeline with the evaluation gate as a required check | Pipeline file; margin and its owner | |
| A blocked regression and a passing fix | `gate-report.json` for each | |
| A rollback rehearsal | The commands run and the harness result after | |
| Drift sampler and a review-queue owner | `drift.py` run and a named owner | |

### 10.7 Validation scope for this preview

| Item | Status |
| ---- | ------ |
| `ci_gate.py` against the Module 10 outputs (§5.2) | **Run** in the repository's environment: baseline against the cheaper-Diagnostics candidate exited 1 with the output shown; baseline against itself exited 0 |
| `adk deploy agent_engine`, `cloud_run` flags (§3) | Checked against the installed `adk --help` (2.15.1) and the ADK pages; **not run**: they need a Google Cloud project |
| `gcloud run` traffic, secret and invoker commands (§3.2, §6.2, §7.2) | Checked against Cloud Run documentation; **not run** |
| Agent Engine secret-reference shape, scaling controls (§3.1, §7.2) | From the Agent Runtime documentation, partly via a model-extracted summary; **not run** |
| `release.py`, `retry.py`, `drift.py`, `mcp_auth.py` (§3.2, §4.2, §7.3, §8.2) | Syntax-checked only; `release.py` and `mcp_auth.py` need a repository and credentials to run |
| GitHub Actions file (§5.3) | **Illustrative**; not run |
| Agent Engine revision traffic split, Terraform arguments, online-evaluation stage (§6.3, §9) | **Not confirmed** from the pages I could read |

---

## 11. Bridging to the rest of the course

| Question this module raises | Answered in |
| --------------------------- | ----------- |
| What broke, what cost the most, and what would teams change? | Wrap-up — lessons learned; your gate reports and Module 12 cost reports are the evidence |
| How do we adopt this in our own estate, and in what order? | Wrap-up — adoption roadmap and learning path |
| How do I keep the Module 11 governance checklist current as the system changes? | Release record (§4.2) plus the Module 11 controls record: every release updates both |
| How do I deploy a tuned model safely? | Module 7 (the artefact) plus §4 here (the version) and §5 (the gate) |

```mermaid
flowchart LR
    M["Module 13:<br/>deployed behind<br/>an eval gate"] --> NEXT["Wrap-up:<br/>lessons learned"]
    NEXT --> LATER["Formative Review"]
    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LATER fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

---

## 12. Key takeaways

1. **Pick the target by control:** Agent Engine for the agent team, Cloud Run for the MCP server and other HTTP services, GKE only when you need the cluster. Stdio MCP servers cannot run on Cloud Run; deploy the HTTP transport.
2. **Test the image, not the folder:** the lab's `sys.path` tricks do not exist in a deployed image, so stage packages with `--extra_packages` and run the image locally first.
3. **A release is five things:** prompt, model ID, tuned adapter, tools, and the golden-set hash; write them in one release record, and treat an alias change as a release.
4. **The gate runs everything:** the full holdout, repeated, paired with the released baseline and reported per specialist, with a margin fixed before you look.
5. **Three hand-picked tickets prove nothing:** they confirm what the author hoped; the average hides the specialist that fell.
6. **A gate must be able to fail:** keep a deliberately regressed change and a baseline-against-itself run so you know the stage still discriminates; make it a required check.
7. **Canary exposes users; shadow exposes your bill and your side effects:** shadow runs use read-only or dry-run tools with approvals closed, and you keep the previous revision so rollback is a pointer move you have practised.
8. **One identity per workload, no key in the image:** invoker, secret accessor and update rights, each narrow; the permission to update an agent is the permission to run as it.
9. **A `429` is a signal, so retry politely and cap it:** read which message it is, back off with jitter, and cap attempts so retries do not multiply cost.
10. **Close the loop:** sample production, score it with the calibrated judge, and turn every confirmed failure into a golden case so the next gate run includes it.

---

## 13. Glossary

| Term | Definition |
| ---- | ---------- |
| **Agent Engine / Agent Runtime** | Google Cloud's managed runtime for agents; the ADK command and resource path keep the name Agent Engine (`reasoningEngines`) |
| **Cloud Run** | Google Cloud's managed container platform; hosts streamable-HTTP MCP servers |
| **GKE** | Google Kubernetes Engine; cluster-level control, awareness only in this course |
| **Release record** | One file naming the prompt, model, adapter, tool version and golden-set hash of a deployable version, with the gate result |
| **Golden-set hash** | A fingerprint of the benchmark, so scores are only compared on the same cases |
| **Evaluation gate** | A pipeline stage that runs the benchmark and fails the build when quality regresses |
| **Non-inferiority margin** | The largest drop in success you accept; fixed before the run |
| **Paired comparison** | Comparing baseline and candidate on the same cases, case by case |
| **Required check** | A CI job the protected branch needs to pass before a merge |
| **Workload Identity Federation** | Exchanging a CI platform's short-lived token for Google credentials, with no stored key |
| **Revision** | An immutable version of a Cloud Run service that can receive a share of traffic |
| **Traffic tag** | A label that gives a revision its own URL for testing |
| **Canary release** | Sending a small share of real traffic to a new version |
| **Shadow release** | Copying traffic to a new version and discarding its answers |
| **Rollback** | Returning traffic to the previous known-good revision |
| **Service account** | A non-human identity for a workload; one per workload |
| **`roles/run.invoker`** | The role that allows calling a private Cloud Run service |
| **ID token (OIDC)** | A Google-signed token whose audience is the receiving service's URL |
| **Secret Manager** | Google Cloud's store for secrets, injected into workloads at run time |
| **Backoff with jitter** | Retrying after randomised, growing delays, with a capped number of attempts |
| **Drift** | Production inputs or model behaviour moving away from what the golden set covers |
| **Online evaluation** | Scoring sampled production traces continuously |
| **Feedback loop** | Turning confirmed production failures into golden cases |
| **Infrastructure as code (Terraform)** | Describing identities, services and alerts in reviewed files |

---

## 14. References

**Agent Development Kit**

- Deploy overview — <https://adk.dev/deploy/>
- Deploy to Cloud Run — <https://adk.dev/deploy/cloud-run/>
- Deploy to GKE — <https://adk.dev/deploy/gke/>
- Evaluate agents (`adk eval`) — <https://adk.dev/evaluate/>

**Google Cloud: Agent Engine and Cloud Run**

- Agent Engine (Agent Runtime) overview — <https://docs.cloud.google.com/agent-builder/agent-engine/overview>
- Host MCP servers on Cloud Run — <https://docs.cloud.google.com/run/docs/host-mcp-servers>
- Gradual rollouts, rollbacks and traffic migration — <https://docs.cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration>
- Authenticate service-to-service — <https://docs.cloud.google.com/run/docs/authenticating/service-to-service>
- Configure secrets for Cloud Run — <https://docs.cloud.google.com/run/docs/configuring/services/secrets>
- Cloud Run service identity — <https://docs.cloud.google.com/run/docs/securing/service-identity>
- Secret Manager overview — <https://docs.cloud.google.com/secret-manager/docs/overview>
- Service accounts overview — <https://docs.cloud.google.com/iam/docs/service-account-overview>

**Google Cloud: quotas and errors**

- Error code 429 — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/error-code-429>
- Gen AI evaluation overview — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview>

**CI and identity**

- Workload Identity Federation — <https://docs.cloud.google.com/iam/docs/workload-identity-federation>
- `google-github-actions/auth` — <https://github.com/google-github-actions/auth>
- About protected branches (GitHub) — <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches>

**Infrastructure as code**

- Terraform: `google_vertex_ai_reasoning_engine` — <https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/vertex_ai_reasoning_engine>

**Release practice**

- Canarying releases (Google SRE Workbook) — <https://sre.google/workbook/canarying-releases/>
- Canary release (Martin Fowler) — <https://martinfowler.com/bliki/CanaryRelease.html>

**Model Context Protocol**

- Transports (streamable HTTP) — <https://modelcontextprotocol.io/specification/2025-06-18/basic/transports>

**Security**

- OWASP Top 10 for LLM Applications — <https://owasp.org/www-project-top-10-for-large-language-model-applications/>

---

> **Next module:** _Wrap-up — Lessons Learned & Adoption Roadmap_ (0.5 hour, then the 1-hour Formative Review): what broke, what cost the most, what teams would change, and a learning path for adopting the practices of Modules 1 to 13 in your own estate.
