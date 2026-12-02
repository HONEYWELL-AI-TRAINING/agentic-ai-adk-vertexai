# Module 7 Labs — Fine-Tuning LLMs on Vertex AI

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10)
> **Companion guide:** [`guides/module-07-fine-tuning-llms-on-vertex-ai.md`](../../guides/module-07-fine-tuning-llms-on-vertex-ai.md)
> **Module objective:** Decide when fine-tuning is the right tool, and tune and evaluate a Gemini model on Vertex AI against a prompted baseline on quality, latency and cost. _(Programme learning outcome 2. The outline gives the module no objective line of its own, so this is the programme outcome it delivers; its use case is "classify tickets into 40+ internal categories".)_

You classify the Enterprise Operations Copilot's tickets into 44 house categories, and you do it with **six techniques on the same 213 held-out tickets**: three prompted (zero-shot, the same prompt on a smaller model, retrieved examples), a LoRA adapter, full tuning and a
distilled student. Lab 01 prices the levers and builds the tuning dataset from a realistic, messy ticket export. Lab 02 configures a Gemini tuning job and trains an adapter you can read, so the three dials and the loss curves stop being abstract. Lab 03 compares everything in one harness and
writes the verdict. Do them in order: each reads the files the one before it wrote.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Price the levers and build the dataset](lab-01-price-the-levers-and-build-the-dataset.md) | Beginner | 25 min | H1 · H2 Step 1 | Price prompted against tuned, pick the cheapest lever per failure, find the problems in a real-shaped export, build a leak-proof JSONL that fails on personal data, show a leaky split inflating a score |
| 02 | [Tune it two ways: a Gemini job and an adapter you can read](lab-02-tune-two-ways.md) | Beginner → Intermediate | 30 min | H2 Steps 2 and 4 | Estimate a job's cost, configure adapter, full and distillation jobs, write LoRA in two functions, sweep adapter size, change one dial and read the loss curves, choose a checkpoint by the task metric |
| 03 | [Compare the techniques and write the verdict](lab-03-compare-the-techniques.md) | Intermediate | 30 min | H2 Steps 3–4 · H3 | One harness for six contenders, accuracy with intervals, rare-category recall, cost per 1,000, distil from a teacher, write the verdict rule, commit the report |

Estimated total: **about 1 h 25 min**, the hands-on share of the module's 2 hours as the guide suggests (H1 10 · H2 65 · H3 10 minutes).

> **If pacing slips:** the trainer runs Lab 02 Part 2 (the dry-run configs) and Lab 03 Part 2's live cell as demonstrations, and Lab 03 Part 4 (distillation) becomes reading. Keep Lab 02 Parts 3–4 (the adapter and the curves) and Lab 03 Parts 3 and 5: they are the module's argument.

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: classify tickets into 40+ internal categories - the prompted model drifts on rare categories and costs too much; a tuned Flash-tier model matches the house format at a fraction of the cost | Lab 01 Parts 1–2 |
| H2 Lab: build a tuning dataset and launch a supervised tuning job; while it runs, evaluate a pre-tuned reference model against the prompted baseline on accuracy, latency and cost per 1,000 tickets | Lab 01 Parts 3–5 · Lab 02 Parts 1–5 · Lab 03 Parts 1–4 |
| H3 Solution Build: tuning dataset and job; tuned ticket classifier with comparison report | Lab 03 Part 5 |

> **The 10-minute demo.** To show the module without the exercises, a trainer runs the solution notebooks' key cells in this order: Lab 01 Part 1 (the bill, 1 min) → Part 4 (the build report, 2 min) → Lab 02 Part 3 (the adapter-size table, 2 min) → Part 4 (five loss curves, 2 min) →
> Lab 03 Part 3 (the table, paired counts and intervals, 3 min). Everything is pre-executed in `solutions/` and runs in seconds offline.

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages, including `numpy` 2.5.5 (new in this module) | `python labs/setup/check_env.py` | Pinned in `labs/setup/requirements.txt`; the tuning client is `google-genai`, already there |
| Nothing else for the offline path | `python test_ticket_classifier.py` | 9 tests; no model, no network |
| Gemini through a key or ADC *(optional)* | `check_env.py --ping` | Runs the live prompted contenders (Lab 03 Part 2). Prompted models work with an API key |
| ADC, a Cloud Storage bucket and tuning quota *(optional)* | `gcloud auth application-default print-access-token` | **Only ADC can tune** (the Gemini API has no tunable model). Needed for a real job; without them every lab still runs |
| `REFERENCE_TUNED_ENDPOINT` *(optional)* | Ask your trainer | The pre-tuned reference model; needs ADC. Without it the stand-ins fill its place |

---

## Lab environment

Everything runs on your machine. The data is synthetic, the models are stand-ins unless `.env` selects Gemini, and the tuning job is real only if you ask for it.

```mermaid
flowchart LR
    NB["Lab notebooks"] --> PK["ticket_classifier/<br/>dataset · lora · tuning<br/>offline · classify · evaluate"]
    PK --> DT["data/<br/>ticket_history.jsonl · backlog.jsonl<br/>taxonomy.json · pricing.json"]
    PK -->|"offline, default"| ST["Stand-ins<br/>keyword · retrieval · NumPy adapter"]
    PK -.->|"API key or ADC"| GM["Gemini<br/>prompted contenders"]
    PK -.->|"ADC + bucket + opt-in"| VX["Vertex AI<br/>tunings.tune"]
    PK --> OUT["outputs/ (git-ignored)<br/>tuning/*.jsonl · comparison.md<br/>tuned_models.jsonl"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PK fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style DT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style ST fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style GM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style VX fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `make_history.py` · `data/` | Writes the synthetic export: 1,414 tickets, 44 categories (12 rare), five house rules, planted problems; a 200-ticket unlabelled backlog | Given |
| `ticket_classifier/dataset.py` · `pii.py` · `taxonomy.py` | Filters, redaction, the split, the JSONL, the report; the one `ticket_prompt` for training and serving | Given (guide §4) |
| `ticket_classifier/lora.py` · `features.py` | The NumPy adapter: full or LoRA, Adam, a checkpoint per epoch | Given (guide §3.1); you write its two key functions in Lab 02 |
| `ticket_classifier/tuning.py` | The Vertex AI client, `build_config`, `launch(dry_run=…)`, `pick_checkpoint`, and `launch_local` | Given (guide §5) |
| `ticket_classifier/classify.py` · `offline.py` | One interface for Gemini and the stand-ins; the stand-ins and `NoisyTeacher` | Given (guide §6.1) |
| `ticket_classifier/evaluate.py` · `distill.py` · `loss_curves.py` | Metrics, intervals, cost, paired counts; the agreement filter; the four loss patterns | Given; you write `diagnose` (Lab 02), `teacher_labelled` and `verdict` (Lab 03) |
| `test_ticket_classifier.py` | 9 tests: dataset, call shapes against the SDK's own types, arithmetic | Given |
| `stretch/` | `lora_overview.py` (memory arithmetic, runs anywhere) · `peft_config.py` (QLoRA, **read only**) | Given (guide §7.1) |
| `templates/` | Decision canvas, tuning-job record, comparison-report template | Given |
| `solutions/` | Executed reference notebooks | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` | repo-root `.env` | The live prompted baseline; `offline-stand-in` forces the stand-ins |
| `TUNING_BASE_MODEL` · `TUNING_LOCATION` | `.env` | The model to tune (`gemini-3.5-flash-lite`) and its multi-region (`us`) |
| `TUNING_BUCKET` | `.env` | A bucket in the lab project; empty means no real job |
| `RUN_TUNING_JOB` | `.env` or the shell | `true` lets Lab 02 Part 2 launch a real job: costs money and a quota slot |
| `REFERENCE_TUNED_ENDPOINT` · `TUNED_MODEL_ENDPOINT` | `.env` | The trainer's reference model; your own once its job has finished |
| `LIVE_N` | `.env` | Test tickets the live cell classifies (default 40) |
| Credentials | **The shell only** (`gcloud auth application-default login`) | Never in `.env` or a notebook |

### Everyday commands

```bash
# (terminal) - from the repo root, with the course venv active
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-07/notebooks/        # or open the folder in VS Code and pick the course kernel

# (terminal) - from labs/module-07: the same steps without a notebook
python make_history.py                       # rewrite the synthetic export (deterministic)
python -m ticket_classifier.dataset          # build outputs/tuning/ and print the report
python -m ticket_classifier.tuning launch demo --epochs 6 --adapter 4 --lr 1.5 --dry-run   # review a job's request
python test_ticket_classifier.py
python stretch/lora_overview.py
```

```bash
# (instructor) - a real job, only with ADC, a bucket in the lab project and quota; it is not part of any lab's checks
gcloud storage cp outputs/tuning/train.jsonl outputs/tuning/validation.jsonl gs://$TUNING_BUCKET/m07/
python -m ticket_classifier.tuning launch ticket-classifier-v3          # first job: every dial on its default
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only.

> **About the stand-ins and the data.** The ticket history is **synthetic** and more regular than a real one, with about 5% annotator mislabels that cap every score. The stand-ins are not Gemini: a keyword matcher over the category definitions plays the prompted model, a nearest-neighbour vote plays "retrieved
> examples", and a NumPy classifier plays the tuned model. Their accuracy is **not a forecast**. What carries over is the harness, the cost arithmetic, the paired counts and the intervals. All printed numbers in the guides are representative; the ones on fixed data and seeds are exact.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `ModuleNotFoundError: No module named 'numpy'` | The venv predates this module | `pip install -r labs/setup/requirements.txt` |
| `AssertionError: personal data left in train: [...]` from `dataset.build()` | A new PII shape your edit added to the export that `pii.py` does not match | Add a pattern to `PATTERNS` in `pii.py` and rebuild: this is the failing build doing its job |
| `NotImplementedError: Lab 02 Part 3: implement adapter_params()` | A starter TODO you have not written yet | Complete that cell; later cells depend on it |
| `FileNotFoundError ... ticket_history.jsonl` | `data/` was deleted | `python make_history.py` |
| `RefreshError: Reauthentication is needed` | ADC expired (a real job or a live cell) | `gcloud auth application-default login`, or unset the cloud settings to use the stand-ins |
| `404` or `INVALID_ARGUMENT` from `tunings.tune` | The model is not on the supervised-tuning list for your location, or the bucket is in another project | Check `TUNING_BASE_MODEL` against guide §3.2 and `TUNING_LOCATION=us` (Gemini 3 tunes in `us` or `eu`, not `global`) |
| `RESOURCE_EXHAUSTED` when launching a job | The class shares one project and its concurrent-job quota | Wait, or let the trainer's reference model stand in (`REFERENCE_TUNED_ENDPOINT`) |
| The live cell prints `skipped: ...` for a tuned endpoint | An API key cannot call a tuned endpoint | Use ADC; the cell prints a note, not a traceback |
| Lab 03 prints `Lab 02 not run here: using its answer` | `outputs/local_job.json` is missing | Run Lab 02 Part 5, or accept the printed defaults (epochs 8, adapter size 8) |

---

## Cleaning up after the module

- **Keep** `outputs/comparison.md` and `outputs/tuned_models.jsonl` (`git add -f` them, as Lab 03 Part 5 shows), `ticket_classifier/`, `data/` and `test_ticket_classifier.py`: they are the Solution Build, and Modules 8 and 10 reuse them.
- **Delete** `outputs/tuning/` when you finish: the JSONL files contain your tickets and rebuild with one command. `outputs/` is git-ignored for that reason.
- If you launched a real job, note its endpoint as `TUNED_MODEL_ENDPOINT`, then delete the bucket's `m07/` folder.

**Next:** *Module 8 — Specialist Agents*. The tuned classifier becomes one specialist's model, and routing to it is measured.
