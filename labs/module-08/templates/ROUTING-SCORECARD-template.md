# Routing scorecard: {{agent_names}}

> **Produced by:** Lab 03 Part 5 (`outputs/ROUTING-SCORECARD.md`) · **Date:** {{date}}
> **Model:** {{model}} · **Descriptions:** {{descriptions}} · **Routing set:** `benchmark/m08_routing.jsonl` ({{cases}} cases)

Module 10 starts from this scorecard. If a number here changes, say which change caused it.

## Scorecard

| Metric | Generalist (13 tools) | Router + 3 specialists | Reading |
| ------ | --------------------- | ---------------------- | ------- |
| Routing accuracy | {{generalist_routing}} | {{router_routing}} | {{reading_routing}} |
| Task success | {{generalist_success}} | {{router_success}} | {{reading_success}} |
| LLM calls per case | {{generalist_calls}} | {{router_calls}} | The delegation tax |
| Prompt tokens per case (all agents) | {{generalist_tokens}} | {{router_tokens}} | {{reading_tokens}} |
| Definition characters in the parent's request | {{generalist_chars}} | {{router_chars}} | Why the router's own prompt is small |
| Over-routed / under-routed cases | n/a | {{router_over}} / {{router_under}} | {{reading_under}} |

## Dev set against the held-out set

| Set | Cases | Routing accuracy | Task success |
| --- | ----- | ---------------- | ------------ |
| Dev (tuned against) | {{dev_cases}} | {{dev_routing}} | {{dev_success}} |
| Held out (looked at once) | {{holdout_cases}} | {{holdout_routing}} | {{holdout_success}} |

## Confusion (mis-routed cases: expected → called)

{{confusion}}

## Decision

{{decision}}

## Next review

- [ ] Re-run the whole set when a description, a tool list or a model changes (Module 10 automates this).
- [ ] Add a case for every real mis-route you meet in production, with its expected specialists.
