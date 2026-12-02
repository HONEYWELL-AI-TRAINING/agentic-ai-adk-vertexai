# Lab 02 — Tune it two ways: a Gemini job and an adapter you can read

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~30 minutes |
| **Covers** | H2 Step 2 (upload and launch the job) · H2 Step 4 (loss curves and the checkpoint) |
| **Guide sections** | §3.1–§3.2 · §5.1–§5.5 · §6.4 · §7.1 · §8.2 |
| **Notebook** | [`notebooks/lab-02-tune-two-ways.ipynb`](notebooks/lab-02-tune-two-ways.ipynb) · solution in [`solutions/`](solutions/lab-02-tune-two-ways.ipynb) |
| **You will need** | Lab 01's build (the notebook re-runs it in a second). A real job needs ADC, `TUNING_BUCKET` and quota; **without them the notebook runs a local job and a dry run, and loses nothing** |

## Learning objectives

By the end of this lab you will be able to:

1. Read a supervised tuning file and estimate a job's cost from its tokens and epochs before you launch it.
2. Configure a Gemini tuning job for three techniques (supervised adapter, supervised full, distillation) and say which fields differ.
3. Explain LoRA with two functions: what is frozen, what is trained, and how many numbers that is for each adapter size.
4. Change one dial at a time and name what each loss curve shows: still learning, converged, overfitting.
5. Choose a checkpoint by the task metric rather than the loss, and record the choice.

```mermaid
flowchart LR
    DEV["Your code<br/>google-genai client<br/>location: us"] -->|"gcloud storage cp"| GCS["Cloud Storage<br/>train.jsonl · validation.jsonl"]
    DEV -->|"tunings.tune(...)"| JOB["Tuning job<br/>supervised, adapter"]
    GCS --> JOB
    JOB --> CK["Checkpoint per epoch<br/>one endpoint each"]
    CK --> EP["Default checkpoint<br/>the endpoint you call"]
    DEV -.->|"offline: launch_local"| LOC["Local job<br/>NumPy adapter<br/>same three dials"]

    style DEV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style GCS fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style JOB fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style CK fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style EP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style LOC fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

> **Only ADC can tune.** The Gemini API and AI Studio have no tunable model (guide §3.2). With a `GOOGLE_API_KEY` everything in this module runs except the real job. The local job is the offline twin: it trains an adapter
> with the platform's three dials (`epochs`, `adapter_size`, `lr_multiplier`) on the same tickets, so the loss curves, the diagnosis and the checkpoint choice are real work, not a recording.

---

## Part 1 — The tuning file and the first estimate (5 min)

A tuning file is JSONL, one example per line, with the same `systemInstruction` and user turn that serving will send. Training is billed as **tokens in the file × epochs**.

```python
# (notebook)
train_lines = (tuning_dir / "train.jsonl").read_text().splitlines()
TRAIN_TOKENS = sum(tx.estimate_tokens(line) for line in train_lines)
cost = ev.training_cost("gemini-3.5-flash-lite", TRAIN_TOKENS, EPOCHS)       # EPOCHS = 5, an assumption
```

**Representative output:**

```text
train.jsonl: 745 examples · validation.jsonl: 108 · test_records.jsonl stays local: 213 tickets
...
Training tokens ≈ 89,919 × 5 epochs at $3.00 per 1M = $1.35
```

| Notice | Why |
| ------ | --- |
| About $1.35 for a first job | Training is cheap. The real cost of tuning is the labelling, the audit and running the pipeline (Module 12) |
| The estimate counts JSON syntax too | It is a planning figure at four characters a token. After a real job, `summary(job)["billable_tokens"]` is what you were charged for: compare the two |
| `test_records.jsonl` is not uploaded | The job sees the validation file only. The test set is read once, in Lab 03 |

## Part 2 — Launch the job, and see the other techniques (6 min)

`tuning.launch(..., dry_run=True)` builds the exact request the SDK would send. Leave every hyperparameter `None` for the first job: Google's advice is to submit the first job on the defaults, then change one dial at a time.

```python
# (notebook)
first = tuning.launch("ticket-classifier-v3", dry_run=True)
if CAN_TUNE and os.getenv("RUN_TUNING_JOB") == "true":       # opt in: a real job costs money and a quota slot
    real = tuning.launch("ticket-classifier-v3")
```

**Representative output:**

```json
{"base_model": "gemini-3.5-flash-lite",
 "training_dataset": {"gcs_uri": "gs://<your-bucket>/m07/train.jsonl"},
 "config": {"tuned_model_display_name": "ticket-classifier-v3",
            "labels": {"module": "m07", "taxonomy": "v3", "technique": "sft_adapter"},
            "validation_dataset": {"gcs_uri": "gs://<your-bucket>/m07/validation.jsonl"}}}
```

Three techniques, three configs. They differ in few fields, which is the point: the technique is a **request**, not a different system.

```text
supervised, adapter (default)  (defaults only)
supervised, full               {'tuning_mode': 'TUNING_MODE_FULL'}
distillation                   {'method': 'DISTILLATION', 'base_teacher_model': 'gemini-3.5-flash'}
```

| Technique | What trains | Use it when | Caveat |
| --------- | ----------- | ----------- | ------ |
| Supervised, adapter | A small adapter; the base is frozen | The default for Gemini; the usual choice | Adapter size 1–16 sets capacity (Part 3) |
| Supervised, full | Every weight | A big dataset and budget | The SDK has the mode; **which models accept it is on the supported-models page**. The dry run only builds the request |
| Distillation | A student learns a teacher's outputs | You have unlabelled tickets and a strong teacher | Check the current documentation for supported pairs; Lab 03 Part 4 does it by hand with calls you already have |
| Preference / reinforcement | Not covered | Preferences, or multi-step reasoning | `TuningMethod` names them; this module does not use them |

Then the local job, so the rest of the lab has something to read:

```text
QUEUED -> PENDING -> RUNNING -> SUCCEEDED (0.05 s)
train loss      [1.44, 0.84, 0.53, 0.36, 0.24]
validation loss [1.67, 1.26, 1.03, 0.97, 0.94]
```

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCELLED: tunings.cancel
    SUCCEEDED --> [*]

    classDef run fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    classDef done fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    classDef bad fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    class RUNNING run
    class SUCCEEDED done
    class FAILED,CANCELLED bad
```

> **Common trap:** Running a real job in a shared project without checking quota. Concurrent jobs are a quota, with at least one per project by default: a class sharing one project queues. That is why the lab never launches a real job unless you set `RUN_TUNING_JOB=true`.

## Part 3 — What an adapter is: LoRA by hand (8 min)

Full tuning changes all of `W`, which is `d × C` numbers. LoRA freezes the pre-trained `W0` and learns an update `A @ B`, where `A` is `d × r` and `B` is `r × C`. The rank `r` plays the part of the platform's **adapter size**.
Here `d = 4096` hashed text features and `C = 44` categories; `W0` is a base that knows the *domain* of a ticket (deploy, db, iam) but not the house categories or rules.

```python
# (notebook) you write these two
def adapter_params(d: int, c: int, rank: int | None) -> int: ...      # d * c, or rank * (d + c)
def merged_weight(w0, a, b): ...                                      # w0 + a @ b
```

```mermaid
flowchart LR
    X["Ticket features<br/>d = 4096"] --> W0["W0 frozen<br/>knows domains"]
    X --> A["A  (d × r)<br/>trained"]
    A --> B["B  (r × C)<br/>trained"]
    W0 --> S["sum"]
    B --> S
    S --> Y["44 category scores"]

    style X fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style W0 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style A fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style Y fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Sweep the adapter size, with every other dial at its default:

**Representative output** (exact on the fixed data and seed):

```text
adapter size   trainable  val accuracy  val loss
1                  4,140         61.1%      1.77
2                  8,280         68.5%      1.44
4                 16,560         79.6%      1.16
8                 33,120         81.5%      0.94
16                66,240         78.7%      1.01
full             180,224         79.6%      0.75
```

| What the sweep says | Concept |
| ------------------- | ------- |
| Adapter size 1 cannot separate 44 categories | Too little capacity underfits, whatever the epochs |
| Size 8 matches (here, edges) full tuning on **18%** of the numbers | The base already knows the domains; the adapter only has to learn the within-domain differences |
| Size 16 is no better than 8 | More capacity with a small dataset memorises. Google: larger means a longer job and more data needed |
| Full tuning has the lowest validation **loss** and a lower accuracy | A loss is a proxy (Part 5). The validation set is 108 tickets: differences of a few points are noise |

> **Why this is the right picture for Gemini:** you do not see Gemini's weights, so the platform trains the adapter for you. The mechanism is this one at a very different scale. For an open model the same idea needs a GPU: read
> [`stretch/peft_config.py`](stretch/peft_config.py) (QLoRA with Hugging Face PEFT; **read, do not run**) beside `ticket_classifier/lora.py`, and run `python stretch/lora_overview.py` for the memory arithmetic: an 8B model is 16 GB at 16 bits and 4 GB at 4 bits.

## Part 4 — Change one dial, then read the curves (7 min)

You write `diagnose`: the four patterns of guide §5.4, from two lists of numbers. Then run job A on the defaults and four more jobs, each with **one** change.

| Pattern | What you see | What to do |
| ------- | ------------ | ---------- |
| Data problem | The first training loss is above 10 | Stop. Check the dataset against Lab 01 |
| Overfitting | Validation loss lowest before the end and rising, training loss still falling | An earlier checkpoint, fewer epochs, more varied data |
| Still learning | Validation loss still falling at the end | More epochs, a higher multiplier, more data |
| Converged | Both flatten | Judge the checkpoint on the task metric |

**Representative output** (exact on the fixed data and seed):

```text
A  defaults          final train/val loss 0.24/0.94  -> still learning
B  epochs 5 -> 20    final train/val loss 0.02/1.31  -> overfitting
                     Validation loss was lowest at evaluation 5 of 20: use that checkpoint, fewer epochs, or more varied data.
C  adapter 8 -> 2    final train/val loss 1.09/1.44  -> still learning
D  lr x1 -> x0.25    final train/val loss 1.02/1.35  -> still learning
E  lr x1 -> x4       final train/val loss 0.09/1.29  -> overfitting
                     Validation loss was lowest at evaluation 2 of 5: use that checkpoint, fewer epochs, or more varied data.
```

```mermaid
flowchart TD
    C["Read both curves"] --> A{"First training<br/>loss above 10?"}
    A -->|yes| D["Data problem:<br/>stop, check the dataset"]
    A -->|no| B{"Validation lowest before<br/>the end and rising,<br/>training still falling?"}
    B -->|yes| O["Overfitting:<br/>earlier checkpoint,<br/>fewer epochs"]
    B -->|no| E{"Validation still<br/>falling at the end?"}
    E -->|yes| U["Still learning:<br/>more epochs,<br/>higher multiplier"]
    E -->|no| V["Converged:<br/>score on the task metric"]

    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style B fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style E fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style D fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style O fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style U fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style V fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

What to notice:

- The defaults (job A) are **not finished**: five epochs leave the curve still falling. Defaults are a start, not an answer.
- Job B overshoots: 20 epochs drive training loss to 0.02 while validation loss climbs. The best epoch is earlier than the last.
- Jobs C (a small adapter) and D (a slow learning rate) both read "still learning" for different reasons: C plateaus **high** (1.44), D is simply slow. The pattern says what the curve does, not what the level is worth.
- Job E (a fast rate) reaches its best epoch at **2** of 5, then degrades: one dial, a large effect.

> **Common trap:** Changing the data and a dial in the same run. If job B is better you cannot say why, and you cannot repeat it. Hold the data fixed while you move the dials.

## Part 5 — Choose the checkpoint by the task metric (4 min)

The platform saves about one checkpoint per epoch for short jobs and gives each its own endpoint. Loss is a proxy, so score each checkpoint on the **validation** tickets with the task metric, promote the winner, and read the test set once (Lab 03).

```python
# (notebook) you write this
def best_checkpoint(job, x_val, y_val) -> int: ...      # the 1-based epoch with the highest validation accuracy; earlier on a tie
```

**Representative output:**

```text
best checkpoint: epoch 8 of 20 (validation accuracy 83.3%); the last one scores 79.6%
lowest validation LOSS is at epoch 5 - the task metric and the loss need not agree
Saved outputs/local_job.json for Lab 03: {'epochs': 8, 'adapter_size': 8, 'lr_multiplier': 1.0, 'chosen_from': 'job B (20 epochs)', 'val_accuracy': 0.8333}
```

Against a real job, the same step is `tuning.pick_checkpoint(job, score)`: it scores every `tuned_model.checkpoints[i].endpoint` and sets `default_checkpoint_id` through `UpdateModelConfig` (guide §6.4). Record the job in
[`templates/tuning-job-record.md`](templates/tuning-job-record.md): dials, what changed, the curve pattern, the checkpoint and how you chose it.

---

## Checkpoint questions

<details>
<summary>1. Job A, on defaults, reads "still learning". Why not simply set epochs to 50?</summary>

Job B shows what happens: at 20 epochs training loss is 0.02 and validation loss has risen from its minimum at epoch 5. More epochs fit the training tickets, including their noise (here, about 5% annotator mislabels). Change one dial in a small step, re-read the curves and let the validation task metric choose.
</details>

<details>
<summary>2. Adapter size 8 trains 18% of the numbers of full tuning and scores as well. When would you pick a bigger adapter, and what would you need first?</summary>

When the task is complex and the dataset large enough to use the capacity. Size 16 here did not help, because 745 examples cannot feed 66,000 trainable numbers. The prerequisite is more varied data, not a bigger dial.
</details>

<details>
<summary>3. The lowest validation loss is at epoch 5, but epoch 8 has the best validation accuracy. Which do you ship, and why?</summary>

Epoch 8, because the task metric is what you are paid for and the loss is a proxy: cross-entropy punishes confident wrong answers across the whole distribution, while accuracy counts tickets. With 108 validation tickets the difference is small, so also look at rare-category recall, and prefer the earlier checkpoint on a tie.
</details>

<details>
<summary>4. Why does the lab send only train.jsonl and validation.jsonl to the job, and keep the test records local?</summary>

If the job sees the test set, or you pick a checkpoint or a dial by test score, the test number stops measuring what it says: validation chooses, test reports, once. It is also the only set you can hold up to a reviewer as unseen.
</details>

<details>
<summary>5. In production, a real job succeeds but its billable tokens are double your estimate. What do you check first?</summary>

The job's `tuning_data_stats`: the examples it kept, any it dropped, and the token count it billed. A count that differs from your file is the cheapest bug you will find (a wrong file, a truncated example, an epoch default you did not expect). Fix the estimate or the file before reading loss curves.
</details>

---

## Clean up

Keep `outputs/local_job.json`: Lab 03 rebuilds your chosen job from it. If you launched a real job by mistake, cancel it with `tuning_client().tunings.cancel(name=...)`. A finished tuned model costs nothing until you call it, and calls to
its endpoint are billed at 1.5 times the base price outside the `global` endpoint (Lab 03 Part 3).

**Next:** [Lab 03 — Compare the techniques and write the verdict](lab-03-compare-the-techniques.md)
