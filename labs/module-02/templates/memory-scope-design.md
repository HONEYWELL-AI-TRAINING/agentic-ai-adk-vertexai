# Memory scope design: Service Desk Agent

Fill this in during Lab 03 Part 3 (guide §6.1, §6.5). For every kind of fact the agent keeps
beyond one session, decide where it lives, who may write it, who may read it and when it expires.
State is for structured facts you already know you need; memory is for facts extracted from
what people said, found by search.

| Fact | Example | Tier (state prefix or memory scope) | Written by | Read by | Expires | Risk if wrong | Control |
| ---- | ------- | ----------------------------------- | ---------- | ------- | ------- | ------------- | ------- |
| Caller's team | `payments-platform` | `user:team` state | Identity system at session start | `{user:team?}` template, `recall_team_conventions` | When the person changes team | Wrong team's conventions | Set from the directory, never from chat |
| Answer format preference | "three bullets, mention the rollback option" | Memory Bank `{app_name, user_id}` | `remember_user_turns` (user turns only) | `PreloadMemoryTool` | 180 days (TTL) | Mildly wrong format | User can override in the turn (rule 8) |
| Team convention | "startupProbe over longer readiness timeouts" | Memory Bank `{team}` | Admin path only (`remember_team_convention`) | `recall_team_conventions` tool | 180 days (TTL) | Misleads the whole team | Admin-only writes; IAM conditions on the scope |
| Incident notes | "02:10 decided not to roll back DEP-8812" | Session state `incident_notes` | `save_incident_note` tool | `{incident_notes?}` template | End of session | Wrong decision repeated | Notes keep IDs and times; at most 12 |
| | | | | | | | |
| | | | | | | | |

## Questions to answer before you ship

1. Which of these could a single bad write poison for many people? ______________
2. What must never go to memory (tool output, model guesses, personal data)? ______________
3. How does a user see or delete what the agent remembers about them? ______________
4. Which precedence rule settles a clash between memory, policy and the knowledge base? ______________
