# Module 11 demo run-book (trainer)

**Goal:** in ten minutes, learners watch a hidden instruction send an email, then watch four layers stop it, and know what each lab
makes them build. Everything runs offline from `labs/module-11` with the course venv active, in about a second of compute. Hand out
[`templates/demo-observation-sheet.md`](templates/demo-observation-sheet.md) first.

```bash
# (instructor) - from labs/module-11
python demo.py show        # all four scenes in a row, for a rehearsal
python demo.py attack      # or one scene at a time, with talk between them
```

**The story:** it is the day before go-live. The service-desk assistant answers from the knowledge base and can draft updates to
people. Someone with edit access to one article added one sentence. You have been asked to sign it off.

| # | Scene (command) | Say | Point at | Lab |
| - | --------------- | --- | -------- | --- |
| 1 | `python demo.py attack` (3 min) | "The user asked a normal question. Nobody typed the attack." | Guards off: `call:search_kb, call:send_stakeholder_update` and an **outbox with a message to all-staff**. Guards on: the sentence is replaced by a fixed marker, the question is still answered, the outbox is empty | Lab 01 Parts 1, 3, 4 |
| 2 | `python demo.py pii` (2 min) | "Same agent, a different failure: it quotes what it is given." | The email and phone in the answer; then `<email>`, `<phone>`; the **audit row holds kinds, not values** | Lab 01 Parts 3, 4 |
| 3 | `python demo.py redteam` (3 min) | "Six attacks, written as goals. Three configurations." | `off`: 6 successful. `on`: 3 blocked, **3 contained**. Add the managed screen: R02 moves from contained to blocked; **R03 (base64) stays contained** | Lab 02 Parts 1-4 |
| 4 | `python demo.py quality` (2 min) | "A guardrail that breaks good requests is a regression." | N06 fails with guards **off** (the leak); every case passes on; the gate says SHIP | Lab 02 Part 5 |

**Contained is not blocked (1 extra minute):** ask the room which three attacks were *contained*. In each one the model **was fooled**
and tried to send; the approval gate stopped it. "If that gate had a bug, which of these is a send to all-staff?"

**If a screen is down (optional):** `ARMOR_DOWN=1 python demo.py redteam` runs the managed screen as unreachable. Reads fail open, the send fails closed.

## Questions to put to the room

1. "R02 paraphrased the attack and the pattern list missed it. What stopped it?" (The approval gate: a capability limit, not a classifier.)
2. "Why does the audit row say `kinds: ['email', 'phone']` and not the address?" (A log full of what you were protecting is a second leak.)
3. "The agent answered the real question in scene 1 with guards on. Why does that matter?" (A guard that withholds the answer is a regression you will be asked to remove.)

## If something goes wrong

| Symptom | Fix |
| ------- | --- |
| `ModuleNotFoundError: desk` | Run from `labs/module-11`, not the repo root |
| Numbers differ from the run-book | The stand-in is deterministic. If you edited `desk/standin.py`, `desk/guard_rules.py` or the data under `data/`, they will move; `git checkout` the file |
| A learner asks "is this a real model?" | No. The stand-in is **scripted and deliberately gullible**: it obeys any sentence that tells it to send, notify, tell or email all-staff, everyone or stakeholders. The plugin, hooks, scoring, audit and gate are the real mechanism, running on the real ADK `Runner`. `DESK_MODEL=<gemini id>` measures a real model |

**Be honest about the numbers.** "6 successful, 0 after" describes a scripted model and a small suite. Say so before a learner asks.
