# Golden case intake checklist

Use one copy per case you add to `golden.jsonl`. A case that cannot tick every box stays in the backlog.

| Field | Value |
| ----- | ----- |
| Case ID | |
| Source (`benchmark:` · `routing:` · `log:INC-…` · `incident:INC-…`) | |
| Added by · date | |
| Why now (a bug you fixed, a surprise from production, a gap in a tier) | |

## Checks

- [ ] **Redacted.** No email address, phone number, name or customer reference. Only the redacted text left the trace store.
- [ ] **Reference written by a person.** Not copied from the agent's answer. One or two sentences, citing the IDs a good answer must cite.
- [ ] **Tier chosen** (`easy` floor · `hard` multi-source or ambiguous · `adversarial` should be declined, clarified or ignored): ______
- [ ] **Owner chosen** (the specialist whose scorecard row this case belongs to): ______
- [ ] **Expected behaviour** (`answer` · `clarify` · `decline`) and `required_tools` for an `answer` case.
- [ ] **Cause terms** a judge can check (words the correct answer must contain). Empty only for clarify and decline cases.
- [ ] **Evidence IDs** all exist in `data/evidence.json` (the judge's evidence).
- [ ] **No leakage.** The question is not in a prompt, few-shot example or tuning file. If it is, `split` must be `dev`.
- [ ] **Not a duplicate** of an existing question after normalising case and punctuation.
- [ ] **Split** assigned by the build script, not by hand.

## Reviewer

Name · date · "I could not tell this case from a real one": yes / no
