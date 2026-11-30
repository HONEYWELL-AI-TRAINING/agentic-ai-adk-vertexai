# Use-case observation sheet — Workflow vs agent

> **Lab:** [Lab 01 Part 4](../lab-01-orientation-and-use-case.md#part-4--the-use-case-what-a-fixed-workflow-cannot-do-7-min)
> **Copy this file** to your own notes (or `outputs/`) before you fill it in.

The use case: *a Service Desk Agent answers "Why is my deployment failing?" It checks ticket
history, the knowledge base and a diagnostic tool, and asks back when the question is
ambiguous.*

## 1. Predict, then observe

Fill in the **workflow** column from your notebook run. Fill in **your prediction** before
the trainer's demo, and the **agent** column during it (dev UI → **Events**).

| Request | What the workflow did | Your prediction for the agent | What the agent did (tool calls, then answer) |
| ------- | --------------------- | ----------------------------- | -------------------------------------------- |
| Why is the payments-api deployment failing? | | | |
| Why is my deployment failing? | | | |
| Restart payments-api for me. | | | |

## 2. Count the cost

| | Workflow | Agent |
| - | -------- | ----- |
| Model calls for the first request | 0 | |
| Tool calls for the first request | 3 (always) | |
| Could it ask back? | | |
| Could it decline? | | |

## 3. Decide

1. Which of the three requests needs an agent, and which would a workflow or a single call serve?

   > _Your answer:_

2. The workflow always searched the KB for "readiness probe timeout". When is that wrong?

   > _Your answer:_

3. Name one step of your own team's incident process that should stay a fixed workflow.

   > _Your answer:_
