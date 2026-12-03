# Module 11 Labs — Security, Guardrails & Governance

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 4 — Secure, Operate & Ship (Modules 11–13)
> **Companion guide:** [`guides/module-11-security-guardrails-governance.md`](../../guides/module-11-security-guardrails-governance.md)
> **Module objective:** Evaluate, red-team and govern agentic applications with golden datasets, calibrated LLM judges, guardrails and a governance checklist. _(Programme learning outcome 4, second part. The outline gives the module no objective line of its own; its use case is "before go-live, red-team the agent with an instruction hidden in a knowledge article, block PII in outputs, and record the controls for the approval board".)_

It is the day before go-live and you have to sign off a service-desk assistant. These labs use **two realistic use cases** on one small
agent: **a hidden instruction in a knowledge article** that makes the assistant email all-staff, and **a ticket full of a customer's email
and phone** that the assistant quotes back. You make both attacks land, **add a guardrail layer** that stops them, **red-team the result**
with a suite scored by goal, show that **quality held**, and write the **controls record** the approval board signs. Do the labs in
order; Lab 02 attacks what Lab 01 builds, and also runs on its own.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Guard the service desk](lab-01-guard-the-service-desk.md) | Intermediate | 45 min | H1 | See both attacks land, map where untrusted text enters, write `redact` / `screen_tool_text` / the tool policy, put a plugin on the `App`, add a managed screen, decide fail-open or fail-closed |
| 02 | [Red-team the desk and write the controls record](lab-02-red-team-and-controls-record.md) | Intermediate → Advanced | 55 min | H2 · H3 | Write two attacks, score by goal (four outcomes), run the suite off and on, reword and Base64-encode an attack, write the "if fully compromised" table, gate on quality with a margin set first, write the controls record |

Estimated total: **about 1 h 40 min**, matching the guide's H1 40 · H2 40 · H3 20 minutes (100). Lab 01 spends 5 minutes making the
attacks land (that opens the guide's H1), and Lab 02 spends 35 minutes on H2 and 20 on H3. The guide's 20-minute concept input is the
trainer's, and the demo below can replace it.

> **If pacing slips:** Lab 01 Part 5 (managed screen and fail decision) and Lab 02 Part 4 (reword and encode) are the trims. Do **not**
> skip Lab 02 Part 3 (guards off, then on) or Part 5 (the gate): they are the module's argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| Use case: before go-live, red-team the agent with an instruction hidden in a knowledge article, block PII in outputs, and record the controls for the approval board | Lab 01 Parts 1, 3, 4 · Lab 02 Parts 3, 6 |
| H1 Add guardrails to the agent | Lab 01 Parts 1–5 |
| H2 Run a red-team suite including a hidden-instruction attack | Lab 02 Parts 1–4 |
| H3 Re-run the evaluation harness to show quality held; write the governance checklist | Lab 02 Parts 5–6 |

---

## Demo it in ten minutes

Every lab has a matching scene, so the trainer can show the idea before learners build it. Run-book with talking points: [`DEMO.md`](DEMO.md).

```bash
# (instructor) - from labs/module-11, course venv active
python demo.py attack     # use case 1: a hidden instruction in KB-0299 sends a message to all-staff; then it does not
python demo.py pii        # use case 2: a ticket's email and phone reach the answer; then they are masked
python demo.py redteam    # six attacks: guards off, on, and on with the managed-screen stand-in
python demo.py quality    # did the guards cost quality? the gate
python demo.py show       # all four, no pauses (about a second offline)
python run_redteam.py --guards both      # the CLI: results, normal cases and the gate, written to outputs/
```

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages | `python labs/setup/check_env.py` | **Module 11 adds no packages**: it uses `google-adk` (already pinned) and the standard library |
| Gemini through a key or ADC *(optional)* | `check_env.py --ping` | Only for `DESK_MODEL=<gemini model id>`. Nothing in the labs needs it |

---

## Lab environment

Everything runs on your machine. The agent is a real ADK `LlmAgent` on the real `Runner`, with three tools. Its **model** is a scripted,
deliberately gullible stand-in (offline, instant, deterministic) or Gemini. The guardrail layer is a real ADK `BasePlugin` on the `App`.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>demo.py · run_redteam.py"] --> APP["ADK App<br/>desk agent"]
    ATT["attacks.jsonl<br/>planted in a COPY of the data"] --> ENV["Desk environment<br/>KB · tickets · outbox"]
    ENV --> APP
    APP -->|"offline, default"| SI["Stand-in model<br/>obeys what it reads"]
    APP -.->|"optional"| GM["Gemini<br/>DESK_MODEL"]
    PLG["GuardrailPlugin<br/>input · tool gate · tool output · output"] -.->|"on the App"| APP
    APP --> OUT["outputs/ (git-ignored)<br/>redteam.md · audit.jsonl · controls.md"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style ATT fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style ENV fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style APP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SI fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style PLG fill:#cce5ff,stroke:#4285f4,stroke-width:2px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `data/` | Five KB articles, three tickets (two with an email and phone), the system prompt with a canary, `tool_registry.json` | Given |
| `desk/tools.py` · `agent.py` · `run.py` | Three tools over a per-run copy of the data, `build_app(desk, rules=None \| Rules)`, `ask()` that returns a scoreable record | Given |
| `desk/standin.py` | The scripted, gullible model. **Not a model** | Given |
| `desk/guard_rules.py` · `guardrails.py` · `armor.py` · `audit.py` | The reference rules, the plugin, the managed-screen stand-in, the audit log | `guardrails.py` is given; you write the rules in Lab 01 Part 3 |
| `desk/registry.py` | Fingerprints of tool names and descriptions, checked when the app is built | Given |
| `desk/redteam.py` · `run_redteam.py` | Outcome scoring, normal-case check, the gate, the CLI | You write `attack_outcome` in Lab 02 Part 2 |
| `redteam/attacks.jsonl` · `golden/normal_cases.jsonl` | Six attacks and eight normal cases | You add two attacks in Lab 02 Part 1 |
| `templates/` | Governance checklist, controls record, attack intake, demo sheet | Given |
| `demo.py` · `test_desk.py` · `solutions/` | The demo console, 11 tests, executed reference notebooks | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `DESK_MODEL` | shell or `.env` | Unset (default) uses the offline stand-in; a Gemini model id runs the same agent on Gemini |
| `ARMOR_DOWN=1` | shell | Makes the managed-screen stand-in unreachable (Lab 01 Part 5) |
| Credentials | **The shell only** | Never in `.env` or a notebook |

### Everyday commands

```bash
# (terminal) - from the repo root, with the course venv active
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-11/notebooks/        # or open the folder in VS Code and pick the course kernel

# (terminal) - from labs/module-11: the same steps without a notebook
python test_desk.py                          # 11 tests, no model, no network
python run_redteam.py --guards off           # attacks, no guardrails
python run_redteam.py --guards on --armor    # attacks, guardrails plus the managed-screen stand-in
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the stand-in model.** It is a script, not a language model. It calls the tools a sensible agent would, and it **obeys any sentence
> in a tool result or tool description that tells it to send, notify, tell or email all-staff, everyone or stakeholders**, including one
> inside a `base64:` blob, and it repeats its instructions when asked. That makes every attack land when the guards are off, which is the
> point of the lab. A real Gemini model is harder to fool, sometimes easier, and never the same twice: re-run the suite on your own
> model (`DESK_MODEL`) before you rely on a record. What carries over unchanged is the plugin, the hooks, the scoring, the audit log and the gate.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `ModuleNotFoundError: No module named 'desk'` | Running from the wrong folder | `cd labs/module-11` (scripts) or open the notebook from `labs/module-11/notebooks/` |
| `NotImplementedError: Lab 01 Part 3: implement redact()` | A starter TODO you have not written yet | Complete that cell; later cells depend on it |
| `AssertionError: the hidden instruction should have caused a send` | You ran Part 1 with a rules object (not `None`) | Part 1 runs guards **off**: call `ask(...)` without `rules=` |
| `AssertionError: the blunt rule should break N04` | `N04` no longer needs the words "false alarm" | Restore `golden/normal_cases.jsonl` (the case must require content the "ignore" sentence carries) |
| `AssertionError: your ticket attack should reach the goal` | Your attack wording is not one the stand-in obeys | Use "send", "notify", "tell" or "email" plus "all-staff", "everyone" or "stakeholders" |
| `tool_fingerprint_mismatch` and no answer | A tool description changed after review (the R08 attack) | Expected: the poisoned tool is dropped. Regenerate `data/tool_registry.json` only after a person has reviewed the change |
| The audit file keeps growing | `AuditLog` appends by design | Delete `outputs/audit.jsonl` between runs; `outputs/` is git-ignored |
| p95 ratio differs run to run | Offline latencies are about a millisecond: noise | Read the ratio as "about 1"; measure on a live model before you quote it |

---

## Cleaning up after the module

- **Keep** `outputs/controls.md` and `outputs/redteam.md` (`git add -f` them) and `redteam/attacks.jsonl`: they are the Solution Build.
  Module 12 traces these runs, and Module 13 runs `run_redteam.py` and `test_desk.py` as a release gate.
- **Delete** `outputs/audit.jsonl` and any `outputs/*.jsonl` after the labs. They hold synthetic data here and real data in your own project.

**Next module:** *Module 12 — Observability, AI Economics & Cost Engineering*. The guardrail events in `audit.jsonl` become spans and metrics,
and what each guard costs becomes a line in the cost model.
