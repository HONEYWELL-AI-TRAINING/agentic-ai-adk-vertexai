# Fine-tuning decision canvas

Fill in one canvas per candidate task, **before** you build a dataset. Guide §2.3. If a row in section 3 can be answered "yes", price that lever first.

| | |
| --- | --- |
| **Task** | e.g. classify a new ticket into one of 44 categories |
| **Owner / date** | |

## 1. The measured failure (numbers, not impressions)

| Question | Answer |
| -------- | ------ |
| What does the prompted baseline get wrong, and how often? (accuracy, rare-category recall, valid-reply rate) | |
| Which test set was it measured on, and how many tickets? | |
| What does it cost per 1,000 calls today, and what is the monthly volume? | |

## 2. What tuning would change

| Failure | Fixed by tuning? | Evidence |
| ------- | ---------------- | -------- |
| Output format or house label convention | Yes: examples teach it | |
| A very long prompt paid on every call | Yes: moves the prompt into the weights | |
| Facts that change weekly | **No**: retrieval | |
| Multi-step reasoning | **No**: higher thinking level, reinforcement tuning | |
| A rule that must never break | **No**: guardrail or validation in code | |

## 3. Cheaper levers priced first

| Lever | Tried? | Result |
| ----- | ------ | ------ |
| Clearer instruction or examples in the prompt | | |
| Retrieved examples (retrieval) | | |
| A smaller prompted model (same prompt) | | |
| Context caching | | |
| Distillation: a strong model labels, a small one learns | | |

## 4. Data readiness

| Check | Status |
| ----- | ------ |
| At least ~100 labelled examples per important category, or a plan to get them | |
| Labels audited; conflicting and retired labels removed and counted | |
| Personal data and secrets redacted; the build fails if any survives | |
| Split by time per category; repeat filings merged before the split | |
| Prompt built by one function used for training and serving | |

## 5. Decision

- [ ] Do not tune (name the lever that fixes it)
- [ ] Tune, with: base model ______ · technique ______ · first job on defaults · test set read once
- Expected saving per 1,000 tickets: ______ · training estimate: ______ · break-even (tickets): ______
