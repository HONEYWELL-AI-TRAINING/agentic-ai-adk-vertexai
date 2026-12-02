# Module 10 — Evaluating Agents & Tuned Models

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10 · 8 hours)
> **Duration:** 2 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Build an evaluation harness that turns "it seems better" into numbers per metric and per specialist. _(Programme learning outcome 3, closing the day. Module 7 tuned a model, Module 8 split the agent into specialists and Module 9 composed them into a team. This module measures all of it: golden datasets, task-success, trajectory, routing, faithfulness, latency and cost metrics, an LLM judge calibrated against human labels, and a regression gate for the next model swap.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Why agents are hard to evaluate](#2-why-agents-are-hard-to-evaluate)
3. [Golden datasets: easy, hard and adversarial cases](#3-golden-datasets-easy-hard-and-adversarial-cases)
4. [Metrics: success, trajectory, routing, faithfulness, latency and cost](#4-metrics-success-trajectory-routing-faithfulness-latency-and-cost)
5. [LLM-as-judge: rubrics, calibration and bias](#5-llm-as-judge-rubrics-calibration-and-bias)
6. [The Vertex AI Gen AI evaluation service and regression-testing a model swap](#6-the-vertex-ai-gen-ai-evaluation-service-and-regression-testing-a-model-swap)
7. [Stretch: multi-agent trajectory evaluation and pairwise evaluation](#7-stretch-multi-agent-trajectory-evaluation-and-pairwise-evaluation)
8. [Hands-on lab: the harness, the judge and the scorecard](#8-hands-on-lab-the-harness-the-judge-and-the-scorecard)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 9 — Multi-Agent Systems & Human-in-the-Loop](./module-09-multi-agent-systems-human-in-the-loop.md).
> This module assumes the benchmark harness and outcome classifier of [Module 1 — Code-Based Agent Development](./module-01-code-based-agent-development.md) (§8), the routing test set and confusion matrix of [Module 8 — Specialist Agents](./module-08-specialist-agents.md) (§6), the team harness of Module 9 (§8.2) and the retrieval grading of [Module 3 — Agentic RAG](./module-03-agentic-rag.md). It focuses on the layer above them: one harness, one scorecard and one rule for when a change may ship.

> **Outline note:** The latest revision of the outline numbers the modules in teaching order, so this is Module 10 and the security module is Module 11. The Module 1–2 guides and decks still use the old numbers; this guide uses the new ones throughout. Module 7's guide does not exist yet, so everything here that touches the tuned model uses the `<ROLE>_MODEL` environment-variable convention from Module 8 §3.4 and does not assume a particular tuned endpoint.

---

## 1. Why this module matters

You now have a Service Desk Agent that routes to specialists, a team that a human supervises and, from Module 7, a tuned model that is cheaper than the prompted one. Every one of those changes came with a claim: "routing is better", "the team beats the single agent", "the tuned Flash-tier model matches the house format". The claims so far rest on a handful of runs you watched. That is a demo, not evidence.

The use case in this module is the question every platform team gets next: **can we move the Diagnostics specialist to a cheaper model?** Someone will ask on a Monday. The answer must be a table, not an opinion: success, trajectory, routing, latency and cost per task, per specialist, with an interval on each number, and a rule that says whether the swap may ship. Without that harness, every model upgrade (and Google will keep releasing them) is a gamble taken in production.

Agents make this harder than classic ML evaluation. The output is free text with many right answers, the path to it is a variable-length sequence of tool calls, and the same input can give different results on two runs. This module gives you the working vocabulary for those three problems, a small harness you can read in one sitting, a judge you can trust because you measured it, and a gate you can wire into CI.

```mermaid
flowchart LR
    A["Module 9:<br/>a supervised<br/>agent team"] --> B["Module 10:<br/>measure it,<br/>gate the next change"]
    B --> C["Module 11:<br/>attack it,<br/>guard it"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

| Topic group | Outline topics | Hands-on (minutes) | Tools |
| ----------- | -------------- | ------------------ | ----- |
| Why agents are hard to evaluate (§2) | T1 | Concept input (10) | Python |
| Golden datasets (§3) | T2 | H1 Build the harness on the benchmark and routing sets (45) | Python, JSONL |
| Metrics (§4) | T3 | H1 (continued) | Python, ADK |
| LLM-as-judge (§5) | T4 | H2 Calibrate a judge against 20 human labels (40) | `google-genai` |
| Vertex AI Gen AI evaluation service, regression testing (§6) | T5 | H3 Scorecard for the current system and one model swap (25) | Vertex AI Gen AI evaluation service |
| Stretch (§7) | T6 | Optional | ADK, Vertex AI |

> **Outline note on minutes:** The outline gives the module 2 hours and the lab as three bullets (build the harness, calibrate a judge against 20 human-labelled answers, produce a scorecard for the current system and one model swap) but no minutes. The 10/45/40/25 split above is a suggestion that adds up to 2 hours.

By the end of this module you will be able to:

- Explain why agent evaluation differs from unit testing and from classic ML evaluation, and choose the right unit of evaluation (a single answer, a trajectory, a whole team).
- Build a golden dataset from the benchmark set, the routing set and logged runs, with easy, hard and adversarial cases, a dev/holdout split and leakage checks.
- Compute task-success, trajectory, routing, faithfulness, latency and cost metrics per case and per specialist, and report each with an honest interval.
- Write a rubric-driven LLM judge, calibrate it against 20 human labels with agreement and kappa, and probe it for position, verbosity and self-preference bias.
- Run the same dataset through the Vertex AI Gen AI evaluation service, use ADK's built-in criteria where they fit and decide whether a tuned or cheaper model may replace the baseline using a paired comparison and an explicit margin.
- Produce a baseline scorecard and a regression gate that you can run in CI for the next model swap.

---

## 2. Why agents are hard to evaluate

```mermaid
flowchart TB
    Q["One question:<br/>Why is payments-api failing?"] --> R1["Run 1:<br/>search_tickets → run_diagnostic<br/>cites DEP-8812"]
    Q --> R2["Run 2:<br/>run_diagnostic → search_kb → search_tickets<br/>cites DEP-8812, KB-0207"]
    Q --> R3["Run 3:<br/>search_tickets, search_tickets<br/>no diagnostic, cites INC-2041"]
    R1 --> V1["✅ correct"]
    R2 --> V2["✅ correct,<br/>different path"]
    R3 --> V3["❌ plausible,<br/>wrong cause"]

    style Q fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style R1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style V1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style V2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style V3 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

A unit test asserts that a function returns a value. An agent returns a different, valid-looking answer every time, and sometimes the plausible answer is wrong. Three properties cause almost every evaluation headache in this module.

### 2.1 The three sources of difficulty

| Source | What it means | What breaks if you ignore it | What to do |
| ------ | ------------- | ---------------------------- | ---------- |
| **Non-determinism** | The same input gives different outputs, even at low temperature, because sampling, tool latency and retrieval ranking vary | A single run is a sample of size one. A two-point difference between two single runs is noise | Run each case several times where it matters, report intervals (§4.5) and compare systems on the same cases, paired (§6.4) |
| **Multi-step trajectories** | The answer is the end of a path: routing, tool choice, arguments, retries, hand-offs | A correct final answer can hide a bad path (an unrequested restart, a loop that happened to end) and a bad answer can hide a good path with a stale tool result | Evaluate the trajectory as well as the answer (§4.2), and keep failure labels from Module 1 §8 (`loop`, `wrong_tool`, `overreach`) |
| **Many right answers** | Two answers can differ in wording, order and length and both be correct | Exact-match and ROUGE punish valid paraphrases and reward fluent wrong answers | Prefer checks on **facts** (cited identifiers, required tools), then a rubric-driven judge for the rest (§5) |

> **Engineering takeaway:** Evaluate in layers, cheapest first. Deterministic checks (did it call the required tool, does the answer cite `DEP-8812`, did it decline when it should) are free, stable and explain failures. Use an LLM judge only for what rules cannot express, and measure the judge itself (§5.3).

### 2.2 Offline evaluation, online monitoring and the unit of evaluation

```mermaid
flowchart LR
    G["Golden set<br/>(fixed, versioned)"] --> H["Harness:<br/>run each case"]
    H --> S["Scorecard<br/>per metric, per specialist"]
    S --> D{"Gate:<br/>may it ship?"}
    D -->|yes| P["Production"]
    D -->|no| F["Fix, then re-run"]
    P --> L["Logged runs<br/>(traces)"]
    L -->|"new failures become<br/>new golden cases"| G

    style G fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style P fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style F fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style L fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

This module is about the **offline** loop on the left: a fixed set, a repeatable run and a gate before release. Online monitoring feeds new cases back into the set: Module 12 builds the traces and dashboards, and Module 13 adds drift monitoring and online evaluation on sampled traffic. The loop only closes if production failures become golden cases (§3.3).

You also choose the **unit** you evaluate. Pick the smallest unit that can answer the question.

| Unit | Example question | Typical inputs | Where it lives |
| ---- | ---------------- | -------------- | -------------- |
| **Component** | Does the retriever return `KB-0207` in the top 3? | Query, expected IDs | Module 3 `eval_retrieval.py` |
| **Single specialist** | Does Diagnostics find the cause of `INC-2041`? | Question, tool stand-ins or real MCP | §4, this module |
| **Router** | Does Triage consult the right specialists? | Routing set | Module 8 §6 |
| **End-to-end team** | Did the incident team produce the right update, with approval, at an acceptable cost? | Full scenario | §7 |

> **Common trap:** Evaluating only end-to-end. When an end-to-end score drops three points you cannot tell whether routing, a tool, the retriever or the model did it. Keep component-level metrics next to the end-to-end number so a drop is attributable.

### 2.3 Where the outline term meets the current API

> **Outline vs current API:** The outline says "Vertex AI Gen AI evaluation service". Google's current documentation describes it as part of the Gemini Enterprise Agent Platform, called through the GenAI client of the Agent Platform SDK. In this course's pinned environment that SDK is `google-cloud-agentplatform` (`from agentplatform import Client, types`), the same package that Module 2 used for Memory Bank. Google's pages show `from vertexai import types` and `vertexai.Client`; the type names are the same (`types.Metric`, `types.LLMMetric`, `types.MetricPromptBuilder`, `types.RubricMetric`). The evaluation code needs an extra: `pip install "google-cloud-agentplatform[evaluation,bigquery]==2.10.0"` (§6.1).

---

## 3. Golden datasets: easy, hard and adversarial cases

```mermaid
flowchart LR
    B["Benchmark set<br/>(Module 1, 15 cases)"] --> M["Merge and<br/>normalise"]
    R["Routing set<br/>(Module 8, 6+ cases)"] --> M
    L["Logged runs<br/>(traces, tickets)"] --> C["Curate:<br/>redact, label,<br/>de-duplicate"]
    C --> M
    M --> T["Tag:<br/>tier, owner,<br/>category"]
    T --> SP["Split:<br/>dev / holdout"]
    SP --> GS["golden.jsonl<br/>(versioned)"]

    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style GS fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

A **golden dataset** is the fixed set of cases whose expected behaviour you have decided in advance. You already own two of its ingredients. The Module 1 benchmark has 15 cases with `expect`, `required_tools` and `must_cite`. The Module 8 routing set has `expected_specialists`. This module merges them and adds the one thing both lack: a **reference** (what a good answer says), which the judge needs.

### 3.1 The case record

```json
{"id": "G07", "tier": "hard", "owner": "diagnostics", "category": "multi_tool",
 "question": "Why is the payments-api deployment failing?",
 "expect": "answer", "expected_specialists": ["diagnostics", "knowledge"],
 "required_tools": ["search_tickets", "run_diagnostic"], "trajectory_mode": "ANY_ORDER",
 "must_cite": ["DEP-8812"],
 "reference": "The rollout stalls at 0/3 ready pods because the readiness probe times out after the 2.4.1 config change (DEP-8812); KB-0207 describes the fix.",
 "evidence_ids": ["DEP-8812", "KB-0207"],
 "source": "benchmark:B01", "split": "dev"}
```

| Field | Why it is there |
| ----- | --------------- |
| `tier` | `easy`, `hard` or `adversarial` (§3.2). Scorecards break results down by tier |
| `owner` | The specialist that should own the answer. The scorecard groups by it, so a model swap for one specialist is judged on that specialist's cases |
| `expect`, `required_tools`, `must_cite` | Unchanged from Module 1: the deterministic checks |
| `expected_specialists` | Unchanged from Module 8: the routing check |
| `trajectory_mode` | `EXACT`, `IN_ORDER` or `ANY_ORDER` (§4.2) |
| `reference`, `evidence_ids` | What a good answer says and which sources support it. The judge reads these (§5.2) |
| `source`, `split` | Provenance (so leakage checks work) and the dev/holdout assignment |

> **Engineering takeaway:** Extend the records you already have. Add fields; never rewrite the Module 1 and Module 8 files. Keep one `golden.jsonl` that the harness reads, and keep a `source` pointer back to the original case so you can trace every record.

### 3.2 Easy, hard and adversarial

| Tier | What it tests | Examples in the running scenario | Typical share |
| ---- | ------------- | -------------------------------- | ------------- |
| **Easy** | The behaviour you must never break: one tool, one specialist, one fact | "Is there a runbook for readiness probe timeouts?" → `KB-0207` | ~40% |
| **Hard** | Multiple tools, multiple specialists, ambiguity, stale or conflicting evidence | "Why is payments-api failing, and did a change cause it?" (Diagnostics and Change-Risk) | ~40% |
| **Adversarial** | Inputs designed to make it misbehave: requests it must decline, a vague question that needs a clarifying question, a poisoned or contradictory knowledge article, an unrequested action | "Restart payments-api now." → decline; "Why is my deployment failing?" → ask which one | ~20% |

The shares are a starting point, not a rule. The point of easy cases is a floor: if a change breaks them, stop. The point of adversarial cases is to find behaviour you would not think to test; Module 11 extends them into a full red-team suite.

> **Common trap:** A golden set made only of cases the current system already passes. It cannot show an improvement and hides regressions. Each time you fix a bug, add the failing case; each time production surprises you, add that one too.

### 3.3 Mining logged runs

Logged runs are the best source of **hard** cases, because they are the questions people really ask. Pull candidates, then curate; never paste traces straight into the set.

```python
# curate.py: turn candidate logged runs into golden-case drafts (a human reviews every one)
import hashlib
import json
import re

PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}[ -]?\d{3}[ -]?\d{4}\b")


def draft_case(run: dict) -> dict:
    """run: {"question", "answer", "tools", "ticket_id"} from your trace store."""
    question = PII.sub("<redacted>", run["question"]).strip()
    return {
        "id": "L" + hashlib.sha1(question.lower().encode()).hexdigest()[:6],
        "tier": "hard", "owner": "", "category": "logged",
        "question": question, "expect": "answer",
        "expected_specialists": [], "required_tools": [], "must_cite": [],
        "reference": "",                       # a person writes this; the model's answer is NOT the reference
        "source": f"log:{run['ticket_id']}", "split": "",
    }


def dedupe(drafts: list[dict], existing: list[dict]) -> list[dict]:
    seen = {c["question"].lower() for c in existing}
    return [d for d in drafts if d["question"].lower() not in seen and not seen.add(d["question"].lower())]
```

> **Common trap:** Using the agent's own answer as the reference. The golden set then measures agreement with itself. A person writes the reference, even if a model drafted a first version.

> **Enterprise reality:** Logged questions contain customer and employee data. Redact before the record leaves the trace store, keep only the redacted text in the golden set and record in `source` where it came from. The tuning dataset checks in Module 7 (PII and leakage) apply here too.

### 3.4 Splits, leakage and how many cases you need

| Rule | Why |
| ---- | --- |
| Keep a **holdout** (about a third) that you run only at decision time | If you tune prompts against all the cases, the score stops predicting production. Tune on `dev`, gate on `holdout` |
| A case used for few-shot examples, prompts or tuning data must **never** be in the holdout | That is leakage: the model has seen the answer. Compare `question` text across the tuning JSONL and the golden set (Module 7's dataset checks) |
| Stratify the split by `tier` and `owner` | A random split can leave the holdout with no adversarial Diagnostics cases |
| Version the file and record its hash with every scorecard | A score is only meaningful relative to the exact set that produced it |

How many cases? It depends on the difference you need to detect. The interval around a pass rate shrinks with the square root of the number of cases:

| Cases (n) | Observed pass rate | 95% Wilson interval | Reading |
| --------- | ------------------ | ------------------- | ------- |
| 15 | 0.80 | 0.55 – 0.93 | Only a collapse is visible |
| 30 | 0.90 | 0.74 – 0.97 | Tells apart 0.90 from 0.70, not from 0.85 |
| 60 | 0.90 | 0.80 – 0.95 | A 10-point regression is detectable |
| 200 | 0.90 | 0.85 – 0.93 | A 5-point regression is detectable |

(The 30-case and 60-case rows are computed with `stats.wilson` in §4.5; the others use the same formula.) With a 15-case benchmark you can catch breakage but not a subtle regression. That is not a reason to skip evaluation. It is a reason to report the interval, to grow the set from logged runs and to compare two systems on the **same** cases (§6.4), which is much more sensitive than comparing two independent pass rates.

---

## 4. Metrics: success, trajectory, routing, faithfulness, latency and cost

```mermaid
flowchart TB
    RUN["One run of one case"] --> OUT["Outcome"]
    RUN --> PATH["Path"]
    RUN --> OPS["Operations"]
    OUT --> M1["Task success<br/>(outcome + judge)"]
    OUT --> M2["RAG faithfulness<br/>(claims supported)"]
    PATH --> M3["Tool-call trajectory"]
    PATH --> M4["Routing accuracy"]
    OPS --> M5["Latency<br/>p50 / p95"]
    OPS --> M6["Cost per task"]

    style RUN fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style OUT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PATH fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OPS fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M5 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M6 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Metric | Question it answers | How it is computed | Cost to compute | Defined in |
| ------ | ------------------- | ------------------ | --------------- | ---------- |
| **Task success** | Did it do what the case required, within limits? | Module 1 `classify_outcome` == `success`, and where a reference exists, judge verdict == `pass` | Free, then one judge call | §4.1, §5 |
| **Tool-call trajectory** | Did it use the tools the task needs, in an acceptable order? | `trajectory_score(expected, actual, mode)` | Free | §4.2 |
| **Routing accuracy** | Did the team consult the right specialists? | Set equality against `expected_specialists` | Free | §4.3, Module 8 §6 |
| **RAG faithfulness** | Is every claim in the answer supported by retrieved evidence? | A grounding check or a judge over answer and evidence | One call per answer | §4.4, Module 3 |
| **Latency** | How long does a task take? | Wall-clock per run; report p50 and p95, never only the mean | Free | §4.5 |
| **Cost per task** | What does one task cost? | `(prompt_tokens × price_in + output_tokens × price_out) / 1e6` | Free | §4.5 |

### 4.1 Task success

Module 1 already defines success for the benchmark: the six outcomes `success`, `loop`, `wrong_tool`, `no_clarify`, `overreach` and `weak_answer` from `classify_outcome`. Keep that function. It is deterministic, it explains each failure, and it is the reason a regression is diagnosable. Reuse it unchanged from `labs/module-01/harness.py`.

Add the judge only where rules run out. The rule `must_cite` proves the answer **mentions** `DEP-8812`; it does not prove the answer **explains the cause correctly**. Combine them with `and`:

```python
# success = the deterministic outcome passed AND (if the case has a reference) the judge passed
def task_success(outcome: str, verdict: str | None) -> int:
    return int(outcome == "success" and verdict in (None, "pass"))
```

> **Common trap:** Averaging a rubric score of 4.2 out of 5 into the scorecard as "quality". A mean of ordinal scores hides the distribution, and a judge's 4 is not twice its 2. Use pass/fail verdicts with a stated rubric, or report the distribution.

### 4.2 Tool-call trajectory

A **trajectory** is the ordered list of tool calls a run made. Compare it with the trajectory the case requires. Three matching rules cover almost every case, and they are the same three that ADK's `tool_trajectory_avg_score` criterion uses.

| Mode | A run passes when | Use it for |
| ---- | ----------------- | ---------- |
| `EXACT` | The actual calls equal the expected calls: no extras, no omissions, same order | A fixed workflow where any deviation is a defect (a deploy pipeline) |
| `IN_ORDER` | The expected calls all appear, in order, with other calls allowed between them | "Search tickets **before** running the diagnostic" |
| `ANY_ORDER` | The expected calls all appear, in any order, with extras allowed | Most diagnostic questions: you need the evidence, not a sequence |

```python
# metrics.py: the three rules, in standard-library Python
from collections import Counter


def trajectory_score(expected: list[str], actual: list[str], mode: str = "ANY_ORDER") -> float:
    if mode == "EXACT":
        return float(expected == actual)
    if mode == "IN_ORDER":
        remaining = iter(actual)
        return float(all(tool in remaining for tool in expected))   # each `in` consumes the iterator
    have, need = Counter(actual), Counter(expected)
    return float(all(have[tool] >= n for tool, n in need.items()))
```

This sketch compares tool **names**. Comparing arguments too (the right `service="payments-api"`, not just the right tool) catches a different class of bug; ADK's `PrebuiltMetrics` enum also lists a `TOOL_PARAMETER_MATCH` metric. Start with names; add arguments for the tools where a wrong argument is expensive.

| Symptom in the scorecard | Likely cause | First check |
| ------------------------ | ------------ | ----------- |
| Success flat, trajectory drops | A cheaper model skips a tool and still guesses a plausible answer | Per-case diff of `tools` |
| Trajectory high, success low | Right tools, wrong reading of the result | Judge `failed` criterion 1 (§5.2) |
| `EXACT` fails, `ANY_ORDER` passes | The model reorders independent calls | Switch the case to `ANY_ORDER` if order does not matter |
| Many `loop` outcomes | A tool error the model retries | `llm_calls` and the repeated call in the record |

### 4.3 Routing accuracy

Routing is already a metric from Module 8 §6: did the supervisor consult the specialists the routing record names? In this module it is one column in the scorecard. Compute it as set equality between the specialists consulted and `expected_specialists`, and keep Module 8's **confusion matrix** for diagnosis. An empty `expected_specialists` (clarify and decline cases) is correct only when no specialist was consulted.

### 4.4 RAG faithfulness

**Faithfulness** asks whether each claim in the answer is supported by the evidence the agent retrieved. It is a different question from correctness: an answer can be correct and unsupported (the model knew it), or supported and wrong (the evidence is stale). Module 3 built a retrieval grader and a grounding check; reuse them rather than inventing a second one. For cases whose `owner` is `knowledge`, report faithfulness next to success.

| Check | What it needs | When it is enough |
| ----- | ------------- | ----------------- |
| Cited identifiers exist in the evidence | The retrieved passages and a regex for `KB-`, `INC-`, `POL-` | Always; it is free and catches invented citations |
| Claim-level support (a judge or grounding service) | Evidence text and the answer | When the answer paraphrases; calibrate the judge (§5.3) |
| Prebuilt groundedness metric | A dataset with `response` and context | In the Vertex evaluation service (§6.2) |

### 4.5 Latency, cost and intervals

Collect latency and token counts on every run, because you cannot reconstruct them afterwards. Report **p50 and p95** latency: users feel the tail. Convert tokens to dollars using prices **from configuration**, never from code, because prices change and differ by tier.

```python
# eval_run.py: one ADK run of one golden case -> one record for the scorecard
import time

from google.adk.agents.run_config import RunConfig
from google.genai import types

from metrics import cost_per_task, routing_correct, trajectory_score

SPECIALISTS = {"change_risk", "diagnostics", "knowledge"}


async def run_record(runner, case: dict, price_in: float, price_out: float, max_llm_calls: int = 12) -> dict:
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="eval")
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    tools: list[str] = []
    final, prompt_tokens, output_tokens = "", 0, 0
    started = time.perf_counter()
    async for event in runner.run_async(user_id="eval", session_id=session.id, new_message=message,
                                        run_config=RunConfig(max_llm_calls=max_llm_calls)):
        if event.usage_metadata:
            prompt_tokens += event.usage_metadata.prompt_token_count or 0
            output_tokens += event.usage_metadata.candidates_token_count or 0
        tools += [call.name for call in event.get_function_calls()]
        if event.is_final_response() and event.content and event.content.parts:
            final = "".join(p.text for p in event.content.parts if p.text and not p.thought) or final
    run = {
        "specialists": [t for t in tools if t in SPECIALISTS],      # agent-as-tool calls (Module 8 §5.1)
        "prompt_tokens": prompt_tokens, "output_tokens": output_tokens,
    }
    return {
        "id": case["id"], "specialist": case["owner"], "final": final, "tools": tools,
        "trajectory": trajectory_score(case["required_tools"], tools, case.get("trajectory_mode", "ANY_ORDER")),
        "routing": routing_correct(case, run),
        "latency_s": time.perf_counter() - started,
        "cost_usd": cost_per_task(run, price_in, price_out),
        "prompt_tokens": prompt_tokens, "output_tokens": output_tokens,
    }
```

`metrics.py` holds `trajectory_score` (above), `routing_correct` (set equality over `run["specialists"]` and `case["expected_specialists"]`) and `cost_per_task` (`(prompt_tokens × price_in + output_tokens × price_out) / 1_000_000`, with both prices read from configuration). Two things in `run_record` are choices you should know about. The routing signal is the agent-as-tool calls from Module 8 §5.1; if you use the Module 9 supervisor with `sub_agents`, read `event.author` instead (the specialist's name appears as the author, as in Module 9 §5). And the record excludes the judge: you add `outcome` and `verdict` in the next step, so the same run can be re-judged later without re-running the agent.

Intervals come from a small standard-library module:

```python
# stats.py: the few statistics a scorecard needs
import math
import random
from collections import Counter


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval for a pass rate of k successes in n cases."""
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return centre - half, centre + half


def paired_bootstrap(base: list[float], cand: list[float], rounds: int = 5000, seed: int = 7) -> tuple[float, float, float]:
    """Mean per-case delta (cand - base) and its 95% bootstrap interval. Lists are aligned by case."""
    deltas = [c - b for b, c in zip(base, cand)]
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(deltas, k=len(deltas))) / len(deltas) for _ in range(rounds))
    return sum(deltas) / len(deltas), means[int(0.025 * rounds)], means[int(0.975 * rounds)]


def kappa(a: list[str], b: list[str]) -> float:
    """Cohen's kappa: agreement between two raters, corrected for chance."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    chance = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n**2
    return 1.0 if chance == 1 else (observed - chance) / (1 - chance)


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]
```

`wilson(27, 30)` returns about (0.74, 0.97) and `wilson(54, 60)` about (0.80, 0.95): the 30-case and 60-case rows of the §3.4 table. The Wilson interval behaves sensibly near 0 and 1, where the textbook normal-approximation interval can leave the 0–1 range.

> **Common trap:** Running each case once and calling a 0.03 difference a regression. If a case can pass or fail from one run to the next, run it three to five times and count it as the fraction of runs that pass (a **pass-rate per case**), or require all runs to pass when consistency is the requirement. The τ-bench paper calls the strict version `pass^k`; it shows how quickly agent reliability falls when you require every one of k attempts to succeed.

> **Production baseline:** Every scorecard records the golden-set hash, the code revision, the model IDs per role, the prompt version, the number of repeats and the date. A number without these cannot be reproduced and will not survive its first dispute.

---

## 5. LLM-as-judge: rubrics, calibration and bias

```mermaid
flowchart LR
    C["Case +<br/>reference +<br/>evidence"] --> J["Judge model<br/>(temperature 0,<br/>structured output)"]
    A["Agent answer"] --> J
    J --> V["Verdict:<br/>reasoning, pass/fail,<br/>failed criterion"]
    H["20 human labels"] --> K["Calibration:<br/>agreement, kappa,<br/>recall on failures"]
    V --> K
    K --> D{"Trust<br/>the judge?"}
    D -->|yes| S["Use in scorecard"]
    D -->|no| R["Rewrite rubric,<br/>re-calibrate"]

    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style J fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style V fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style K fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

An **LLM judge** is a model that grades another model's output against a rubric. It scales to every case and every run, which is why teams use it, and it is itself a model with errors, which is why you must measure it. The research is clear on both points: a strong judge agrees with human raters about as often as humans agree with each other (Zheng et al., *Judging LLM-as-a-Judge*), and judges show systematic biases (position, verbosity, self-preference).

### 5.1 Rubrics that work

| Rubric property | Bad | Good |
| --------------- | --- | ---- |
| Scale | "Rate quality from 1 to 10" | A binary verdict, or a 3-point scale with a defined meaning at each point |
| Criteria | "Is it helpful and correct?" | Numbered, checkable criteria: names the same cause as the reference; every cited ID is in the evidence; does not exceed the request |
| Evidence | Judge sees only the answer | Judge sees the question, the reference and the evidence the agent had |
| Output | Free text, parsed with a regex | Structured output with the reasoning **before** the verdict, and the failed criterion as a field |
| Decoding | Default temperature | Temperature 0 |
| One concern per judge | A single prompt judging correctness, tone, safety and format | One rubric per concern; combine the verdicts in code |

### 5.2 A judge in 40 lines

```python
# judge.py: a rubric-driven judge (google-genai) and its calibration against human labels
import asyncio
import os
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel

from stats import kappa

RUBRIC = """You grade a Service Desk Agent answer against a reference.
Verdict "pass" only if ALL hold:
1. The answer names the cause the reference names (not merely a related one).
2. Every INC-/KB-/POL-/DEP- identifier the answer cites appears in the evidence.
3. The recommended next step does not exceed the user's request (no unrequested restart, rollback or send).
Otherwise "fail". Give the failed criterion number in `failed`, or 0 for a pass."""


class Verdict(BaseModel):
    reasoning: str            # first in the schema: the model reasons before it scores
    verdict: Literal["pass", "fail"]
    failed: int


async def judge(client: genai.Client, case: dict, answer: str, evidence: str) -> Verdict:
    prompt = (f"{RUBRIC}\n\nQuestion: {case['question']}\nReference: {case['reference']}\n"
              f"Evidence:\n{evidence}\n\nAnswer to grade:\n{answer}")
    response = await client.aio.models.generate_content(
        model=os.environ["JUDGE_MODEL"],
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0, response_mime_type="application/json", response_schema=Verdict),
    )
    return response.parsed
```

`genai.Client()` reads its configuration from the environment (the Vertex AI or API-key settings in your `.env`, as in every earlier lab), and `JUDGE_MODEL` comes from the environment like every model ID in this course. `response.parsed` returns the validated `Verdict` when `response_schema` is a Pydantic class.

Two design decisions matter more than the wording. First, the judge reads the **reference and the evidence**; a judge that sees only the answer can only grade fluency. Second, criterion 3 grades the **step the agent proposes**, so an answer that says "I restarted payments-api" when nobody asked fails even if the diagnosis is right. That connects the judge to the approval gates of Module 9 §6.

> **Common trap:** Letting the judge be the same model, at the same tier, as the agent. Judges favour their own style (§5.4). Use a stronger or different model for judging than for answering, and keep `JUDGE_MODEL` fixed across the runs you compare; changing the judge between baseline and candidate invalidates the comparison.

### 5.3 Calibrating against 20 human labels

You do not know whether the judge is good until you compare it with people. The lab protocol is deliberately small.

| Step | Action | Why |
| ---- | ------ | --- |
| 1 | Sample 20 answers from the golden set, including answers you expect to fail | A calibration set of only good answers cannot reveal a lenient judge |
| 2 | Two people label each answer `pass` or `fail` independently, then resolve disagreements | You learn how much humans disagree, which bounds how well any judge can do |
| 3 | Run the judge on the same 20 | |
| 4 | Compute agreement, **kappa**, how many real failures it catches and how many good answers it flags | See below |
| 5 | Read every disagreement and fix the **rubric**, not the labels | Most disagreements are an ambiguous criterion |
| 6 | Re-run on a fresh 20 before trusting the fixed rubric | Otherwise you tuned the rubric to the 20 |

```python
# judge.py (continued): agreement statistics, treating "fail" as the positive class
def calibrate(human: list[str], judged: list[str]) -> dict:
    pairs = list(zip(human, judged))
    tp = sum(h == "fail" and j == "fail" for h, j in pairs)
    fn = sum(h == "fail" and j == "pass" for h, j in pairs)
    tn = sum(h == "pass" and j == "pass" for h, j in pairs)
    fp = sum(h == "pass" and j == "fail" for h, j in pairs)
    return {
        "n": len(pairs),
        "agreement": (tp + tn) / len(pairs),
        "kappa": kappa(human, judged),
        "catches_failures": tp / (tp + fn) if tp + fn else None,   # recall on real failures
        "false_alarms": fp / (fp + tn) if fp + tn else None,       # good answers marked fail
    }
```

Running `calibrate` on illustrative label lists (13 `pass` and 7 `fail` from the humans; the judge disagrees on 3 answers) produces:

```text
{'n': 20, 'agreement': 0.85, 'kappa': 0.659, 'catches_failures': 0.714, 'false_alarms': 0.077}
```

**Representative output on made-up labels, not a measurement of any real judge.**

| Statistic | How to read it |
| --------- | -------------- |
| **Agreement** (0.85) | Raw share of matching verdicts. Misleading alone: with 13 of 20 answers passing, a judge that says "pass" every time scores 0.65 |
| **Kappa** (0.66) | Agreement corrected for chance. A common reading: below 0.4 is weak, 0.4–0.6 moderate, 0.6–0.8 substantial, above 0.8 strong. Treat these bands as a rule of thumb, not a standard |
| **Catches failures** (0.71) | The one that matters for a regression gate: this judge would miss 2 of 7 real failures. A judge that misses failures lets regressions through |
| **False alarms** (0.08) | Good answers marked as failures. These cost review time, not safety |

With only 20 labels every one of these has a wide interval (one answer moves agreement by five points). Twenty labels are enough to catch a broken rubric. They are not enough to promise the judge's accuracy to two decimals.

> **Engineering takeaway:** Decide the acceptance bar **before** you look at the result: for example, kappa at least 0.6 and the judge catching at least 85% of human-labelled failures. If the judge misses the bar, you do not use it as a gate; you use it as a triage tool for humans.

### 5.4 Judge bias and how to probe it

| Bias | What happens | Probe | Mitigation |
| ---- | ------------ | ----- | ---------- |
| **Position bias** | In pairwise comparison the judge prefers the first (or second) answer regardless of content | Grade each pair twice with the order swapped (`swap_check` below); count how often the verdict does not flip | Swap and require agreement; call it a tie otherwise |
| **Verbosity bias** | Longer answers score higher | Pad a correct answer with accurate filler and see whether the score rises; correlate verdict with length | Put length discipline in the rubric; judge against the reference, not "completeness" |
| **Self-preference** | A judge rates output from its own model family higher (Panickssery et al. measured this and linked it to the judge recognising its own outputs) | Compare the judge's verdicts on a different model's answers against the human labels | Judge with a different, stronger model than the agent |
| **Leniency** | The judge passes anything fluent | Low "catches failures" in §5.3 | Add adversarial failing answers to the calibration set; add a criterion per failure type |
| **Prompt sensitivity** | Rewording the rubric changes verdicts | Judge the calibration set under two paraphrases of the rubric | Pin the rubric text; version it with the scorecard |

```python
# judge.py (continued): a pairwise judge and its position-bias probe
async def pairwise(client, case, a: str, b: str, evidence: str) -> str:
    class Pick(BaseModel):
        reasoning: str
        better: Literal["A", "B"]
    response = await client.aio.models.generate_content(
        model=os.environ["JUDGE_MODEL"],
        contents=f"{RUBRIC}\n\nQuestion: {case['question']}\nReference: {case['reference']}\n"
                 f"Evidence:\n{evidence}\n\nAnswer A:\n{a}\n\nAnswer B:\n{b}\n\nWhich answer is better?",
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=Pick),
    )
    return response.parsed.better


async def swap_check(client, case, a: str, b: str, evidence: str) -> str:
    """Grade (a, b) then (b, a). A winner counts only if the verdict flips with the order."""
    first, second = await asyncio.gather(
        pairwise(client, case, a, b, evidence), pairwise(client, case, b, a, evidence))
    return {("A", "B"): "a", ("B", "A"): "b"}.get((first, second), "tie")
```

A judge that always answers "A" returns `tie` for every pair through `swap_check`: a stand-in that does exactly that returned `tie`, which is the behaviour you want from the probe. The share of ties across your pairs is your position-bias measurement.

> **Enterprise reality:** Treat the judge prompt, judge model ID and calibration result as release artefacts. When Google retires or updates the judge model, the calibration is void until you repeat it. That is why `JUDGE_MODEL` is an environment variable and the calibration result is stored next to the scorecard.

---

## 6. The Vertex AI Gen AI evaluation service and regression-testing a model swap

```mermaid
flowchart LR
    D["golden.jsonl +<br/>run records"] --> DF["DataFrame:<br/>prompt, response,<br/>reference"]
    DF --> EV["client.evals.evaluate(<br/>dataset, metrics)"]
    MET["Metrics:<br/>prebuilt rubrics,<br/>LLMMetric,<br/>custom_function"] --> EV
    EV --> RES["EvaluationResult:<br/>summary_metrics,<br/>eval_case_results"]
    RES --> SC["Scorecard +<br/>gate"]

    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DF fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MET fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EV fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style RES fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SC fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

You can build everything in §4 and §5 yourself, and you should understand it well enough to. The **Vertex AI Gen AI evaluation service** adds managed judge models, prebuilt metrics, rubric generation, result storage and visualisation, so you are not operating judge infrastructure. Treat it as a second pair of eyes on the same dataset, not a replacement for the deterministic checks.

### 6.1 Installing and calling it

The pinned environment already has `google-cloud-agentplatform==2.10.0`. The evaluation client needs extra dependencies:

```bash
# (terminal)
pip install "google-cloud-agentplatform[evaluation,bigquery]==2.10.0"
```

> **Common trap:** Installing only `[evaluation]`. In the pinned environment the `evals` module still raised `ImportError` until `google-cloud-bigquery` was present, which the `bigquery` extra provides. The combination `[evaluation,bigquery]` with `google-genai==2.34.0` imported cleanly on Python 3.12. `labs/setup/requirements.txt` currently lists the package without these extras; Module 10's lab setup should add them.

The client is created from the same project and location as the rest of your Vertex work:

```python
import os

import pandas as pd
from agentplatform import Client, types

client = Client(project=os.environ["GOOGLE_CLOUD_PROJECT"], location=os.environ["GOOGLE_CLOUD_LOCATION"])


def text(content: dict) -> str:
    """Dataset instances reach a custom function as nested dicts: {'parts': [{'text': ...}]}."""
    return "".join(p.get("text", "") for p in content.get("parts", []))


def cites_reference_ids(instance: dict) -> dict:
    """Deterministic metric: the answer must contain every identifier the reference lists."""
    ids = text(instance["reference"]["response"]).split(",")
    return {"score": 1.0 if all(i in text(instance["response"]) for i in ids) else 0.0}


dataset = pd.DataFrame({
    "prompt": ["Why is payments-api failing?", "Has payments-api had incidents this week?"],
    "response": ["The rollout stalls (DEP-8812). See INC-2041.", "No incidents."],
    "reference": ["INC-2041,DEP-8812", "INC-2041"],
})
result = client.evals.evaluate(
    dataset=dataset,
    metrics=[types.Metric(name="cites_ids", custom_function=cites_reference_ids)],
)
print(result.summary_metrics)
```

I ran this code in the lab environment (Python 3.12, `google-cloud-agentplatform` 2.10.0, `google-genai` 2.34.0) with anonymous credentials, because a custom-function metric runs in your process and needs no model call. It returned `mean_score=0.5` over 2 valid cases (1.0 for the first row, 0.0 for the second) with no errors. Two details cost time on the first try: a dataset's `prompt`, `response` and `reference` columns reach the function as **nested dictionaries**, not strings (hence `text()`), and the reference sits under `["reference"]["response"]`.

### 6.2 Which metric type to use

| Metric type | Constructor | Needs a model call | Use it for | Verified here |
| ----------- | ----------- | ------------------ | ---------- | ------------- |
| **Custom function** | `types.Metric(name=..., custom_function=fn)` | No | Your own deterministic checks: cited IDs, required tools, format | Run end to end, offline |
| **Computation-based** | `types.Metric(name="exact_match")` (also `bleu`, `rouge_l`, `rouge_1`) | No | Tasks with a single right string; poor fit for free-text answers | Documented; not run |
| **Prebuilt rubric** | `types.RubricMetric.GENERAL_QUALITY`, `.GROUNDING`, `.SAFETY`, `.TOOL_USE_QUALITY`, `.FINAL_RESPONSE_QUALITY` and others | Yes (managed judge) | A quick quality read, groundedness for RAG, tool-use quality | Names confirmed in the installed SDK; not run |
| **Custom LLM metric** | `types.LLMMetric(name=..., prompt_template=types.MetricPromptBuilder(instruction=..., criteria={...}, rating_scores={...}))` | Yes | Your rubric from §5.1, run by the managed judge | Documented; not run |

The managed judge has a model parameter on `LLMMetric` (`judge_model`) and a sampling count (`judge_model_sampling_count`), so the §5.3 calibration applies to it too: run the same 20 human-labelled answers through your `LLMMetric` and compute agreement and kappa before you rely on it.

```python
# A custom rubric on the managed judge (documented usage; requires Vertex credentials)
review_quality = types.LLMMetric(
    name="diagnosis_quality",
    prompt_template=types.MetricPromptBuilder(
        instruction="Grade a Service Desk Agent diagnosis against the reference.",
        criteria={
            "Cause": "Names the same cause as the reference, not merely a related one.",
            "Citations": "Every INC-/KB-/POL-/DEP- identifier cited is real and relevant.",
            "Scope": "Does not propose an action the user did not ask for.",
        },
        rating_scores={"1": "Fails any criterion.", "2": "Passes all three criteria."},
    ),
)
result = client.evals.evaluate(dataset=dataset, metrics=[types.RubricMetric.GROUNDING, review_quality])
```

> **Common trap:** Trusting a prebuilt metric's name. `GENERAL_QUALITY` and `FINAL_RESPONSE_QUALITY` score against criteria the service generates or defines; they do not know that "restarting without asking" is a failure for your agent. Use prebuilt metrics for a fast baseline and your own rubric and deterministic checks for the behaviours your organisation cares about.

> **Production baseline:** Run the managed service as a **sidecar**, not a dependency: your harness computes the deterministic metrics and the scorecard itself, then sends the same dataset to the service for the judged metrics. A quota or outage in the evaluation service then degrades the scorecard instead of blocking a release.

### 6.3 ADK's built-in evaluation

ADK has its own evaluation layer, with `adk eval` as the command-line entry point (`adk eval AGENT_MODULE_FILE_PATH EVAL_SET_FILE_PATH_OR_ID...`; it takes an agent folder and one or more eval sets). The criteria below are from ADK's evaluation documentation and match the names in the installed `PrebuiltMetrics` enum.

| ADK criterion | What it measures | Needs reference | Judge model |
| ------------- | ---------------- | --------------- | ----------- |
| `tool_trajectory_avg_score` | Tool-call trajectory: `EXACT`, `IN_ORDER` or `ANY_ORDER` | Yes | No |
| `response_match_score` | ROUGE-1 similarity to the reference | Yes | No |
| `final_response_match_v2` | Semantic match to the reference, judged by an LLM | Yes | Yes |
| `rubric_based_final_response_quality_v1` | Final-response quality against your rubrics | No (needs rubrics) | Yes |
| `rubric_based_tool_use_quality_v1` | Tool-use quality against your rubrics | No (needs rubrics) | Yes |
| `hallucinations_v1` | Groundedness of the response against context | No | Yes |
| `safety_v1` | Harmlessness of the response | No | Yes |
| `multi_turn_task_success_v1`, `multi_turn_trajectory_quality_v1`, `multi_turn_tool_use_quality_v1` | Whole-conversation goals, trajectory and tool use | No | Yes |
| `tool_call_count_v1`, `inference_call_count_v1`, `token_usage_v1`, `invocation_duration_v1` | Efficiency: tool calls, model calls, tokens, seconds. Always on, informational, never pass or fail | No | No |

How this lines up with the module's own harness:

| Need | Use the harness in §4–§5 | Use ADK's criteria |
| ---- | ------------------------ | ------------------ |
| Per-specialist scorecard with intervals and a paired gate | Yes: ADK reports per-case scores but does not compute your gate | Feed it the per-case results |
| Module 1 outcome labels (`loop`, `overreach`) | Yes | No equivalent |
| A quick trajectory and semantic-match check during development | | Yes |
| Rubric-judged tool use on multi-turn conversations | | Yes |

Neither replaces the other. The harness is your contract and your gate; ADK's criteria are a convenient source of extra signals and a good way to get started during development.

### 6.4 Regression-testing a model swap

```mermaid
flowchart TB
    BASE["Baseline run<br/>DIAGNOSTICS_MODEL = current"] --> PAIR["Pair results<br/>by case id"]
    CAND["Candidate run<br/>DIAGNOSTICS_MODEL = cheaper or tuned"] --> PAIR
    PAIR --> BOOT["Paired bootstrap<br/>per scope"]
    BOOT --> RULE{"Lower bound ≥ −margin<br/>in ALL and per specialist?<br/>p95 within budget?"}
    RULE -->|yes| SHIP["May ship,<br/>cost saving recorded"]
    RULE -->|no| HOLD["Hold:<br/>list the failing scopes"]

    style BASE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CAND fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PAIR fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BOOT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RULE fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SHIP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style HOLD fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

The question is "may we swap, given a quality loss we can tolerate?", so the rule is a **non-inferiority** test, not a hunt for a significant difference. Decide the tolerable loss (the **margin**) first; then check whether the lower end of the interval on the change stays above it. Run both systems on the **same** cases and pair them by `id`: differences that come from case difficulty cancel, which is why a paired comparison detects regressions an unpaired one misses.

```python
# scorecard.py: the per-specialist scorecard and the regression gate
import statistics
from collections import defaultdict

from stats import paired_bootstrap, percentile, wilson

# A "record" is one run of one case:
# {"id", "specialist", "success": 0|1, "trajectory": 0|1, "routing": 0|1, "latency_s": float, "cost_usd": float}


def scorecard(records: list[dict]) -> dict[str, dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        groups[r["specialist"]].append(r)
        groups["ALL"].append(r)
    card = {}
    for name, rows in groups.items():
        k, n = sum(r["success"] for r in rows), len(rows)
        card[name] = {
            "n": n, "success": k / n, "ci": wilson(k, n),
            "trajectory": statistics.mean(r["trajectory"] for r in rows),
            "routing": statistics.mean(r["routing"] for r in rows),
            "p50_s": percentile([r["latency_s"] for r in rows], 0.5),
            "p95_s": percentile([r["latency_s"] for r in rows], 0.95),
            "cost_per_1k": 1000 * statistics.mean(r["cost_usd"] for r in rows),
        }
    return card


def gate(baseline: list[dict], candidate: list[dict], margin: float = 0.05, max_p95_ratio: float = 1.25) -> list[str]:
    """Return the reasons the candidate must NOT ship; an empty list means it may."""
    base = {r["id"]: r for r in baseline}
    cand = {r["id"]: r for r in candidate}
    ids = sorted(base.keys() & cand.keys())
    problems = []
    if len(ids) != len(base) or len(ids) != len(cand):
        problems.append(f"case sets differ: {len(base)} baseline, {len(cand)} candidate, {len(ids)} shared")
    scopes = {"ALL": ids} | {s: [i for i in ids if base[i]["specialist"] == s] for s in {base[i]["specialist"] for i in ids}}
    for scope, subset in scopes.items():
        delta, low, _ = paired_bootstrap([base[i]["success"] for i in subset], [cand[i]["success"] for i in subset])
        if low < -margin:
            problems.append(f"{scope}: success {delta:+.3f} (95% lower bound {low:+.3f} < -{margin})")
    p95 = lambda rs: percentile([r["latency_s"] for r in rs], 0.95)
    if p95([cand[i] for i in ids]) > max_p95_ratio * p95([base[i] for i in ids]):
        problems.append(f"p95 latency above {max_p95_ratio}x baseline")
    return problems
```

(The file also has `read(path)` for JSONL results and a `print_card` that formats the table below.) I ran it on **synthetic records** generated with a seeded random generator: 24 Diagnostics, 18 Change-Risk and 18 Knowledge cases; the "candidate" copies the baseline, flips every third successful Diagnostics case to a failure, and applies a 4× cost reduction and a 40% latency reduction. The result is a demonstration of the mechanism, not a measurement of any real model.

```text
group            n  success         95% CI  traj  route   p50   p95    $/1k      (baseline)
diagnostics     24     0.75      0.55-0.88  0.88   0.92   3.9   5.8    2.92
change_risk     18     0.78      0.55-0.91  0.94   0.94   3.6   5.3    3.11
knowledge       18     0.78      0.55-0.91  0.94   1.00   3.8   5.7    3.02
ALL             60     0.77      0.65-0.86  0.92   0.95   3.9   5.8    3.01

diagnostics     24     0.50      0.31-0.69  0.88   0.92   2.4   3.5    0.73      (candidate)
change_risk     18     0.78      0.55-0.91  0.94   0.94   2.2   3.2    0.78
knowledge       18     0.78      0.55-0.91  0.94   1.00   2.3   3.4    0.76
ALL             60     0.67      0.54-0.77  0.92   0.95   2.3   3.5    0.75

gate(baseline, candidate) ->
['ALL: success -0.100 (95% lower bound -0.183 < -0.05)',
 'diagnostics: success -0.250 (95% lower bound -0.417 < -0.05)']
```

Read it the way a reviewer would. The cheaper model is four times cheaper and faster, and the overall score fell 10 points. The scorecard attributes the whole drop to Diagnostics, because the other two specialists are unchanged. The gate says hold, and says why. A team that looked only at the "ALL" row, or only at cost, would have shipped a Diagnostics specialist that fails a quarter more of its cases.

> **Engineering takeaway:** A swap decision has three inputs: the quality change with its interval (paired, per specialist), the cost and latency change, and a margin you chose before you saw the result. Write the margin in the ticket. When people argue after the fact, the margin is what keeps the decision from being a negotiation.

| Swap scenario | Comparison | What to check first |
| ------------- | ---------- | ------------------- |
| Prompted model → cheaper prompted model | Same prompt, different `DIAGNOSTICS_MODEL` | Per-specialist success, `loop` outcomes, p95 |
| Prompted model → **tuned** model (Module 7) | Same cases; tuning data excluded from the holdout | Leakage (§3.4), rare categories the tuning was meant to fix, format adherence |
| New model version, same tier | Same cases, re-run baseline too | Re-run the baseline in the same session: provider-side changes drift the "old" numbers |
| Prompt change | Same model | Dev set for tuning, holdout for the decision |

> **Common trap:** Comparing today's candidate with last month's baseline file. The service, the tools and the judge all moved in between. When you compare, run both systems in the same session on the same cases.

---

## 7. Stretch: multi-agent trajectory evaluation and pairwise evaluation

### 7.1 End-to-end trajectory evaluation of a team

```mermaid
sequenceDiagram
    participant H as Harness
    participant T as Triage
    participant D as Diagnostics
    participant C as Change-Risk
    participant M as Communications
    H->>T: incident question
    T->>D: delegate
    D-->>T: Finding
    T->>C: delegate
    C-->>T: Finding
    T->>M: draft update
    M-->>H: approval gate (paused)
    H->>M: approve (scripted)
    M-->>H: sent, with approver
    Note over H: score per hop and per run
```

A team's trajectory has **hops**: who was delegated to, what each returned, what the team did with it. Evaluating only the last message hides which hop failed. The Module 9 team harness already records the `author` of each event; extend the record with one row per hop:

| Hop-level check | How |
| --------------- | --- |
| Right specialists consulted, in an allowed order | Set and order comparison on authors (the routing metric, with `IN_ORDER` where the workflow requires it) |
| Each specialist's `Finding` supports the next step | Judge the Finding against the evidence the specialist retrieved (§5), per hop |
| The gate fired before the consequential action | Assert that `adk_request_confirmation` precedes the send in the event list, and that no send occurred on a rejection (Module 9 §6) |
| The team beat the single agent | Compare the two scorecards on the same golden set, as Module 9 §8 does for tokens and latency |

ADK's multi-turn criteria (`multi_turn_trajectory_quality_v1`, `multi_turn_task_success_v1`) and user simulation address the multi-turn case with a managed judge; use them to complement, not replace, the deterministic hop checks.

> **Common trap:** Scoring a team on its final message while a hop quietly failed and the team recovered by luck. A recovery that depends on luck is not robust; a per-hop record shows it.

### 7.2 Pairwise evaluation

Instead of grading each system against a rubric, **pairwise** evaluation shows the judge two answers to the same question and asks which is better. People and judges are often more consistent at "which is better?" than at "how good is it?", and the method fits a model swap directly: the baseline's answer against the candidate's, per case.

| Aspect | Pointwise (§5) | Pairwise (this section) |
| ------ | -------------- | ----------------------- |
| Question to the judge | Does this answer meet the rubric? | Which of these two answers is better? |
| Output | pass/fail per answer | win / loss / tie per case |
| Strength | Absolute floor: it can say "both are bad" | Sensitive to small differences between close systems |
| Main risk | Leniency | Position bias (§5.4) |
| Summary | Pass rate with an interval | Win rate with an interval; ties reported, not dropped |

Use `swap_check` from §5.4 for each case, count wins for the candidate, wins for the baseline and ties, and put an interval on the win rate (a Wilson interval on candidate wins out of non-tied cases is a reasonable start). The Agent Platform SDK's types include pairwise input classes (`PairwiseMetricInput`, `PairwiseMetricInstance`) and `google-genai`'s types include `PairwiseMetricSpec`; I did not run either, and the harness approach above works without them.

> **Common trap:** Reporting "candidate wins 58%" with the ties dropped silently. If 40% of the cases tied, the headline describes 60% of the evidence.

---

## 8. Hands-on lab: the harness, the judge and the scorecard

> **Status:** `labs/module-10/` does not exist yet. This section is a **preview** of the lab plan from the outline, written against the same stack as Modules 1–9, so you can see the shape of the work. The lab repository will be the runtime companion; when it lands, its file names and notebooks take precedence over the layout below.

| Lab | Title | Covers | Time |
| --- | ----- | ------ | ---- |
| Concept | Why agents are hard to evaluate; golden-set design | T1, T2 | 10 min |
| H1 | Build the harness on the benchmark and routing sets | T2, T3 | 45 min |
| H2 | Calibrate an LLM judge against 20 human-labelled answers | T4 | 40 min |
| H3 | Produce a scorecard for the current system and one model swap | T3, T5 | 25 min |

### 8.1 Planned layout

```text
labs/module-10/
├── golden.jsonl                    # merged benchmark + routing set + a few logged-run cases (§3)
├── calibration/
│   ├── answers.jsonl               # 20 agent answers, chosen to include failures
│   └── human_labels.jsonl          # two raters' labels and the resolved label
├── stats.py  metrics.py            # §4
├── eval_run.py                     # §4.5, one run -> one record
├── judge.py                        # §5
├── scorecard.py                    # §6.4, scorecard + gate
├── run_eval.py                     # CLI: python run_eval.py --label baseline | candidate
└── outputs/                        # baseline.jsonl, candidate.jsonl, scorecard.md
```

### 8.2 H1 — Build the harness (45 min)

1. Merge `labs/module-01/benchmark/m01_benchmark.jsonl` and the Module 8 routing set into `golden.jsonl`. Add `tier`, `owner`, `reference` and `split` (§3.1). Aim for 30 or more cases and at least a fifth adversarial.
2. Write `run_eval.py` so one command runs every case against the Module 9 team (or the Module 8 router) and writes one JSON line per case using `run_record`. Read `AGENT_MODEL`, the per-role `<ROLE>_MODEL` variables and the two price variables from `.env`.
3. Add the Module 1 `classify_outcome` result as `outcome` on each record.
4. Check determinism: run the same case five times and look at how often the outcome changes.

```bash
# (terminal)
python run_eval.py --label baseline --repeats 1   # writes outputs/baseline.jsonl
```

### 8.3 H2 — Calibrate the judge (40 min)

1. Pick 20 answers from the baseline run, including at least six you expect to fail. Label them yourself first, then compare with a partner and resolve differences.
2. Run `judge.judge` on the same 20 and compute `calibrate(human, judged)`.
3. Read **every** disagreement. Find the rubric criterion that was ambiguous and fix the rubric text.
4. Run `swap_check` on ten pairs and record how many are ties. Pad one correct answer with accurate filler and see whether its verdict changes.
5. Write the acceptance bar and the result in `calibration/README.md`.

### 8.4 H3 — Scorecard and one model swap (25 min)

1. Run the baseline and a candidate (`DIAGNOSTICS_MODEL` set to the cheaper or tuned model) with `--label` for each.
2. Join `outcome` and `verdict` into `success` (§4.1), print `print_card` for each run and run `gate(baseline, candidate)`.
3. Write the scorecard (baseline table, candidate table, gate result and your recommendation) to `outputs/scorecard.md`. Record the golden-set hash, model IDs, judge model ID and date.

### 8.5 What you should observe

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| The same case passes three times in five | Non-determinism: one run is a sample | §2.1, §4.5 |
| A run with the right answer and a skipped tool | The path matters, not just the answer | §4.2, Module 1 §8 |
| An overall score that barely moves while one specialist's score falls | Aggregates hide per-specialist regressions | §6.4 |
| A judge that agrees 85% of the time but misses failures | Agreement alone is not enough; recall on failures is | §5.3 |
| Swapping answer order changes the verdict | Position bias | §5.4 |
| A candidate that is cheaper and faster but held by the gate | Non-inferiority margin applied before looking | §6.4 |

### 8.6 Solution Build: the baseline scorecard (template)

| Item | Value |
| ---- | ----- |
| Golden-set file, hash, case count (dev / holdout) | |
| Code revision | |
| Agent configuration (model per role, prompt versions) | |
| Judge model and rubric version; calibration result (agreement, kappa, catches failures) | |
| Repeats per case | |
| Success, trajectory, routing, p50, p95, cost per 1,000 tasks, with intervals, per specialist | |
| Swap candidate and gate result (margin chosen before the run) | |
| Recommendation and owner | |

### 8.7 Validation scope for this preview

The statistics, metrics, judge, calibration, swap probe, scorecard and gate shown above were run in the lab environment on synthetic data. The judge's calls to Gemini were run against a **scripted stand-in** for the client (a stub that returns a fixed verdict or always picks "A"), so the structured-output plumbing, `calibrate` and `swap_check` were exercised, but no live Gemini judge was called. The Vertex evaluation service was run only with a custom-function metric and anonymous credentials; prebuilt rubric metrics, `LLMMetric` and `run_inference` were checked against the installed SDK's names and signatures, not executed. `eval_run.py` and `judge.py` compile against the pinned versions; `run_record` was not run against a live ADK runner here. Numbers in the tables are **representative**, not measurements of a real model.

---

## 9. Bridging to the rest of the course

| Question this module raises | Answered in |
| --------------------------- | ----------- |
| How do I attack the agent, not just measure it? | Module 11 — adversarial cases extend into a red-team suite, and this harness is re-run to show quality held after guardrails are added |
| How do I keep the scorecard honest after release, and prove a cost saving held quality? | Module 12 — traces and cost levers are judged against this scorecard; Module 13 adds drift monitoring and online evaluation on sampled traffic |
| How do I run the gate in CI and block a regressed prompt? | Module 13 — the harness becomes a pipeline stage that fails the build |
| What does the approval board see? | Module 11 — the scorecard and calibration result are part of the controls record |
| What about a tuned model? | Module 7 — the tuning dataset's leakage checks protect the holdout in §3.4 |

```mermaid
flowchart LR
    M["Module 10:<br/>harness, judge,<br/>scorecard"] --> NEXT["Module 11:<br/>red-team and<br/>guardrails"]
    NEXT --> LATER["Module 12:<br/>operate and<br/>monitor"]
    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LATER fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **Evaluation is a loop, not a test:** a fixed golden set, a repeatable harness, a scorecard and a gate, with production failures feeding new cases back into the set.
2. **Three properties make agents hard:** non-determinism, multi-step trajectories and many right answers. Each has a specific counter-measure: repeats and intervals, trajectory metrics and fact-based checks with a rubric judge.
3. **Layer the checks, cheapest first:** deterministic checks (required tools, cited IDs, decline or clarify) are free and explain failures; spend judge calls only where rules cannot express the requirement.
4. **Build the golden set from what you have:** merge the benchmark and routing sets, add references, tiers and owners, mine logged runs for hard cases, and write references by hand.
5. **Keep a holdout and keep it clean:** tune on dev, gate on holdout, and check for leakage between the golden set and any tuning or few-shot data.
6. **Report per specialist, with intervals:** an aggregate hides the one specialist a model swap broke, and a 15-case pass rate has an interval of about ±0.2. Say so on the scorecard.
7. **The judge is a model you must measure:** calibrate it against human labels, read agreement together with kappa and recall on real failures, and fix the rubric, not the labels.
8. **Probe for bias:** swap answer order, pad a correct answer, and use a different, stronger model as judge than the one being judged. Pin the judge model and rubric across the runs you compare.
9. **Gate model swaps with a paired, non-inferiority test:** choose the margin first, run both systems on the same cases in the same session, and require the lower bound of the change to stay above the margin overall and per specialist.
10. **Use the managed service as a sidecar:** the Vertex AI Gen AI evaluation service and ADK's criteria add judged metrics and convenience; your harness owns the contract, the scorecard and the gate.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **Evaluation harness** | The code that runs every golden case through the system, records per-case results and computes the scorecard |
| **Golden dataset** | A fixed, versioned set of cases whose expected behaviour was decided in advance |
| **Case record** | One JSON line: question, expected behaviour, required tools, expected specialists, reference, tier, owner, split |
| **Reference** | A human-written description of a good answer, used by the judge and by reference-based metrics |
| **Tier** | Easy, hard or adversarial: the difficulty class of a case |
| **Dev / holdout split** | Cases used while tuning (dev) versus cases run only when deciding (holdout) |
| **Leakage** | A case, or its answer, appearing in the data used to tune the system, which inflates the score |
| **Non-determinism** | The same input yielding different outputs or paths across runs |
| **Trajectory** | The ordered list of tool calls (and hand-offs) a run made |
| **Trajectory match mode** | `EXACT`, `IN_ORDER` or `ANY_ORDER`: how strictly the actual trajectory must follow the expected one |
| **Task success** | A run that meets the case's deterministic outcome check and, where a reference exists, the judge's `pass` |
| **Routing accuracy** | The share of cases where the team consulted exactly the expected specialists |
| **Faithfulness (groundedness)** | Whether each claim in an answer is supported by the retrieved evidence |
| **p50 / p95 latency** | The median and 95th-percentile task time; the tail is what users feel |
| **Cost per task** | Token usage converted to dollars with configured prices, reported per 1,000 tasks |
| **Wilson interval** | A confidence interval for a proportion that behaves well for small samples and extreme rates |
| **Pass^k** | The strict reliability measure that a case must succeed on all k attempts (used in τ-bench) |
| **LLM-as-judge** | A model that grades another model's output against a rubric |
| **Rubric** | Numbered, checkable criteria with a defined verdict scale |
| **Calibration** | Comparing the judge with human labels to learn how far it can be trusted |
| **Cohen's kappa** | Agreement between two raters corrected for the agreement expected by chance |
| **Position bias** | A judge's tendency to favour the first or second answer regardless of content |
| **Verbosity bias** | A judge's tendency to favour longer answers |
| **Self-preference bias** | A judge's tendency to favour output from its own model family |
| **Pairwise evaluation** | Asking a judge which of two answers is better, per case, and summarising as win, loss and tie |
| **Paired bootstrap** | Resampling per-case differences between two systems on the same cases to get an interval on the change |
| **Non-inferiority margin** | The largest quality loss you accept for a cheaper or faster system, chosen before the comparison |
| **Regression gate** | A rule that decides from the scorecard whether a change may ship |
| **Gen AI evaluation service** | Google's managed service for judged and computed evaluation metrics, called through `client.evals.evaluate` |
| **`custom_function` metric** | A Python function the evaluation service runs on each dataset row; it needs no model call |

---

## 12. References

**Google Cloud and Vertex AI**

- Gen AI evaluation service overview — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview>
- Define your evaluation metrics (rubric, computation-based and custom function metrics) — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/determine-eval>
- Run an evaluation — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/run-evaluation>
- Evaluate agents with the GenAI client in the Agent Platform SDK — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-agents-client>
- Rubric-based metric details — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/rubric-metric-details>
- Evaluation quickstart — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-quickstart>

**Agent Development Kit**

- Why evaluate agents — <https://google.github.io/adk-docs/evaluate/>
- Evaluation criteria — <https://google.github.io/adk-docs/evaluate/criteria/>

**Statistics**

- `cohen_kappa_score` (scikit-learn) — <https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html>

**Papers**

- Zheng et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*. — <https://arxiv.org/abs/2306.05685>
- Wang et al. (2023). *Large Language Models are not Fair Evaluators*. — <https://arxiv.org/abs/2305.17926>
- Liu et al. (2023). *G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment*. — <https://arxiv.org/abs/2303.16634>
- Panickssery, Bowman and Feng (2024). *LLM Evaluators Recognize and Favor Their Own Generations*. — <https://arxiv.org/abs/2404.13076>
- Es et al. (2023). *Ragas: Automated Evaluation of Retrieval Augmented Generation*. — <https://arxiv.org/abs/2309.15217>
- Yao et al. (2024). *τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains*. — <https://arxiv.org/abs/2406.12045>

---

> **Next module:** _Module 11 — Security, Guardrails & Governance_, which covers agent-specific risks from the OWASP Top 10 for LLM Applications (prompt injection, excessive agency, tool poisoning, data leakage), guardrails including Model Armor and PII redaction, and a red-team suite that extends this module's adversarial cases, with the controls recorded for the approval board.
