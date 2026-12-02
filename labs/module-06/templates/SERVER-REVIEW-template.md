# MCP server risk review: {{server}}

> Module 6 Solution Build (H3). Written {{date}} by {{reviewer}}. Sections 1–4 come from the Lab 03
> notebook (`review_server.py`, the test suite, the audit log); sections 5–6 are the reviewer's
> judgement. This is the review you applied to GitHub's server in Module 5, applied to your own.

## 1. The server

| Item | Value |
| ---- | ----- |
| Server, source, version | {{version}} |
| Transport | {{transport}} |
| Identities and scopes | {{identities}} |

## 2. Capability offered, per caller

{{inventory}}

Fingerprints locked at review (`outputs/{{lock_name}}.lock.json`):

{{fingerprints}}

## 3. Tests run against the controls

| Test | Result |
| ---- | ------ |
{{tests}}

## 4. What the audit log shows

{{audit}}

## 5. Credentials and untrusted input

| Item | Decision |
| ---- | -------- |
| Client credential | Lab tokens, audience-bound to the server URL, 8 hours; in production the organisation's identity provider |
| Server credential | One ticketing API key without `admin`; a read-only key for the stdio variant |
| Untrusted content the server returns | Ticket titles, summaries and notes: marked as data in every description |
| Change detection | `review_server.py --check` against the locked fingerprints, in CI |

## 6. Residual risk and decision

**Why only the workflow holds `tickets:escalate`:** {{why_workflow}}

**Residual risk:** {{residual_risk}}

**Decision:** {{decision}}
