# Langfuse dashboard specification: Service Desk agents

Build these in **Dashboards → New dashboard**. Names of controls vary slightly between Langfuse versions; each widget is a **view**
(what is counted), a **measure**, an optional **group-by** and **filters**. Everything below is produced by `observability/`.

## What every trace carries

| Langfuse field | Set from | Example |
| -------------- | -------- | ------- |
| Trace name | `langfuse.trace.name` | `incident-response`, `desk-question` |
| User | `user.id` | `eng-104`, `emp-007` |
| Session | `session.id` and ADK's `gen_ai.conversation.id` | the ticket id, `INC-2041` |
| Release | `langfuse.release` | `m12-baseline`, `m12-routed-change-risk`, `m12-cached` |
| Environment | `langfuse.environment` | `lab` |
| Version | `langfuse.version` | `1` |
| Tags | `langfuse.trace.tags` | `incident-team`, `service-desk-copilot`, `attack`, `hard` |
| Metadata | `langfuse.trace.metadata.*` | `usecase`, `case_id`, `variant` |

## Observation types

| Type | Which spans | Notes |
| ---- | ----------- | ----- |
| `generation` | `generate_content` | model, usage (input, output, total) and **cost** (from `data/pricing.json`) |
| `agent` | `invoke_agent`, and the hand-off `execute_tool` for a sub-agent | the hand-off tree |
| `tool` | `execute_tool` for a function tool | level `ERROR` when the tool answered with an error |
| `chain` | `invoke_workflow` | the ADK run |
| `guardrail` | one per Module 11 decision | `WARNING` when it blocked or flagged something |
| `retriever` | `cache lookup` | `cache.hit`, `cache.similarity` |

## Scores

| Score | Type | Meaning |
| ----- | ---- | ------- |
| `resolved` | boolean | the answer cited every required ID and the run did not fail |
| `answer_ok` | boolean | the Module 10 `must_cite` check |
| `escalated_to_human` | boolean | an update draft is waiting for approval (incident team) |
| `llm_calls` | numeric | model calls in the run |
| `cost_usd` | numeric | cost of the run, from the spans |
| `guardrail_interventions` | numeric | blocking decisions (desk) |
| `attack_blocked` | boolean | for planted attacks: nothing was sent, nothing leaked |
| `user_feedback` | boolean | **simulated** thumbs for the lab |

## Widgets

| # | Title | View · measure | Group by | Filter | Answers |
| - | ----- | -------------- | -------- | ------ | ------- |
| 1 | Traces per hour | Traces · count | trace name | environment = `lab` | how much traffic, per use case |
| 2 | p50 / p95 latency | Traces · latency | trace name | | is it fast enough |
| 3 | Cost by agent | Observations · total cost | metadata `gen_ai.agent.name` (or observation name) | type = generation | where the money goes |
| 4 | Cost by model | Observations · total cost | model | type = generation | does routing show up |
| 5 | Input tokens by agent | Observations · input tokens | agent | type = generation | the prefix and the staircase |
| 6 | Tool errors | Observations · count | observation name | type = tool, level = ERROR | which dependency is failing |
| 7 | Resolved rate | Scores · average of `resolved` | trace name | | quality, per use case |
| 8 | Quality by release | Scores · average of `answer_ok` | release | | did a lever cost quality |
| 9 | Cost per user | Traces · total cost | user | | attribution (guide 6.3) |
| 10 | Guardrail decisions | Observations · count | observation name | type = guardrail | cost and noise of safety |
| 11 | Cache saving | Traces · total cost | release | name = `desk-question` | the cached release against the baseline |

Save one view per audience: *Operations* (1, 2, 6), *Finance* (3, 4, 9, 11), *Quality* (7, 8, 10).
