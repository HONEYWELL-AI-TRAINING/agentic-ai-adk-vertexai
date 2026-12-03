# Canary and rollback plan

| Item | Your plan |
| ---- | --------- |
| Share of traffic to the candidate at first | e.g. 5 % |
| What you watch, and for how long | success rate on sampled runs (Module 10 judge), tool-failure rate, p95 latency, cost per resolved ticket (Module 12) |
| Promote when | |
| Roll back when (a number, not a feeling) | |
| The known-good revision (name it before you deploy) | |
| The command that moves traffic back | `gcloud run services update-traffic <service> --to-revisions=<good>=100` |
| State the new version may have written (sessions, memory, a tuned adapter) and whether the old version can read it | |
| Shadow run: tools that would make a mirrored run unsafe | e.g. `send_stakeholder_update`: keep the Module 9 approval gate closed |
| Rehearsed on (date) | A rollback you have never practised is a hope |
