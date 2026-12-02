# Autonomy levels and failure modes: worksheet (Lab 01 Part 4)

Fill this in with your pair. Autonomy is per **action**, not per agent (guide §2.1).

| Level | The system may... | A human... |
| ----- | ----------------- | ---------- |
| L0 | Nothing on its own; it suggests | does the work |
| L1 | Read and answer | acts on the answer |
| L2 | Prepare an action (a draft, a plan, a record) | reviews it, then someone acts |
| L3 | Act, after a named human approved the exact action | approves |
| L4 | Act on its own within a policy | is told afterwards |

## Part A: give each ask a level

The incident from the demo: *"payments-api rollout is stuck (INC-2041). Find out why, tell me whether DEP-8812 is to blame, and draft an update for stakeholders."*

| Action in the ask | Level (L0 to L4) | Control that enforces it | Where it is enforced |
| ----------------- | ---------------- | ------------------------ | -------------------- |
| Find out why | | | |
| Judge whether DEP-8812 is to blame | | | |
| Draft the update | | | |
| Send the update to stakeholders | | | |

## Part B: pick one failure mode and write its detector (guide §2.2)

| Failure mode | How it would show up | Detector (code, metric or person) | Control |
| ------------ | -------------------- | --------------------------------- | ------- |
| The supervisor skips a specialist | | | |
| Two agents write the same state key | | | |
| The draft cites an ID nobody found | | | |
| The approver clicks "approve" on everything | | | |
| A plan step nobody allowed appears | | | |
