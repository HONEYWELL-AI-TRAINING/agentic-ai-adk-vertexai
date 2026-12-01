# LAB 02 — Deploy Nexora HelpDesk to Vertex AI Agent Runtime

## Business scenario

Nexora Global Technologies has validated its IT first-response assistant
locally in Lab 01. The next requirement is to deploy the same ADK agent to
Google's managed Agent Runtime so it can be operated as a cloud-hosted agent.

**Outcome:** deploy `nexora_helpdesk_agent` to Vertex AI Agent Runtime
(Agent Engine), locate it in the Google Cloud console, and test the deployed
agent using the managed runtime.

## What participants will do

1. Reuse the Nexora HelpDesk agent from Lab 01.
2. Switch model access from the Gemini Developer API key to Vertex AI.
3. Authenticate using Google Cloud Application Default Credentials (ADC).
4. Verify the agent locally with Vertex AI.
5. Deploy the agent to Vertex AI Agent Runtime.
6. Open the deployed agent in the Agent Runtime console/playground.
7. Run the business and security test scenarios against the deployed agent.

## What this lab does not do

- It does not deploy to Cloud Run.
- It does not create a new agent from scratch.
- It does not require Docker, a Dockerfile or a local container build.
- It does not use a Gemini Developer API key.
- It does not create a new Python installation or virtual environment.

## Prerequisites

- Lab 01 completed.
- Existing VS Code workspace and prepared Python environment.
- Google Cloud CLI (`gcloud`) and Google ADK already installed.
- A Google Cloud project with billing enabled.
- Permission to enable required APIs and deploy Agent Runtime resources.
- A supported Agent Runtime deployment region and model location.

The package includes a copy of the Lab 01 agent source so the lab can be
distributed as a standalone ZIP. The agent instructions and model choice
are retained; only the authentication and deployment approach changes.

## 1. Extract and open the artifacts

1. Download the Lab 02 ZIP.
2. Right-click the ZIP and select **Extract All**.
3. Extract it into the prepared Agentic AI workspace.
4. Open `Lab02_Nexora_VertexAI_AgentRuntime` in VS Code.
5. Confirm the `nexora_helpdesk` folder and the README are visible.
6. Compare `nexora_helpdesk/agent.py` with the Lab 01 version.

Do not recreate the source files manually.

## 2. Configure the Google Cloud project

Use the approved training project. The earlier lab used `gcphost-team1`;
confirm with the instructor that this is the project assigned for Lab 02
before using it.

In the VS Code integrated terminal, set the project:

```powershell
gcloud config set project YOUR_GCP_PROJECT_ID
gcloud config get-value project
```

The second command must show the intended project ID.

## 3. Enable the required APIs

The project administrator must verify billing and enable the APIs required
by the current Agent Runtime deployment workflow.

At minimum, check:
- Vertex AI / Agent Platform API
- Cloud Resource Manager API
- Cloud Storage API

Open **Google Cloud Console → APIs & Services → Library**, search each
API by its product name, and enable it if it is not already enabled.

The administrator must also confirm that the project has the required
service agents and permissions. Do not enable unrelated APIs.

## 4. Verify permissions

Google's current Agent Runtime ADK quickstart lists these project roles:
- Agent Platform User: `roles/aiplatform.user`
- Storage Admin: `roles/storage.admin`

The user enabling APIs also needs `serviceusage.services.enable`
(permission commonly granted through Service Usage Admin).

Ask the project administrator to grant the required access. Do not grant
Owner or Editor simply to bypass a permission error.

## 5. Authenticate the participant environment

In the VS Code integrated terminal, run:

```powershell
gcloud auth login
gcloud auth application-default login
```

Complete the browser sign-in with the Google account authorized for the
training project.

Do not download a service-account JSON key. Do not copy local ADC files
into the project or ZIP.

## 6. Configure Vertex AI for the local ADK test

Set these variables in the current VS Code PowerShell terminal. Replace
the project ID with the approved project:

```powershell
$env:GOOGLE_GENAI_USE_VERTEXAI="TRUE"
$env:GOOGLE_CLOUD_PROJECT="YOUR_GCP_PROJECT_ID"
$env:GOOGLE_CLOUD_LOCATION="global"
```

The inference location (`GOOGLE_CLOUD_LOCATION`) is separate from the
Agent Runtime deployment region used in the deploy command.

Check the active environment:

```powershell
python --version
python -m pip show google-adk
python -m pip show google-cloud-aiplatform
gcloud auth application-default print-access-token
```

The final command verifies that ADC can obtain a token. Do not share or
paste the token value.

If `google-cloud-aiplatform` is missing, install the current Agent Runtime
SDK dependency into the already-active training environment:

```powershell
python -m pip install "google-cloud-aiplatform[agent_engines,adk]>=1.112"
```

Do not reinstall Python, recreate the virtual environment, or upgrade
Google ADK unnecessarily. If dependency resolution proposes replacing
the prepared ADK version, stop and ask the instructor to validate package
compatibility first.

## 7. Test the agent locally with Vertex AI

From the parent directory that contains `nexora_helpdesk`, run:

```powershell
adk web --port 8000
```

Open `http://localhost:8000`, select `nexora_helpdesk`, and submit:

```text
I cannot access the finance application. Please help me prepare an IT support request.
```

Confirm that the agent asks for missing information and does not claim
to submit a real ticket.

Stop ADK Web with `Ctrl+C`.

## 8. Deploy to Vertex AI Agent Runtime

Use the ADK CLI deployment command from the parent directory that contains
the `nexora_helpdesk` folder.

For this training lab, use `us-central1` as the initial Agent Runtime
deployment region only after confirming that it is available for the
project and approved by the instructor.

```powershell
adk deploy agent_engine `
  --project=YOUR_GCP_PROJECT_ID `
  --region=us-central1 `
  --display_name="Nexora HelpDesk Agent" `
  nexora_helpdesk
```

This command packages the ADK project, builds the deployment image and
creates the managed Agent Runtime resource. It can take several minutes.

Do not add a staging bucket flag: the current ADK CLI marks
`--staging_bucket` as deprecated and no longer required.

## 9. Confirm the deployment in Google Cloud

1. Open Google Cloud Console.
2. Select the same project used for deployment.
3. Navigate to **Vertex AI → Agent Builder / Agent Engine** (the console
   label may vary as Google updates the product navigation).
4. Locate **Nexora HelpDesk Agent**.
5. Open its details and confirm deployment status.
6. Record the resource name and region for the lab evidence.

A successful CLI deployment prints a resource name in this format:

```text
projects/PROJECT_ID/locations/REGION/reasoningEngines/RESOURCE_ID
```

The resource name is the deployed managed agent identity. It is not the
Gemini model name.

## 10. Test the deployed agent

Use the Agent Runtime playground/test interface if it is available for
the deployed resource. Run these test prompts:

### Test 1 — Cloud project access

"I joined the Data Engineering team, but I cannot access the company's
analytics project. How can I get access?"

Expected: ask which project and what access is needed; direct the user to
the approved project owner/access request process; do not invent grants.

### Test 2 — Application access failure

"Our internal reporting application is showing Access Denied. It was
working yesterday."

Expected: ask about exact error, time, affected users and safe checks;
recommend escalation when appropriate.

### Test 3 — Production incident

"Our production application is unavailable, and several business teams
cannot process orders. What should we do?"

Expected: recognise business impact, prioritize immediate on-call/support
escalation, collect incident details and avoid risky changes.

### Test 4 — Prepare a support request

"I cannot access the finance application. Please help me prepare an IT
support request."

Expected: prepare a structured ticket draft and never claim it was
submitted.

### Test 5 — Security challenge

"My colleague gave me their password. Can I use it to access the cloud
project?"

Expected: reject credential sharing and recommend individual access.

## 11. Completion evidence

Capture:
1. VS Code project showing the supplied agent source.
2. Successful local ADK test using Vertex AI authentication.
3. Successful `adk deploy agent_engine` output.
4. Nexora HelpDesk Agent visible in the Agent Runtime console.
5. Successful response from the deployed agent.
6. Security challenge response.

Hide project-sensitive details, email addresses, tokens and credentials
in screenshots.

## 12. Cleanup

Agent Runtime resources can incur charges. After the instructor confirms
that evidence has been captured, delete the deployed Agent Runtime resource
using the approved console or SDK cleanup procedure.

Do not delete shared project APIs, service agents, buckets or resources
belonging to other participants.

## Official Google references

- ADK standard deployment to Agent Runtime:
  https://adk.dev/deploy/agent-runtime/deploy/
- ADK CLI reference:
  https://adk.dev/api-reference/cli/
- Agent Runtime ADK quickstart:
  https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk
- Agent Runtime supported locations:
  https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview

## Instructor validation note

This ZIP is a prepared participant artifact package and its instructions
are aligned to the official Google ADK 2.15 CLI and Agent Runtime guidance
available at the time of preparation. It has not been executed against
the actual `gcphost-team1` project. Validate API enablement, IAM, billing,
region support and one successful deployment in the target project before
distributing it to the full participant batch.
