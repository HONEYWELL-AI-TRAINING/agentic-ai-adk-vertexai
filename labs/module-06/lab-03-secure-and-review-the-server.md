# Lab 03 — Secure the server and review it before you commit

| | |
| --- | --- |
| **Level** | Intermediate → Advanced |
| **Duration** | ~25 minutes |
| **Covers** | H2 Step 4 (tokens, scopes, audit) · H3 (Solution Build: custom Service Desk MCP server; agent refactored to use it) |
| **Guide sections** | §5.4 · §6.1–§6.7 · §8.2–§8.3 |
| **Notebook** | [`notebooks/lab-03-secure-and-review-the-server.ipynb`](notebooks/lab-03-secure-and-review-the-server.ipynb) · solution in [`solutions/`](solutions/lab-03-secure-and-review-the-server.ipynb) |
| **You will need** | Labs 01 and 02 finished in this folder (`get_ticket`, `_result`, `number_desk_evidence`). No model calls in this lab. `git` for the last check; without it that check is skipped. |

## Learning objectives

By the end of this lab you will be able to:

1. Bind tokens to the server with an audience check, and show that expired, forged and mis-addressed tokens are refused.
2. Turn scopes into per-caller allow-lists, and explain why a hidden tool beats a refused call.
3. Run Module 4's approved escalation through the server, and show that a replay pages once and the page target comes from the catalogue.
4. Keep ticket text out of the audit log while still being able to match a line to a record.
5. Review your own server as a third party would: inventory per identity, lock fingerprints, catch a change, run the test suite.
6. Justify, in writing, who holds the escalate scope, what risk remains and whether you would ship.

This lab secures use case 1 (read) and use case 2 (approved escalation) from Lab 01:

```mermaid
flowchart TB
    N["Network<br/>localhost bind, Host and Origin checks"] --> AU["Authentication<br/>JWT: signature, issuer, expiry, AUDIENCE (Part 1)"]
    AU --> AZ["Allow-lists<br/>scopes per tool (Part 2), enabled tags, client tool_filter"]
    AZ --> V["Input validation<br/>types, enums, patterns (Lab 01)"]
    V --> RL["Rate limits<br/>per caller (Part 3)"]
    RL --> CR["Least-privilege credential<br/>the server's own API key"]
    CR --> AD["Audit log<br/>every call, every refusal (Part 3)"]

    style N fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AU fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style AZ fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style V fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style RL fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style CR fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style AD fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

---

## Part 1 — Bind tokens to this server: the audience check (5 min)

Over HTTP every request carries a bearer token, and `JWTVerifier` checks it before any tool runs (guide §6.3). The
starter's `token_verifier()` checks signature, issuer and expiry but **not who the token was issued for**. Test it with
four tokens first: one right, three that must not work.

```python
# (notebook)
tokens = {
    "right audience": desk_lab.token("service-desk-agent", "read"),
    "another server's audience": desk_lab.token("service-desk-agent", "read", audience="https://other-server.example/mcp"),
    "expired": lab_idp.mint("service-desk-agent", ["tickets:read"], hours=-1),
    "signed by someone else": RSAKeyPair.generate().create_token(
        subject="service-desk-agent", issuer=ISSUER, audience=URL, scopes=["tickets:read"]),
}
```

**Expected with the starter** (the bug):

```text
right audience               accepted
another server's audience    accepted
expired                      refused (MCPError)
signed by someone else       refused (MCPError)
```

A token minted for a *different* service is accepted here. That is the **confused deputy**: a token stolen from any
service that shares the identity provider works on this one. Fix `token_verifier()` in
`service_desk_mcp/server.py` (`TODO (Lab 03 Part 1)`): pass `audience=URL`. The server holds the old code, so the
check cell restarts it first.

**Expected after the fix** (deterministic):

```text
right audience               accepted
another server's audience    refused (MCPError)
expired                      refused (MCPError)
signed by someone else       refused (MCPError)
✅ Part 1 checks passed
```

| Token presented | Result | What it proves |
| --------------- | ------ | -------------- |
| None | 401, `WWW-Authenticate: Bearer` (Lab 02 Part 1) | Authentication on every request |
| Right signer, right audience, in date | Accepted; `client_id` from `sub`, scopes from `scope` | The identity the tools see |
| Right signer, another audience | 401 | No token passthrough, no confused deputy |
| Expired, or signed by another key | 401 | The basics |

> **Common trap:** Treating "valid signature" as "valid for me". The MCP authorisation specification says a server
> **must** check that a token was issued for it, and **must not** forward client tokens to the API. The server's own
> API key is a different credential, held by the server (guide §6.2).

## Part 2 — Scopes as allow-lists, and the approved escalation (5 min)

Authentication says who is calling; scopes say what they may do (guide §6.4). The starter's `escalate_ticket` has no
`auth=`, so every valid token sees it. Add `auth=require_scopes("tickets:escalate")` to its decorator
(`TODO (Lab 03 Part 2)`), restart, and list the tools with three identities.

**Expected with the starter** (the bug):

```text
service-desk-agent   tickets:read                   -> ['escalate_ticket', 'get_ticket', 'search_tickets']
vscode-eng-104       tickets:read tickets:write     -> ['create_ticket', 'escalate_ticket', 'get_ticket', 'search_tickets', 'update_ticket']
...
AssertionError: escalate_ticket({...}) unexpectedly succeeded
```

The last line is not a test glitch: the engineer's call **went through and paged the team**. A chat window must not be
able to do that.

**Expected after the fix** (deterministic):

```text
service-desk-agent   tickets:read                   -> ['get_ticket', 'search_tickets']
vscode-eng-104       tickets:read tickets:write     -> ['create_ticket', 'get_ticket', 'search_tickets', 'update_ticket']
escalation-workflow  tickets:read tickets:escalate  -> ['escalate_ticket', 'get_ticket', 'search_tickets']
engineer calls escalate_ticket -> Unknown tool: 'escalate_ticket'
✅ Part 2 scope checks passed
```

The engineer's model cannot be talked into calling a tool it never sees, and the call does not even confirm that the
tool exists.

| Allow-list | Mechanism | Example here |
| ---------- | --------- | ------------ |
| Which tools a caller sees and may call | `auth=require_scopes(...)` | The table above |
| Which tools a transport offers | `mcp.enable(tags={"read"}, only=True)` | stdio offers 2 (Lab 02 Part 4) |
| Which tools a client accepts | `tool_filter` in ADK, `tools` in `.mcp.json` | The agent takes 2 even from a broader token |
| Which values an argument may take | `Literal` enums; server-side lookups | `priority` is P1 or P2; the page target comes from the catalogue |

**Use case 2: the approved escalation.** Module 4's workflow keeps its human approval; only the write moves
(`approval_mcp.py`, guide §5.4). The notebook runs the node twice with the same state, as a resume after a crash would.
The proposal asks to page `@everyone`; watch who is paged:

```mermaid
sequenceDiagram
    participant W as Workflow
    participant H as On-call engineer
    participant S as Service Desk server
    participant A as Ticketing API
    W->>H: interrupt, proposal INC-2041 P2 to P1
    H-->>W: approve, by eng-104
    W->>S: escalate_ticket, Bearer workflow token
    S->>S: page target from the catalogue, not the proposal
    S->>A: POST escalations, Idempotency-Key INC-2041:P1
    A-->>S: created (or the first result, replayed)
    S-->>W: priority P2 to P1, paged payments-platform on-call
```

**Expected** (deterministic on fresh state):

```text
first : {'status': 'success', 'ticket': 'INC-2041', 'priority_from': 'P2', 'priority_to': 'P1', 'paged': 'payments-platform on-call (eng-104)', 'replayed': False}
second: {'status': 'success', 'ticket': 'INC-2041', 'priority_from': 'P2', 'priority_to': 'P1', 'paged': 'payments-platform on-call (eng-104)', 'replayed': True}
priority P3 -> Input should be 'P1' or 'P2' [type=literal_error, input_value='P3', input_type=str]
✅ Part 2 escalation checks passed
```

- The proposal's `page: "@everyone"` was **ignored**: the server pages the owning team's on-call engineer from the catalogue.
- The second run is `replayed: True`: one escalation per ticket and level, however often the workflow replays.
- `P3` is rejected before any code runs: the enum is an allow-list of values.

> **Common trap:** Treating `approved_by` as proof of approval. It is an argument; anything holding the escalate scope can
> write any engineer's ID there. What makes approval real is that **only the workflow**, which runs Module 4's
> `interrupt()`, holds a token with `tickets:escalate`. Module 9 moves the approval record itself into the system of record.

## Part 3 — Audit without leaking, and rate limits (5 min)

The audit log is middleware, so no tool can forget it (guide §6.6). Run `create_ticket` as the engineer and look at what
the log holds. With the starter `_redact`, the answer is *everything*:

```text
{"caller": "vscode-eng-104", "tool": "create_ticket", "args": {"service": "orders-api", "title": "Checkout p95 above 2 s after DEP-8807", "summary": "p95 latency 2.4 s since 07:10 UTC.", "deployment": "DEP-8807"}, "outcome": "ok"}
AssertionError: free text must not be logged in full: replace it with its length and a hash in _redact()
```

Fix `_redact` in `service_desk_mcp/audit.py` (`TODO (Lab 03 Part 3)`): each `FREE_TEXT` value (a `str`) becomes
`<N chars xxxxxxxx>`, the length and the first 8 hex digits of its SHA-256. Identifiers and enums stay as they are.

**Expected after the fix** (the hash is deterministic for this title):

```text
{"caller": "vscode-eng-104", "tool": "create_ticket", "args": {"service": "orders-api", "title": "<37 chars 1cf4c0f4>", "summary": "<34 chars d00a6348>", "deployment": "DEP-8807"}, "outcome": "ok"}
✅ Part 3 redaction check passed
```

| Log | Do not log |
| --- | ---------- |
| Caller, scopes, tool, IDs and enums, outcome, duration | Tokens and API keys |
| Refusals: hidden tools, validation errors, rate limits | Free text in full: it is ticket content with its own retention rules |
| A hash of free text, to match a line to a record | Tool results: the system of record holds them |

Rate limits are per caller, keyed on the token's client ID. Thirty back-to-back `get_ticket` calls as a new identity:

**Representative output** (the split varies by a call or two with timing, because the connection's set-up requests use part of the burst):

```text
30 back-to-back get_ticket calls: ok 18, limited 12, audited refusals 12
```

The check asserts that every refused call is an audit record (`error:RateLimitError`). A rate-limited call is a
JSON-RPC error, not a tool result, so ADK reports it as a failed call: size the burst for a full agent turn, remembering that
ADK lists tools before every model call.

> **Common trap:** Logging free text "just for debugging". An audit log outlives the ticket, is read by more people than the
> ticket, and is rarely under the same retention rules. Log what you need to *correlate*, not what the user *said*.

## Part 4 — Review your own server, lock it, and commit the Solution Build (10 min)

You applied Module 5's review to GitHub's server. Apply it to yours (guide §6.7, §8.3). This part is design-and-verify: you
run the review, prove it catches a change, run the whole suite, and write the judgement a tool cannot make for you.

**Step 1: inventory as each identity.** `review_server.py` reads the same `.mcp.json` the IDE host uses. Run it as each
identity a client will have; lock the stdio baseline:

**Expected** (the fingerprints are deterministic for the reference tool definitions; yours differ if your docstrings do):

```text
--- service-desk-local (stdio, the read-only key): locked as the baseline
search_tickets           allowed     800 chars  d31e2d6abb9c  -
get_ticket               allowed     471 chars  4eb4615ccbe5  -
2 tools, 1271 chars of descriptions and schemas; 2 allowed by .mcp.json
locked 2 fingerprints in outputs/service-desk-local.lock.json
--- service-desk as vscode-eng-104
search_tickets           allowed     800 chars  d31e2d6abb9c  -
get_ticket               allowed     471 chars  4eb4615ccbe5  -
create_ticket            allowed     816 chars  b5e0536bbc57  WRITE
update_ticket            allowed     700 chars  0730c6c4b1b2  WRITE
4 tools, 2787 chars of descriptions and schemas; 4 allowed by .mcp.json
--- service-desk as escalation-workflow
search_tickets           allowed     800 chars  d31e2d6abb9c  -
get_ticket               allowed     471 chars  4eb4615ccbe5  -
escalate_ticket          allowed     741 chars  7ee95cec7672  WRITE
3 tools, 2012 chars of descriptions and schemas; 3 allowed by .mcp.json
```

Compare with Module 5: 46 tools and about 49,000 characters for GitHub's defaults; here 5 tools and about 3,500 characters in total, and the
agent sees two of them.

**Step 2: a rug pull.** The notebook changes one sentence of `search_tickets`'s description after the lock, runs `--check`,
and then puts the sentence back:

```text
CHANGED SINCE REVIEW: search_tickets
✅ the change was caught, and the file is back as it was
```

**Step 3: the whole suite.** **Expected:**

```text
PASS  test_contract_matches_module_1
PASS  test_errors_the_model_can_act_on
PASS  test_each_identity_sees_its_own_tools
PASS  test_tokens_for_other_audiences_are_refused
PASS  test_writes_are_idempotent
PASS  test_audit_log_holds_no_free_text
```

**Step 4: the judgement.** Fill in three strings in your own words (at least a sentence each), then the notebook renders
[`SERVER-REVIEW.md`](templates/SERVER-REVIEW-template.md) from the template with the facts it measured:

| Write-up | What a good answer does |
| -------- | ----------------------- |
| `WHY_WORKFLOW` | Names `approved_by` as an argument, and the *sole holder of the scope* as the control |
| `RESIDUAL_RISK` | Names prompt injection in ticket text, what the agent's read-only token limits it to, and what Module 11 adds |
| `DECISION` | Ships, ships with conditions, or does not ship, and names the conditions (CI checks, key handling, audit store) |

**Step 5: commit.** The last cell prints what you would stage and proves nothing secret is staged: `outputs/` holds the
API keys, the IdP's private key and the audit log, and is git-ignored.

```bash
# (terminal) from the repo root; the notebook prints this, it does not run it
git add labs/module-06/service_desk_mcp labs/module-06/ticketing_api.py labs/module-06/lab_idp.py \
        labs/module-06/service_desk_agent/desk_mcp.py labs/module-06/service_desk_agent/agent_m06.py \
        labs/module-06/approval_mcp.py labs/module-06/test_service_desk_server.py labs/module-06/.mcp.json \
        labs/module-06/SERVER-REVIEW.md
git commit -m "M06: Service Desk MCP server; agent, IDE and escalation step use it instead of direct imports"
```

> **Production baseline:** Run `test_service_desk_server.py` and `review_server.py <server> --check` in CI. The first proves the
> contract and the security behaviour; the second makes any change to what models read a reviewed change. Module 13 adds both to
> the deployment pipeline, with the server on Cloud Run behind the organisation's identity provider.

---

## Checkpoint questions

<details>
<summary>1. With the starter, a token minted for another server was accepted. Walk through how that could be exploited.</summary>

An attacker who obtains a token issued to any service that trusts the same identity provider, for example a low-privilege
internal tool, presents it here. The signature and issuer are valid, so without an audience check the server accepts it and
applies whatever scopes the token carries. Binding tokens to the server's own URL makes a token useful for exactly one service.
</details>

<details>
<summary>2. The engineer's <code>escalate_ticket</code> call went through with the starter. What two controls would each have stopped it, and why do you want both?</summary>

A scope check on the tool (`require_scopes("tickets:escalate")`) hides and refuses it; a read/write-only ticketing API key
would make the API refuse the escalation even if the tool were reachable. You want both because each fails differently: a code
change can drop a decorator, a key's rights are enforced outside your code.
</details>

<details>
<summary>3. The workflow's proposal said <code>page: "@everyone"</code> and the server paged one engineer. Where did that decision move, and what does it buy?</summary>

It moved from the caller (a model, or an edited proposal) to the server, which looks the on-call engineer up in the read-only
catalogue. Nobody holding any token can choose whom to page, so a prompt injection or a typo cannot page the wrong people.
</details>

<details>
<summary>4. Why log a length and a hash of the ticket title instead of nothing at all?</summary>

The hash lets you match an audit line to a record without storing the text: given a ticket's title you can recompute
the hash and find who created it. The length helps spot anomalies such as a 2,000-character summary. Nothing at all
would make the log useless for the investigation it exists for.
</details>

<details>
<summary>5. What does <code>review_server.py --check</code> catch that the test suite does not, and what would you do on a failure in CI?</summary>

It catches changes to what the model *reads*: a reworded description or schema that no functional test would flag. On a failure, a
human reads the diff, decides whether the new text is acceptable, and re-locks deliberately, so every change to a tool's
definition is a reviewed change.
</details>

---

## Clean up

`outputs/` (keys, the IdP key pair, `catalogue.db`, the audit log and locks) is git-ignored; delete it to start afresh. Keep
`SERVER-REVIEW.md` and, on purpose, a copy of `outputs/service-desk-local.lock.json` if you want the fingerprints under
version control.

**Next module:** *Module 7 — Fine-Tuning LLMs on Vertex AI*, which opens Day 3: when fine-tuning is the right tool, a tuning dataset built from historical tickets
with leakage and PII checks, and a tuned ticket classifier compared with the prompted baseline on accuracy, latency and cost per 1,000 tickets.
