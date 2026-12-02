# Lab 01 — Price the levers and build the dataset

| | |
| --- | --- |
| **Level** | Beginner |
| **Duration** | ~25 minutes |
| **Covers** | H1 (the use case) · H2 Step 1 (build and audit the dataset) |
| **Guide sections** | §1 · §2.2–§2.3 · §4.2–§4.6 · §8.1–§8.2 |
| **Notebook** | [`notebooks/lab-01-price-the-levers-and-build-the-dataset.ipynb`](notebooks/lab-01-price-the-levers-and-build-the-dataset.ipynb) · solution in [`solutions/`](solutions/lab-01-price-the-levers-and-build-the-dataset.ipynb) |
| **You will need** | Nothing from earlier modules, no key and no cloud. The labs run on the offline stand-in unless `.env` selects Gemini |

## Learning objectives

By the end of this lab you will be able to:

1. Price a prompted classifier and a tuned one for the same volume, and separate the saving that comes from a smaller model from the saving that comes from tuning.
2. Match a failure to the cheapest lever that fixes it, and name the one failure in the list that only tuning fixes.
3. Find the problems a real ticket export carries: stubs, retired labels, labels typed into the text, repeat filings and personal data.
4. Build a Vertex AI tuning dataset whose build counts every drop and **fails** if personal data survives.
5. Show, with a number, how a split that looks sensible leaks and inflates a score.

```mermaid
flowchart LR
    H["ticket_history.jsonl<br/>1,414 tickets"] --> Q["Quality filters<br/>count every drop"]
    Q --> M["Merge repeat filings<br/>drop conflicting groups"]
    M --> R["Redact personal data<br/>fail if any survives"]
    R --> S["Split per category<br/>oldest to newest"]
    S --> T["train.jsonl<br/>validation.jsonl<br/>(uploaded)"]
    S --> X["test_records.jsonl<br/>(stays local)"]

    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style Q fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style M fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style R fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style T fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style X fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

---

## Part 1 — The use case and its bill (5 min)

Every new ticket in the Enterprise Operations Copilot needs a category from the house taxonomy: 44 codes, five house rules and a long tail of 12 rare
categories. The prompted baseline lists every definition, rule and example in its system prompt, and pays for that prompt on **every call**.

```python
# (notebook)
SYSTEM_TOKENS = {"prompted": tx.estimate_tokens(tx.SYSTEM_PROMPTED), "tuned": tx.estimate_tokens(tx.SYSTEM_TUNED)}
options = {
    "prompted, gemini-3.5-flash (today)": (SYSTEM_TOKENS["prompted"], ev.price_for("gemini-3.5-flash", tuned_endpoint=False, region="global")),
    "prompted, gemini-3.5-flash-lite": (SYSTEM_TOKENS["prompted"], ev.price_for("gemini-3.5-flash-lite", tuned_endpoint=False, region="global")),
    "tuned flash-lite, us endpoint (1.5x)": (SYSTEM_TOKENS["tuned"], ev.price_for("gemini-3.5-flash-lite", tuned_endpoint=True, region="us")),
}
```

**Representative output** (token counts are estimates at four characters a token; prices from `data/pricing.json`, read 2 December 2026):

```text
Prompt tokens per call: prompted 1,425 · tuned 28 · the ticket itself about 51
prompted, gemini-3.5-flash (today)       $   112.95 a month
prompted, gemini-3.5-flash-lite          $    22.77 a month
tuned flash-lite, us endpoint (1.5x)     $     2.99 a month

Smaller model alone saves 80%; tuning saves a further 87% of what is left
```

| What to notice | Why it matters |
| -------------- | -------------- |
| The prompted system prompt is 50 times the tuned one | Tuning moves "how we label" out of the prompt and into the weights |
| Most of the first saving needs **no tuning**: use the smaller model | Credit tuning only for the gap between rows 2 and 3 (guide §2.3, §6.3) |
| The tuned endpoint costs 1.5 times the base price per token and is still cheapest | A 50-fold shorter prompt dwarfs a 1.5-fold multiplier, here. It would not for a task with a short prompt |

> **Common trap:** Quoting "tuning saves 97%". Most of that is the smaller model. The honest saving is the last step, and the comparison in Lab 03 holds model size fixed to show it.

## Part 2 — Which lever fixes which failure? (4 min)

Fill the decision canvas in the notebook: one lever for each failure, from `prompting`, `retrieval`, `tuning`, `distillation` and `guardrail`. The check cell tells you which
rows are wrong; the reasoning is in guide §2.2.

| Failure | Cheapest lever that fixes it | Why |
| ------- | ---------------------------- | --- |
| F1 Last week's new runbook is unknown, and runbooks change weekly | `retrieval` | A fact that changes belongs in the context, not in weights frozen at tuning time |
| F2 An SSO password reset is mislabelled; only past tickets show the convention | `tuning` | A house convention is learnt from examples; this is the one tuning fixes |
| F3 1,400-token prompt on every call; 200 unlabelled tickets and a strong prompted model | `distillation` | The strong model labels, a small one learns the short prompt (Lab 03 Part 4) |
| F4 The model must never emit a category outside the taxonomy | `guardrail` | A rule that must never break is enforced in code, not hoped for in weights |
| F5 The reply is sometimes a sentence, not a code | `prompting` | One clear instruction, or a response schema, fixes it for free |

The same canvas, with more rows, is [`templates/decision-canvas.md`](templates/decision-canvas.md). Fill one before any real tuning request.

## Part 3 — Read the history like a reviewer (6 min)

`data/ticket_history.jsonl` is a **synthetic** export (`make_history.py`, fixed seed) that carries the problems a real one has. Find them before the build does.

```python
# (notebook)
show("stub", next(t for t in history if dataset.is_stub(t)))
show("card number", card, pii.PATTERNS["CARD"].search(card["description"]).group())
show("label in the input", leak, next(c for c in tx.CODES if c in leak["title"] + leak["description"]))
show("retired label", next(t for t in history if t["category"] not in tx.CODES))
```

**Representative output** (the IDs and the long tail are fixed by the seed, so yours match):

```text
Busiest: [('iam.password_reset', 74), ('iam.access_request', 73), ('avail.service_down', 72)]
Rarest:  [('db.deadlock', 10), ('net.egress', 9), ('db.migration_failure', 9)]

stub                 INC-100023  'Password visible in a script'  desc='pls fix'  -> sec.secret_exposure
card number          INC-100070  'billing-batch not working properly'  desc=' customer paid with card 4971 5632 1505 8082.'  -> mon.dashboard_broken
label in the input   INC-100043  'inventory-sync v4.2.2 rollout stuc'  desc='4 7936 851560. Category: deploy.rollout_stuck'  -> deploy.rollout_stuck
retired label        INC-100245  'Need read access to inventory-sync'  desc='Please grant my user the viewer role ...'  -> misc.other

120 incidents filed more than once; 16 of them carry two different labels, e.g.
  same incident      INC-100099  'Charge declined errors spike'  ...  -> pay.charge_failure
  same incident      INC-100100  'Charge declined errors spike'  ...  -> pay.charge_failure
  same incident      INC-100102  'Charge declined errors spike'  ...  -> net.dns_failure
```

| Planted problem | What it would teach the model | The build's answer |
| --------------- | ----------------------------- | ------------------ |
| Stub ("pls fix") | Nothing, or noise | Drop and count |
| Retired label (`misc.other`) | A category the taxonomy no longer has | Drop and count |
| Label typed into the text | To read the answer; at triage time there is none | Drop and count |
| One incident filed three times | Memorise it; a twin lands in the test set | Merge before the split |
| Same incident, two labels | A coin toss | Drop the whole group |
| Card number, e-mail, phone, token | Personal data in a file you upload | Redact; fail the build if any survives |
| ~5% annotator mislabels (a neighbouring category) | Noise you **cannot** see | Nothing: it caps every score, which is why Lab 03 reports intervals |

## Part 4 — Build and audit the dataset (5 min)

`dataset.build()` applies the filters in the order above, redacts, splits each category oldest to newest (70 / 10 / 20) and writes the files.

```bash
# (terminal) - from labs/module-07: the same build, outside the notebook
python -m ticket_classifier.dataset
python test_ticket_classifier.py
```

**Representative output** (shortened; the run is deterministic, so the counts are exact on your copy):

```json
{
  "read": 1414,
  "dropped": {"retired or unknown label": 31, "empty or stub description": 30, "label written into the input": 32,
              "repeat filings merged": 206, "conflicting labels in one group": 49},
  "personal_data_redacted": {"EMAIL": 196, "TOKEN": 40, "PHONE": 104, "CARD": 46},
  "examples": {"train": 745, "validation": 108, "test": 213},
  "categories_in_train": 44, "train_per_category_min": 4, "train_per_category_max": 41,
  "rare_in_train": 73, "test_text_also_in_train": 8
}
```

Read it as a reviewer: 386 pieces of personal data are gone, every filter reported its count, and the rarest category has **4** training examples. Twelve categories
share 73 examples between them. They are where a tuned model has least to learn from, so they are the honest test (guide §4.6). The 8 test tickets that repeat a
training ticket's text are recurrence, not a leak, but they tell you how much of the test can be answered by memory.

One line of `outputs/tuning/train.jsonl`: the same system instruction and prompt that serving will use, and the category as the model's reply.

```json
{"systemInstruction": {"parts": [{"text": "You triage incident tickets for the service desk. Reply with one category code from taxonomy v3 and nothing else."}]},
 "contents": [{"role": "user", "parts": [{"text": "Service: billing-batch\nTitle: Cannot log in, forgot password\nDescription: ... Token used: <TOKEN>."}]},
              {"role": "model", "parts": [{"text": "iam.password_reset"}]}]}
```

> **Common trap:** Putting `resolution` into the prompt "because it is in the export". It is only known **after** the ticket closes. The test that compares the JSONL with
> `ticket_prompt` still passes, because both changed together. No test knows that a field is unknown at triage time: that is a review decision.

## Part 5 — Break it: a good score that is a bad sign (5 min)

Score a model that can only memorise (one nearest neighbour) on two splits of the same tickets: a shuffled 70/10/20 split of the **unmerged** history, and the build's merged,
oldest-to-newest split.

**Representative output:**

```text
Random split of unmerged tickets: 75.8% (test tickets: 265)
Merged, oldest-to-newest split:   69.5% (test tickets: 213)
Naive test tickets whose text is also in train: 53
```

The naive score is **higher**, and that is the problem. 53 of its 265 test tickets are repeat filings of a training ticket, so a model that only remembers looks better than it is. The
gap here is six points because the synthetic repeats are modest; a real export with alert storms leaks far more. Whenever a score is better than you expected, look for the leak first (guide §4.4).

---

## Checkpoint questions

<details>
<summary>1. The tuned model costs 1.5 times more per token than the base model, yet the bill falls by about 87% against the same model prompted. Why?</summary>

The prompt is the cost. 1,425 system tokens become 28, so input tokens fall about 19-fold and the 1.5-fold price multiplier is small beside it. For a task whose prompt is already short, the multiplier would cancel the saving.
</details>

<details>
<summary>2. Which of the five failures in Part 2 would you NOT fix by tuning, and what would happen if you tuned for it anyway?</summary>

F1 (facts that change weekly), F4 (a rule that must never break) and F5 (a format fix). Tuning F1 freezes this week's runbooks into weights, so the model is confidently out of date by next Friday. Only F2, a house convention shown by examples, is a tuning problem.
</details>

<details>
<summary>3. Why are repeat filings merged BEFORE the split, and why is a group with two labels dropped rather than resolved by majority?</summary>

After a split, one filing can be in train and its twin in test: the model is scored on a ticket it has seen. A group with two labels means annotators disagreed about one incident; a majority vote hides a genuine ambiguity, and training on either label teaches a coin toss. Dropping it and counting it keeps the report honest.
</details>

<details>
<summary>4. The build fails when personal data survives, instead of just warning. What is the production reason?</summary>

A warning gets ignored the day the export changes shape. The JSONL leaves your machine for a bucket and becomes training data for a model you cannot un-train. A failing build is cheap; a card number in a tuned model's weights is not recoverable.
</details>

<details>
<summary>5. In production, you must add a new category next quarter. What does that do to a tuned model, and what would you do?</summary>

A tuned model is tied to the taxonomy it saw. A new code needs labelled examples, a new job and a new comparison; until then, route the new category to the prompted fallback. This is the "freeze a taxonomy" cost of tuning (guide §1) and a reason to keep the prompted baseline alive.
</details>

---

## Clean up

Keep `outputs/tuning/` and `outputs/data_report.json` for Lab 02 and Lab 03: they are derived data and rebuild with one command. `outputs/` is git-ignored because the JSONL files contain your
tickets. Do not upload `test_records.jsonl` anywhere.

**Next:** [Lab 02 — Tune it two ways: a Gemini job and an adapter you can read](lab-02-tune-two-ways.md)
