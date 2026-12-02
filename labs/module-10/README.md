# Module 10 Labs — Evaluating Agents & Tuned Models

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10)
> **Companion guide:** [`guides/module-10-evaluating-agents-tuned-models.md`](../../guides/module-10-evaluating-agents-tuned-models.md)
> **Module objective:** Evaluate, red-team and govern agentic applications with golden datasets, calibrated LLM judges, guardrails and a governance checklist. _(Programme learning outcome 4, first part. The outline gives the module no objective line of its own; its use case is "moving the Diagnostics specialist to a cheaper model - the harness answers with numbers per metric and per specialist".)_

FinOps wants the Diagnostics specialist on a cheaper model, and **you hold the release gate**. These labs build the harness that
decides, from three realistic jobs: **build the golden set and the harness** from real-shaped material (a benchmark, a routing
set and logged tickets full of email addresses and an injected instruction), **decide whether you can trust the judge** that
grades the answers (it agrees with people 80% of the time and still lets half the failures through), and **hold or ship the
model swap** with a per-specialist scorecard, a paired comparison and a margin you wrote down first. Do them in order; each
lab also runs on its own.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Build the harness on realistic cases](lab-01-build-the-harness.md) | Beginner → Intermediate | 45 min | H1 · H2 prelude | Read a 41-case golden set, curate a logged ticket without leaking personal data, catch a leaked few-shot example, run one case five times, write the three trajectory rules, point the same harness at the real Module 9 team |
| 02 | [Calibrate an LLM judge against human labels](lab-02-calibrate-the-judge.md) | Intermediate | 40 min | H2 | Label 20 answers, measure a judge by kappa and recall on failures, read every disagreement, fix the rubric, confirm on a fresh 20, probe position and verbosity bias |
| 03 | [Scorecard and a model swap](lab-03-scorecard-and-model-swap.md) | Intermediate → Advanced | 25 min | H3 | Run baseline and candidate with repeats, read a per-specialist scorecard, write the gate decision, see why the margin is fixed first, gate on the holdout, write the scorecard |

Estimated total: **about 1 h 50 min**, matching the guide's H1 45 · H2 40 · H3 25 minutes (110). The guide's 10-minute concept
input is the trainer's, and the demo below can replace it.

> **If pacing slips:** Lab 01 Part 2 (curate) and Lab 02 Part 1 (label 20 answers yourself) become pairs-and-reading: both have a
> fall-back that lets the rest run. Do **not** skip Lab 02 Part 4 (the fresh 20) or Lab 03 Parts 3 and 4: they are the module's argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: moving the Diagnostics specialist to a cheaper model - the harness answers with numbers per metric and per specialist | Lab 01 Parts 1, 4 · Lab 03 Parts 1–4 |
| H2 Lab: build the harness on the benchmark and routing sets; calibrate an LLM judge against 20 human-labelled answers; produce a scorecard for the current system and one model swap | Lab 01 Parts 1–5 · Lab 02 Parts 1–5 · Lab 03 Parts 1–5 |
| H3 Solution Build: evaluation harness; baseline scorecard | Lab 03 Part 5 · `run_eval.py` · `evalkit/` |

---

## Demo it in ten minutes

Every lab has a matching scene, so the trainer can show the idea before learners build it, and everything runs offline in about
a second of compute. Run-book with talking points: [`DEMO.md`](DEMO.md).

```bash
# (instructor) - from labs/module-10, course venv active
python demo.py cases      # the golden set: 41 cases, three sources, a logged ticket redacted, a leaked example caught
python demo.py flaky      # one case, five runs: 4 of 5 pass; a right answer with a skipped tool
python demo.py judge      # rubric v1 agrees 80%, catches 56% of failures; rubric v2 fixes it; the position-bias probe
python demo.py swap       # "cheaper Diagnostics model?": 27% cheaper, -17 points on Diagnostics, the gate says HOLD
python demo.py live       # the same harness over the REAL Module 9 team
python demo.py show       # scenes 1-4, no prompts (about a second offline)
python run_eval.py --label baseline --repeats 3        # the CLI a CI job would call (Module 13)
```

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages | `python labs/setup/check_env.py` | **Module 10 adds no packages**: the harness is standard library, and the judge and the live team use `google-genai` and `google-adk` (already pinned) |
| Module 9's incident team (the system under test) | `python -c "import sys; sys.path.insert(0, 'labs/module-09'); import incident_team"` | Used by Lab 01 Part 4 and `demo.py live`; without it the labs still run on the simulator |
| Gemini through a key or ADC *(optional)* | `check_env.py --ping` | Only for the live judge (`LAB_JUDGE=gemini`) and a live team. Nothing in the labs needs it |

---

## Lab environment

Everything runs on your machine. The **system under test** is one of two things, behind one interface: a seeded **simulator of
agent behaviour** (offline, instant, deterministic per seed) or the real Module 9 team. The **judge** is a rule-based stand-in
that reads the same numbered rubric a Gemini judge reads, or Gemini itself.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>demo.py · run_eval.py"] --> GS["golden.jsonl<br/>41 cases"]
    GS --> RN["evalkit.runner<br/>one run -> one record"]
    RN -->|"offline, default"| SIM["Simulator<br/>baseline · cheap"]
    RN -.->|"optional"| M9["Module 9 team<br/>(stand-in or Gemini)"]
    RN --> JG["Judge<br/>stand-in or Gemini"]
    JG --> SC["scorecard · gate<br/>per specialist"]
    SC --> OUT["outputs/ (git-ignored)<br/>*.judged.jsonl · scorecard.md"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style GS fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style RN fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SIM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M9 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style JG fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SC fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `build_golden.py` · `golden.jsonl` · `data/` | Merges the Module 1 benchmark, the Module 8 routing set and 12 curated logged tickets; adds tier, owner, reference, cause terms, evidence and a stratified split; flags a leaked prompt example | Given (guide §3) |
| `evalkit/stats.py` · `metrics.py` | Wilson interval, paired bootstrap, kappa, percentile; trajectory, routing, cost | Given (guide §4); you rewrite the trajectory rules in Lab 01 |
| `evalkit/simulate.py` | The seeded simulator: baseline and `cheap` profiles, eight failure modes | Given. **Not an agent and not a model** |
| `evalkit/runner.py` · `m09.py` | One run -> one record; reuses Module 1's `classify_outcome`; the Module 9 team adapter | Given (guide §4.5) |
| `evalkit/judge.py` | Rubric v1 and v2, the stand-in judge, the Gemini judge, `calibrate`, the pairwise swap probe | Given (guide §5); you write the rubric in Lab 02 |
| `evalkit/scorecard.py` · `report.py` | Per-specialist scorecard, paired table, the gate, the scorecard writer | Given (guide §6.4); you write `decide()` in Lab 03 |
| `calibration/` | Two sets of 20 answers and the raters' labels | Given |
| `run_eval.py` · `demo.py` · `test_evalkit.py` | The CLI, the demo console, 13 tests | Given |
| `templates/` | Case intake checklist, judge acceptance bar, swap decision record, scorecard, demo sheet | Given |
| `solutions/` | Executed reference notebooks | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `LAB_JUDGE` | `.env` or shell | `gemini` uses the live judge; anything else (default) uses the offline stand-in |
| `JUDGE_MODEL` | `.env` | The live judge; use a different, stronger model than the agent's. Falls back to `AGENT_MODEL` |
| `AGENT_MODEL` · `DIAGNOSTICS_MODEL` | `.env` | The live team (`--system m09`); the second one is how you evaluate a swap |
| `PRICE_INPUT_PER_MTOK` | `.env` | Cost in a live run. The simulator reads `data/pricing.json` (illustrative) |
| Credentials | **The shell only** | Never in `.env` or a notebook |

### Everyday commands

```bash
# (terminal) - from the repo root, with the course venv active
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-10/notebooks/        # or open the folder in VS Code and pick the course kernel

# (terminal) - from labs/module-10: the same steps without a notebook
python build_golden.py                       # rebuild golden.jsonl and data/evidence.json (deterministic)
python make_calibration.py                   # rebuild the two 20-answer sets
python run_eval.py --label baseline --repeats 3
python run_eval.py --label candidate --profile cheap --repeats 3
python test_evalkit.py                       # 13 tests, no model, no network
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the simulator and the stand-in judge.** The simulator draws a failure mode per run from a profile and builds the
> answer and tool calls that mode implies, so the harness, the judge and the gate can be built in seconds. Its numbers are
> **illustrations**: 27% cheaper and 17 points worse on Diagnostics describe the *mechanism*, not any Gemini model. The stand-in
> judge is a set of rules and is stricter and more consistent than a language model: it will reach kappa 1.0 where Gemini may not.
> What carries over unchanged is the record shape, the metrics, the calibration protocol, the paired comparison and the gate.
> Run `python demo.py live` and `LAB_JUDGE=gemini` to measure your own.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `FileNotFoundError ... golden.jsonl` | The file was deleted | `python build_golden.py` |
| `golden set rejected: GB01: no human-written reference` | A case you added has no `reference` | Write one; the harness refuses to score a case it cannot trust |
| `NotImplementedError: Lab 01 Part 2: implement curate()` | A starter TODO you have not written yet | Complete that cell; later cells depend on it |
| `AssertionError: vague criteria: [2]` (Lab 02) | A rubric line names no check the stand-in knows | Write a checkable criterion (the cause, "appears in the evidence", "exceed the user's request") |
| `AssertionError: still below the bar on fresh answers` | Your rubric is missing a criterion for a failure type | Read the Part 3 disagreements again; fix the rubric, not the labels |
| `RefreshError: Reauthentication is needed` | `LAB_JUDGE=gemini` or `--system m09` with expired ADC | `gcloud auth application-default login`, or unset `LAB_JUDGE` and use the simulator |
| `case sets differ: 41 baseline, 20 candidate` | The two runs used different splits or case files | Run both on the same `golden.jsonl` and split, in one session |
| Lab 03 prints `HOLD` for a specialist you did not change | The group is small, so its interval is wide | Add cases to that group (Lab 01 Part 2) before you read a verdict into it |

---

## Cleaning up after the module

- **Keep** `outputs/scorecard.md`, `outputs/baseline.judged.jsonl` and `golden.jsonl` (`git add -f` the scorecard and the baseline
  run): they are the Solution Build, and Module 11 extends the adversarial cases, Module 12 traces these runs and Module 13 runs
  `run_eval.py` as the CI evaluation gate.
- **Delete** `outputs/*.jsonl` after the labs: they contain answers (synthetic here, real in your own project). `outputs/` is git-ignored.

**Next module:** *Module 11 — Security, Guardrails & Governance*. The adversarial tier of this golden set becomes a red-team suite, and a
guardrail is judged by the same harness.
