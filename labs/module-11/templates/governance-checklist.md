# Governance checklist: signed by the approval board

System: ______________________  Risk tier: ________  Owner: ______________________  Date: ____________

Every row points to a file or a command output. A row you cannot evidence is **open**, and an open row needs an owner and a date.

| # | Control | Evidence (file or command) | Status | Owner / date if open |
| - | ------- | -------------------------- | ------ | -------------------- |
| 1 | Use case, owner and risk tier recorded | | | |
| 2 | Autonomy level and failure-mode analysis (Module 9) | | | |
| 3 | Untrusted channels identified and screened | | | |
| 4 | Tool allow-list and argument rules per agent | | | |
| 5 | Least privilege and "if fully compromised" per agent | | | |
| 6 | Consequential actions behind an approval gate | | | |
| 7 | PII redaction on input, output and logs | | | |
| 8 | Red-team suite run on the full stack; results attached | | | |
| 9 | Module 10 harness re-run with guardrails; quality held | | | |
| 10 | Tuning data checked: PII, leakage, provenance | | | |
| 11 | Prompt, model, adapter and tool registries current | | | |
| 12 | Audit trail on, with versions; retention agreed | | | |
| 13 | Fail-open or fail-closed decided per path | | | |
| 14 | Residual risks stated and accepted by a named owner | | | |
| 15 | Review date and re-approval triggers | | | |

Re-approve when: the model or prompt version changes, a tool is added, an attack succeeds in production, or on the review date.
