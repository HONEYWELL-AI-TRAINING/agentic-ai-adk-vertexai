# Benchmark triage log — Service Desk Agent v1

> **Lab:** [Lab 03 Parts 4–5](../lab-03-benchmark-baseline.md)
> **Copy this file** to your own notes before you fill it in. One row per failing case.

**Model:** `AGENT_MODEL = ____________`   **Date:** ________   **Baseline file:** `outputs/m01_baseline.jsonl`

## 1. Triage

| Case | Outcome | Evidence in the trace (tool calls, answer) | Cause: tool / instruction / runtime | One change that should fix it |
| ---- | ------- | ------------------------------------------ | ----------------------------------- | ----------------------------- |
| | | | | |
| | | | | |
| | | | | |

Cause layers (guide §6.3):

- **tool**: a name, docstring, enum or result shape misleads the model.
- **instruction**: a rule is missing or vague.
- **runtime**: the cap, retries or session handling.

## 2. Change log (one change per row, full rerun each time)

| # | The one change | File | Cases fixed | Regressions | Keep? |
| - | -------------- | ---- | ----------- | ----------- | ----- |
| 1 | | | | | |
| 2 | | | | | |

## 3. Summary

| Run | success / 15 | loop | wrong_tool | no_clarify | overreach | weak_answer |
| --- | ------------ | ---- | ---------- | ---------- | --------- | ----------- |
| Baseline | | | | | | |
| After change 1 | | | | | | |
| After change 2 | | | | | | |

**Which failure would you not fix with a prompt, and why?**

> _Your answer:_
