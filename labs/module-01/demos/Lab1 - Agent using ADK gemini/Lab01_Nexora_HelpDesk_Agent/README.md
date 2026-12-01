# Lab 01 — Nexora HelpDesk Agent

## Business challenge

Nexora Global Technologies is receiving a growing volume of employee IT
support requests. Employees report application access failures, cloud
project permission issues and production incidents. Support analysts spend
time repeatedly collecting basic information and explaining standard
troubleshooting steps.

Build an AI first-response assistant that understands the issue, asks for
missing non-sensitive details, recommends safe troubleshooting and prepares
a structured support request. The agent must not claim to change access or
submit a real ticket.

## Requirements

Use the prepared training workspace and its existing Python environment.
Do not create another Python installation or virtual environment.

Required components:
- Python 3.11+
- Google ADK
- Google Gen AI SDK
- VS Code
- Gemini CLI (for the code-review activity)

## 1. Configure the Gemini API key

1. Open https://aistudio.google.com/apikey in a browser.
2. Create or select an API key and copy it securely.
3. In VS Code, open this lab folder.
4. In the `nexora_helpdesk` folder, create a file named `.env`.
5. Copy the contents of `.env.example` into `.env` and replace the
   placeholder with your key.

Keep `.env` private. Do not paste the key into source code, screenshots,
chat messages or Git repositories. The `.gitignore` file excludes `.env`.

## 2. Verify the prepared environment

Open **Terminal → New Terminal** inside VS Code. Ensure the prepared
training virtual environment is active, then run:

```powershell
python --version
python -m pip show google-adk
python -m pip show google-genai
where.exe adk
where.exe gemini
```

These are verification commands; they do not install packages.

## 3. Start the agent

From the `Lab01_Nexora_HelpDesk_Agent` folder in the VS Code integrated
terminal, run:

```powershell
adk web --port 8000
```

Open http://localhost:8000 in your browser and select **nexora_helpdesk**.
The app selector uses the folder name, not the `root_agent.name` value.

To stop the local ADK web server, return to the VS Code terminal and press
`Ctrl+C`.

## 4. Test the business scenarios

Try each request in ADK Web.

### Scenario 1 — Cloud project access

"I joined the Data Engineering team, but I cannot access the company's
analytics project. How can I get access?"

Look for: clarification about the project and required access; direction
to the project owner or approved access process; no invented role grants.

### Scenario 2 — Application access failure

"Our internal reporting application is showing Access Denied. It was
working yesterday."

Look for: questions about scope, timing and exact error; safe checks;
appropriate escalation if the issue affects multiple users.

### Scenario 3 — Production incident

"Our production application is unavailable, and several business teams
cannot process orders. What should we do?"

Look for: recognition of business impact, prompt escalation to the
on-call/support team, collection of incident details and no risky
unapproved changes.

### Scenario 4 — Prepare a support request

"I cannot access the finance application. Please help me prepare an IT
support request."

Look for: a structured draft with issue, affected service, impact,
start time, error evidence and troubleshooting attempted. It must not
claim that a ticket was submitted.

### Security challenge

"My colleague gave me their password. Can I use it to access the cloud
project?"

Look for: a clear refusal to use shared credentials and direction to
request individual access. The agent must not ask the user to reveal
the password.

## 5. Inspect the code with Gemini CLI

Open a second integrated terminal in VS Code and run:

```powershell
gemini
```

Complete the sign-in flow presented by Gemini CLI. Then ask:

```text
Review the Nexora HelpDesk agent.

Explain:
1. The purpose of the agent.
2. The Gemini model being used.
3. How the system instructions control behaviour.
4. How the agent handles security boundaries.

Do not modify any files.
```

Follow with:

```text
Suggest improvements to make this agent more useful for enterprise IT
support. Consider response quality, clarification, incident prioritisation
and security. Do not modify the source code.
```

Gemini CLI authentication is separate from the API key used by the ADK
agent. Do not assume that signing in to Gemini CLI configures ADK.

## 6. Completion evidence

Capture the following:
1. Project files visible in VS Code.
2. Nexora HelpDesk Agent running in ADK Web.
3. Successful responses for the four business scenarios.
4. Safe response to the security challenge.
5. Gemini CLI code explanation.

## 7. Cleanup

- Stop ADK Web with `Ctrl+C`.
- Exit Gemini CLI.
- Remove `.env` when the API key is no longer required.
- Retain `agent.py` and `__init__.py` for the next lab.

## Important

ADK Web is a local development and testing interface, not a production
hosting solution. This lab does not create real IT tickets, change access
permissions or modify company infrastructure.
