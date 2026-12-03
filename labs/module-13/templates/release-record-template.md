# Release record

One record per release. The gate result attaches to it. If any row below changes, it is a new release.

| Pin | Value | How it is pinned | Changed since last release? |
| --- | ----- | ---------------- | --------------------------- |
| Release id | | hash of the rows below (`release/record.py`) | |
| Prompt: Triage / Diagnostics / Change-Risk / Communications | | git commit; file hash | |
| Model id per role | | full id, never an alias | |
| Tuned model (Module 7) | | endpoint or version; `none` if not used | |
| Tools: MCP service | | image digest of the Cloud Run revision | |
| Golden set (Module 10) | | `golden_hash()` | |

| Deployment | Value |
| ---------- | ----- |
| Agent Engine resource | `projects/…/locations/…/reasoningEngines/…` |
| Cloud Run revision (known good, kept for rollback) | |
| Runtime service accounts | agent: … · MCP service: … · pipeline: … |
| Gate result (margin, verdict, report link) | |
| Approved by / date | |
