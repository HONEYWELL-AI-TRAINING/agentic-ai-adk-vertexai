# Lab 03 — Compare the techniques and write the verdict

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~30 minutes |
| **Covers** | H2 Steps 3–4 (baseline against tuned, the final comparison) · H3 (Solution Build: the comparison report) |
| **Guide sections** | §2.3 · §4.6 · §6.1–§6.4 · §7.2 · §8.2–§8.3 |
| **Notebook** | [`notebooks/lab-03-compare-the-techniques.ipynb`](notebooks/lab-03-compare-the-techniques.ipynb) · solution in [`solutions/`](solutions/lab-03-compare-the-techniques.ipynb) |
| **You will need** | Lab 02 Part 5's `outputs/local_job.json` (if it is missing, the notebook uses Lab 02's answer and says so). Optional: Gemini through `.env` for the live cell; `REFERENCE_TUNED_ENDPOINT` from your trainer for the reference model |

## Learning objectives

By the end of this lab you will be able to:

1. Run several classifiers through one harness and report accuracy with an interval, macro-F1, rare-category recall, valid-reply rate and cost per 1,000 tickets from the tokens used.
2. Credit tuning only for what it adds beyond "use the smaller model" and beyond "retrieve a few examples".
3. Compare an adapter with full tuning, and a distilled student with its teacher, and say what each result does and does not prove on 213 test tickets.
4. Build a distillation dataset with an agreement filter, and measure the student on human labels, never on the teacher's.
5. Write a verdict as a rule (adopt, retune, reject) that could run in CI, and commit the report and the model record.

```mermaid
flowchart LR
    T["213 test tickets<br/>never uploaded"] --> C1["1 prompted, flash<br/>(today)"]
    T --> C2["2 prompted, flash-lite<br/>same prompt"]
    T --> C3["3 prompted + 5 retrieved<br/>examples"]
    T --> C4["4 tuned adapter<br/>(LoRA)"]
    T --> C5["5 tuned, full weights"]
    T --> C6["6 distilled student"]
    C1 --> M["Accuracy + interval · macro-F1<br/>rare recall · valid replies<br/>tokens → cost per 1,000"]
    C2 --> M
    C3 --> M
    C4 --> M
    C5 --> M
    C6 --> M
    M --> R["comparison.md<br/>+ tuned_models.jsonl"]

    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C3 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style C4 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C5 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C6 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style M fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

> **Common trap, read first:** Contenders 1–6 run on **offline stand-ins**, not Gemini. The zero-shot stand-in matches the ticket against the definitions; the retrieval one votes among the five nearest past tickets; the tuned ones are the NumPy adapter.
> Their accuracy is **not a forecast** for Gemini. What carries over is the harness, the cost arithmetic and the *shape* of the comparison. The live evidence comes from the optional cell in Part 2 and from the reference model.

---

## Part 1 — One harness, every contender (5 min)

Every contender sits behind `classify(ticket) -> Prediction` and reports the tokens it used, so cost comes from usage and not from a guess. You write the number the module is really about: **rare-category recall**.

```python
# (notebook) you write this
def rare_recall(preds, tickets) -> tuple[float, int]: ...      # (share of rare-category tickets predicted correctly, how many there were)
```

**Representative output:**

```text
213 test tickets, never uploaded and never used to choose anything · 22 are in rare categories
✅ Part 1 checks passed: rare-category recall 68.2% on 22 tickets
```

Twenty-two tickets. Hold that number in your head for the rest of the lab: every rare-category figure below carries an interval of roughly ±20 points.

## Part 2 — The prompted ladder (6 min)

Three prompted contenders, each isolating one thing: today's baseline; the **same prompt on the smaller model** (so tuning is not credited for the saving a smaller model gives); and a short prompt with the five most similar past tickets retrieved as examples.

**Representative output** (offline stand-ins; exact on the fixed data):

```text
| Contender | Accuracy (95% interval) | Macro-F1 | Rare-category recall | Valid replies | Tokens in / out | Cost per 1,000 |
| 1 prompted, flash (today)             | 70.0% (63.5%–75.7%) | 0.664 | 68.2% (n=22) | 100.0% | 1475 / 5 | $2.25 |
| 2 prompted, flash-lite (same prompt)  | 70.0% (63.5%–75.7%) | 0.664 | 68.2% (n=22) | 100.0% | 1475 / 5 | $0.45 |
| 3 prompted, 5 retrieved examples      | 77.9% (71.9%–83.0%) | 0.683 | 50.0% (n=22) | 100.0% |  361 / 4 | $0.12 |
```

| Observation | Meaning |
| ----------- | ------- |
| Rows 1 and 2 are identical but for price | A fifth of the bill from the model size alone, with no tuning |
| Row 3 reaches 77.9% with a 361-token prompt | Retrieval of examples is a lever in its own right (in-context learning, no training). Price it before you tune |
| Row 3's rare-category recall is *lower* than row 1's | Retrieved neighbours come from a training set where rare categories have 4–10 examples. A definition in the prompt covers a rare category from its first day |

**Optional, Gemini only.** The cell below the table runs the same prompted contenders live on about 40 test tickets (`LIVE_N`), at the lowest thinking level, with the baseline constrained to a JSON enum and the tuned model unconstrained. It
also runs `REFERENCE_TUNED_ENDPOINT` and `TUNED_MODEL_ENDPOINT` when they are set and you are on ADC. Without Gemini it prints `Offline: the live Gemini contenders are skipped.` Compare rows **within** that cell, not against the table:
it scores a different, smaller subset.

```text
# representative, live (non-deterministic): your numbers will differ
prompted, AGENT_MODEL          accuracy 7x.x% (n=40) · valid 100% · p50 ~900 ms · tokens ~1500/9
```

> **Common trap:** Reading a live number from 40 tickets as a result. Forty tickets give an interval wider than 25 points. Use the live cell to confirm the call shape, the valid-reply rate and the token counts; use the full test set for the comparison.

## Part 3 — The tuned contenders (7 min)

Rebuild your Lab 02 job (epochs 8, adapter size 8) and add **full tuning** on the same dials. Both sit behind the short prompt on a `us` endpoint, priced at 1.5 times the base.

**Representative output:**

```text
Trainable numbers: adapter 33,120 · full 180,224

| 4 tuned adapter (LoRA)  | 81.2% (75.4%–85.9%) | 0.735 | 50.0% (n=22) | 100.0% | 79 / 4 | $0.06 |
| 5 tuned, full weights   | 77.9% (71.9%–83.0%) | 0.672 | 40.9% (n=22) | 100.0% | 79 / 5 | $0.06 |

Tuned right where the baseline was wrong: 41 tickets · the other way round: 17

Baseline's biggest confusions (gold -> predicted):
  4 x avail.service_down -> deploy.artifact_missing
  3 x ord.order_stuck -> mon.dashboard_broken
  3 x mon.alert_noise -> avail.service_down
  2 x avail.pod_crashloop -> iam.mfa_lockout
1 prompted, flash (today)    rare recall 68.2%  95% interval 47%–84%  (n=22)
4 tuned adapter (LoRA)       rare recall 50.0%  95% interval 31%–69%  (n=22)
```

Read the output in this order (guide §6.2), because each step stops a different mistake:

| Step | What it tells you here |
| ---- | ---------------------- |
| Valid-reply rate | 100% for all: a classifier that emits a code from a lookup cannot ramble. A live tuned model can, which is why the live harness counts a non-code reply as a failure |
| Paired counts | 41 tickets fixed, 17 broken: tuning is not a strict improvement. The 17 are worth reading before you ship |
| The baseline's confusions | The prompted stand-in's errors are vocabulary overlap across domains; the tuned model learned the house convention from examples |
| Rare-category recall with its interval | 68% against 50% looks like a loss; the intervals (47–84% and 31–69%) overlap, so 22 tickets **cannot** tell them apart |
| Cost | $0.06 against $2.25 per 1,000 tickets: the prompt, not the model, is the cost |

What this teaches even offline:

- The adapter (33,120 numbers) beats full tuning (180,224) on the test set: capacity you cannot feed with 745 examples is capacity that memorises.
- Two accuracies a few points apart have overlapping intervals; the paired counts and confusions carry more information than the headline number.
- If a rare category matters, the fix is **more labelled examples** of it, not more epochs (guide §4.6).

> **Serving from `global`:** a tuned endpoint costs 1.5 times the base price outside the `global` endpoint. The cost row would fall by about 40% if you copied the model to `global` (about $0.03 per 1,000 tickets), at the price of data residency and CMEK, which `global` does not support. The prices are in `data/pricing.json` with their source and date.

## Part 4 — Distillation: let a teacher label the backlog (7 min)

`data/backlog.jsonl` holds 200 recent tickets with **no label**. A strong model can label them; a small student can learn from those labels with the short prompt. You write the agreement filter: keep a label only if the teacher returns the same valid code across three calls.

```mermaid
flowchart LR
    U["200 unlabelled<br/>tickets"] --> TL["Teacher: prompted model<br/>3 calls per ticket"]
    TL --> V{"Same valid<br/>code 3 times?"}
    V -->|yes| K["Keep with the<br/>teacher's label"]
    V -->|no| X["Reject, count"]
    K --> S["Student trains on<br/>teacher labels"]
    H["Human labels<br/>(train split)"] -.->|"optional: add"| S
    S --> E["Score on the<br/>HUMAN test labels"]

    style U fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TL fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style V fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style K fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style X fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style E fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

```python
# (notebook) you write this; offline the teacher is the retrieval stand-in wrapped in NoisyTeacher (it samples, like a model at temperature > 0)
def teacher_labelled(tickets, teacher, votes=3) -> tuple[list[dict], int]: ...
```

**Representative output:**

```text
Backlog 200 · kept 162 · rejected 38 (the teacher disagreed with itself)

teacher (sampled, 5 retrieved examples)    accuracy 72.3% · rare recall 50.0%
6a student: teacher labels only            accuracy 74.2% · rare recall 22.7%
6b student: teacher + human labels         accuracy 79.8% · rare recall 50.0%
```

| Observation | Concept |
| ----------- | ------- |
| 38 of 200 labels rejected | The agreement filter is a cheap proxy for the teacher's confidence, not a guarantee of correctness |
| The student (74%) lands near its teacher (72%) | A student cannot learn what the teacher never got right: the teacher's errors are the ceiling |
| Rare recall collapses to 23% for the student | The teacher labelled few rare tickets (they are rare in the backlog too) and the filter dropped some more |
| Adding the human labels recovers it (80%, 50%) | Human labels are the audited anchor. Distillation **extends** them, it does not replace them |

Live, the teacher is `classify.prompted(...)` on the strong model and the student job is `tuning.launch` on the file from `distill.to_jsonl(labelled)`: a distillation job is just another tuning job
(or `build_distillation` if your project has the Gemini teacher-student pair, guide §7.2).

> **Common trap:** Evaluating the student on the teacher's labels. It scores near 100% and tells you nothing. Keep a small human-audited set, score on it, and treat the teacher's error rate as the ceiling.

## Part 5 — The verdict, and the report you commit (5 min)

A verdict is a rule applied to evidence. You write it so that the same rule could gate a release in CI (Module 10 builds the harness, Module 13 the gate):

| Rule | Outcome |
| ---- | ------- |
| Candidate not cheaper per 1,000 tickets | `reject`: tuning bought nothing you can bank |
| Accuracy more than 2 points below the baseline | `retune` |
| Rare-category recall interval entirely below the baseline's recall | `retune`: more labelled rare examples |
| Otherwise | `adopt`, with a watch item if rare recall is lower but the intervals overlap |

**Representative output:**

```text
Verdict for the tuned adapter against today's baseline: ADOPT
  - cost per 1,000 tickets $0.06 against $2.25
  - accuracy 81.2% against 70.0%
  - watch item: rare-category recall is lower, but the intervals overlap
```

The notebook then writes the two artefacts worth keeping (guide §8.3): `outputs/comparison.md` (the table, the paired counts, the training estimate and the verdict) and a line in `outputs/tuned_models.jsonl` (what the version was trained on, its dials, its scores and its verdict).

```text
Training estimate: 90,112 tokens x 8 epochs = $2.16; on token cost alone it pays for itself after about 985 tickets.
```

At 50,000 tickets a month the training run pays for itself in a day; the real costs are the labelling, the audit and the pipeline (Module 12). Commit what records the measurement, not the derived data:

```bash
# (terminal) - from the repo root
git add labs/module-07/ticket_classifier labs/module-07/data labs/module-07/make_history.py labs/module-07/test_ticket_classifier.py
git add -f labs/module-07/outputs/comparison.md labs/module-07/outputs/tuned_models.jsonl
git status labs/module-07/outputs        # outputs/tuning/ must NOT be staged: it contains your tickets
```

> **Production baseline:** run `python test_ticket_classifier.py` and the evaluation in CI. Fail the build when the tuned model's accuracy or rare-category recall falls below the recorded release, or its cost per 1,000 tickets rises. Keep the prompted baseline as the fallback
> for a service with no SLA: supervised fine-tuning is not a covered service.

---

## Checkpoint questions

<details>
<summary>1. Row 3 (five retrieved examples, no training) scores 77.9% and the tuned adapter 81.2%. What would you do before paying for tuning?</summary>

Check whether the gap is real: the intervals (71.9–83.0% and 75.4–85.9%) overlap, and the paired counts say which tickets differ. Then weigh what tuning adds beyond retrieval: a prompt of 79 tokens instead of 361 (about 2× cheaper per call, here $0.06 against $0.12 per 1,000), and no retrieval index to run. If volume is low, retrieval is the cheaper lever.
</details>

<details>
<summary>2. The tuned model's rare-category recall is 50% against the baseline's 68%. Is it worse? What would you do?</summary>

Not demonstrably: 22 tickets give intervals of 31–69% and 47–84%, which overlap. It is a watch item, not a verdict. The remedy is more labelled examples of the rare categories (the data, not the dials) and a larger rare-category test set, then re-run the same harness.
</details>

<details>
<summary>3. The student trained on teacher labels scores 74%, above its teacher's 72%. Does distillation beat the teacher?</summary>

No. The 2-point gap is inside the noise (n = 213), and the student's rare recall fell to 23%. A student is bounded by the teacher's labels. Its value is cost: the same behaviour with a short prompt on a small model. Beating a teacher needs better labels, not a bigger student.
</details>

<details>
<summary>4. Why is the test set read once, after the checkpoint and dials were chosen on validation?</summary>

Each time you look at test, change something, and look again, the test set becomes a second validation set and its number no longer means what it says. If you do iterate on it, say so in the report and collect a new test set.
</details>

<details>
<summary>5. In production, the next release's tuned model scores one point higher on accuracy but costs 30% more per 1,000 tickets. What decides the release, and where is that written down?</summary>

The verdict rule, written before the run: here a candidate that is not cheaper is rejected, and one point is inside the margin. Writing the rule in code (Part 5), recording each version in `tuned_models.jsonl` and failing CI on a regression is what stops a release being argued from a single number.
</details>

<details>
<summary>6. Which contender would you actually ship on this evidence, and what would you keep?</summary>

The tuned adapter behind the short prompt, with the prompted baseline kept as the fallback and the rare categories on a watch list. Re-run the comparison on a live Gemini model and the reference endpoint first: the stand-ins show the harness and the cost shape, not Gemini's quality.
</details>

---

## Clean up

Keep `outputs/comparison.md` and `outputs/tuned_models.jsonl`; they are the Solution Build's artefacts for this module. Delete `outputs/tuning/` when you finish (it holds your tickets). If you launched a real job, note its endpoint in `.env` as
`TUNED_MODEL_ENDPOINT` and delete the bucket's `m07/` folder when you no longer need the files.

**Next module:** *Module 8 — Specialist Agents*. Three specialists each need a model: you will decide which one runs on the tuned endpoint (guide §6.5) and measure whether routing to it helps.
