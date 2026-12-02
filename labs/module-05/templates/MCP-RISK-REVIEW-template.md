# MCP server risk review: {{server}}

> Module 5 Solution Build (H3). Written {{date}} by {{reviewer}}. The facts in sections 1–4 were
> measured in Lab 02 by `review_server.py`, the wiretap log and the lab notebook; sections 5–6 are
> the reviewer's judgement. Guide §6.5 has a filled example.

## 1. The server

| Item | Value |
| ---- | ----- |
| Server, publisher, source | {{publisher}} |
| Version pinned | {{version}} |
| Transport, where it runs | {{transport}} |
| Protocol | {{protocol}} |
| Route the labs used | {{route}} |

## 2. Capability offered → used

{{inventory}}

Tools the agent is allowed (`tool_filter` in `ci_mcp.py`, `tools` in `.mcp.json`, `includeTools` in Gemini CLI):
{{allowed}}

Fingerprints locked at review (`outputs/{{lock_name}}.lock.json`):

{{fingerprints}}

## 3. What the agent actually sent

From the wiretap log of one agent run (`{{traffic_log}}`, Lab 01 Part 4):

{{traffic}}

## 4. Tests run against the controls

| Test | Result |
| ---- | ------ |
{{tests}}

## 5. Credential and untrusted input

| Item | Decision |
| ---- | -------- |
| Credential | {{credential}} |
| Untrusted content the server returns | {{untrusted}} |
| Change detection | {{change_detection}} |

## 6. Residual risk and decision

**Residual risk:** {{residual_risk}}

**Decision:** {{decision}}
