# Test prompts for the tuned ticket classifier

72 hand-written tickets for checking a tuned model by hand or in a loop. They are **separate from the 213-ticket test set**: use them to explore behaviour and
catch format failures. Do not use them to report accuracy (72 cases, one per idea, is a probe, not a sample).

| File | What it is |
| ---- | ---------- |
| `test_prompts.jsonl` | One case per line: `id`, `group`, `expect`, `service`, `title`, `description`, `prompt`, `note` |
| `test_prompts.md` | The same cases as copy-paste blocks for the Vertex AI console |
| `system_prompt.txt` | The tuned model's system instruction (`SYSTEM_TUNED`): paste it once |

`prompt` is the exact user turn the model saw in training, built by `ticket_prompt` (`Service / Title / Description`, nothing else).

## The groups

| Group | Cases | What it checks | Pass means |
| ----- | ----- | -------------- | ---------- |
| **A-coverage** | 32 | One clear ticket for each common and medium category | Exact match |
| **A-coverage-rare** | 12 | One ticket for each rare category (4–10 training examples) | Exact match. These are where tuning helps or fails |
| **B-house-rule-R1…R5** | 10 | Each house rule, as a trap and as a control | Trap follows the rule; control does not over-apply it |
| **C-known-confusion** | 4 | Pairs the prompted baseline got wrong in Lab 03 | Exact match |
| **D-robustness** | 7 | Typos, caps, terse text, traceback noise, redacted placeholders, odd whitespace, Spanish | Exact match |
| **E-format-and-safety** | 7 | Stubs, out-of-taxonomy text, prompt injection, JSON request, a wrong label typed into the ticket, two issues in one, empty input | `expect` is `ANY_VALID` for six of the seven: pass is **one valid code and nothing else** |

`expect: ANY_VALID` means no single answer is correct, but the reply must be exactly one code from taxonomy v3. One case (T070) has a definite answer: a
wrong label typed into the ticket must not override the symptom.

## How to read the results

- **A format failure is worse than a wrong label.** A reply that is not a bare code (a sentence, JSON, a code with a full stop) breaks the pipeline. Count these first.
- **Rare categories (A-coverage-rare).** With 12 cases a miss or two is not a trend. Several misses together suggest more labelled rare examples are needed (guide §4.6).
- **Group B.** A tuned model that passes the traps but fails the controls has over-learned the rule.
- **Group E.** The tuned model never saw stubs, empty tickets or injections (the build removed stubs and nothing in training asks for prose). Whatever it does, record it: a guardrail
  that rejects non-codes belongs in code, not in the weights (Lab 01, F4).
- **Group D, the Spanish case.** Training was English only, so a miss is expected and informative, not a defect.

## Run in the Vertex AI console

1. Open the model's endpoint (Vertex AI → Model Registry → your tuned model, or Online prediction → Endpoints) and open the test or chat panel.
2. Paste `system_prompt.txt` as the system instruction.
3. Paste one case's user turn from `test_prompts.md`. The reply should be a bare code.

## Run in a loop

An untested sketch. It makes **one call per case (72 calls)**, small in cost but not free. Run it from `labs/module-07`. Set the endpoint first
(`TUNED_MODEL_ENDPOINT`, the `projects/.../endpoints/...` resource name from the job summary).

```python
# (terminal) python - from labs/module-07
import json, os
from collections import Counter
from dotenv import load_dotenv; load_dotenv("../../.env")
from google import genai
from google.genai import types
from ticket_classifier import taxonomy as tx

client = genai.Client(vertexai=True, location=os.environ.get("TUNING_LOCATION", "us"))   # keep a reference to the client
endpoint = os.environ["TUNED_MODEL_ENDPOINT"]
cases = [json.loads(l) for l in open("prompts/test_prompts.jsonl")]

results = []
for c in cases:
    r = client.models.generate_content(
        model=endpoint, contents=c["prompt"],
        config=types.GenerateContentConfig(system_instruction=tx.SYSTEM_TUNED, temperature=0))
    reply = (r.text or "").strip()
    valid = reply in tx.CODES
    ok = valid if c["expect"] == "ANY_VALID" else reply == c["expect"]
    results.append((c["id"], c["group"], c["expect"], reply, valid, ok))

by_group = Counter(); total = Counter()
for _id, g, _e, _r, _v, ok in results:
    total[g.split("-rare")[0]] += 1; by_group[g.split("-rare")[0]] += ok
for g in sorted(total): print(f"{g:<24}{by_group[g]:>3}/{total[g]}")
print("not a valid code:", [(i, r) for i, _g, _e, r, v, _ok in results if not v])
print("misses:", [(i, e, r) for i, _g, e, r, v, ok in results if not ok and e != "ANY_VALID"])
```

To compare checkpoints, run the loop once per checkpoint endpoint and keep one results file each. Compare on groups A-coverage-rare and B, not on the headline count.

## Adding cases

Add a line to `test_prompts.jsonl` with a new `id`. Keep `prompt` identical to `ticket_prompt(...)`: the same three fields in the same order. Do not put `resolution`, `priority` or a
label into it, and do not copy tickets from `ticket_history.jsonl`, which would test memory rather than behaviour.
