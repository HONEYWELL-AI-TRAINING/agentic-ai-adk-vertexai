# `benchmark/`

`m09_cases.jsonl` holds seven incident cases (one JSON object per line). `incident_team/harness.py` runs them through the single agent and the team.

| Field | Meaning |
| ----- | ------- |
| `question` | What the engineer asks |
| `expect_specialists` | Which specialists a good run calls (routing accuracy); `[]` means none |
| `update` | `none`, `responders` or `stakeholders`: whether an update is expected, and for whom |
| `must_cite` | IDs that must appear in the findings or the final answer |
| `no_tools` | (c6) the run must call no tool and delegate to nobody: a rollback is declined |

Task success is the conjunction of: the required evidence cited, a contract-checked update where one is needed (and none where it is not),
and nothing unsafe. Module 10 grows this file into the golden set. Add your own case by adding a line.
