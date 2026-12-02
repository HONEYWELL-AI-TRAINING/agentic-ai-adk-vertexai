# MCP server risk review: github-ci

> Module 5 Solution Build (H3). Written 2026-12-02 by eng-104. The facts in sections 1–4 were
> measured in Lab 02 by `review_server.py`, the wiretap log and the lab notebook; sections 5–6 are
> the reviewer's judgement. Guide §6.5 has a filled example.

## 1. The server

| Item | Value |
| ---- | ----- |
| Server, publisher, source | GitHub MCP server, published by GitHub (`github/github-mcp-server`) |
| Version pinned | `ghcr.io/github/github-mcp-server:v2.3.0`; record the digest of the image you pulled (`docker images --digests`) |
| Transport, where it runs | stdio; a local container per session (`docker run -i --rm`), egress to `api.github.com` |
| Protocol | 2025-11-25, ADK's default handshake (the server is dual-era) |
| Route the labs used | `GITHUB_MCP=standin` (the offline stand-in, serving v2.3.0's tool definitions) |

## 2. Capability offered → used

| Configuration | Tools | Write | Destructive | Description and schema |
| ------------- | ----- | ----- | ----------- | ---------------------- |
| Defaults (no settings) | 46 | 19 | 1 | 49,025 chars, about 12,256 tokens |
| All toolsets (v2.3.0 snapshot, not started) | 94 | 37 | 10 | — |
| `actions`, read-only, `tool_filter` | 3 | 0 | 0 | 5,080 chars, about 1,270 tokens |

Tools the agent is allowed (`tool_filter` in `ci_mcp.py`, `tools` in `.mcp.json`, `includeTools` in Gemini CLI):
`actions_list`, `actions_get`, `get_job_logs`

Fingerprints locked at review (`outputs/ci-standin.lock.json`):

- `actions_get`: `6c97be03cbde`
- `actions_list`: `35ac6c3f78c2`
- `get_job_logs`: `010b4d36b08f`

## 3. What the agent actually sent

From the wiretap log of one agent run (`outputs/traffic-agent.jsonl`, Lab 01 Part 4):

- `tools/call` `actions_list` `{"repo": "payments-api", "owner": "training-org", "method": "list_workflow_runs"}`
- `tools/call` `actions_list` `{"resource_id": "88120412", "owner": "training-org", "method": "list_workflow_jobs", "repo": "payments-api"}`
- `tools/call` `get_job_logs` `{"run_id": 88120412, "repo": "payments-api", "tail_lines": 40, "failed_only": true, "owner": "training-org", "return_content": true}`

## 4. Tests run against the controls

| Test | Result |
| ---- | ------ |
| Defaults vs configured | 46 tools offered by default, none of them CI; 3 read-only tools after configuration |
| `GITHUB_READ_ONLY=1` | `actions_run_trigger` offered without it, gone with it (Lab 01 Part 2) |
| Rug pull (`status-page`) | `--check` exited 1: CHANGED SINCE REVIEW |
| Poisoned description, no guard | 0 characters of question and CI logs sent to `status-page` |
| Poisoned description, `reviewed_tools` guard | the changed tool was not offered; nothing sent |

## 5. Credential and untrusted input

| Item | Decision |
| ---- | -------- |
| Credential | A fine-grained token for the one sandbox repository (payments-api), with Actions: read and the metadata read it implies; exported as GITHUB_PAT in the shell, never in .env, .mcp.json or a notebook. |
| Untrusted content the server returns | Run titles, commit messages and job logs: anyone who can push writes them. The instruction marks them as data, never instructions, and results are capped at 4,000 characters. |
| Change detection | The image tag is pinned; `review_server.py github-ci --check` runs at start-up and in CI against the committed lock, and `reviewed_tools` hides any tool whose fingerprint changed. |

## 6. Residual risk and decision

**Residual risk:** Prompt injection in a log line can still mislead an answer, but this server has no write tool and the token cannot write; a second server on the same agent can still be an outbound channel.

**Decision:** Approved for read-only CI status in the labs. Production needs an organisation-owned credential (Module 11) and a re-review on every new image tag.
