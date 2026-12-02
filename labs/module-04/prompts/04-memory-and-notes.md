# 04 · Multi-turn, notes and memory

Send these turns **in order, in one session**. They test follow-ups, incident notes (`save_incident_note`) and team conventions (`recall_team_conventions`).

## A · Follow-up questions (one session)

1. `Is payments-api healthy right now?`
2. `What is the ticket for that?` → resolves "that" to the payments rollout: INC-2041.
3. `And what does the knowledge base suggest?` → KB-0207, without asking which service again.
4. `Has anyone proposed a fix?` → CR-3318, waiting for CAB approval.
5. `Summarise the incident in three bullets.` → uses what is already gathered. Few or no new tool calls.

## B · Incident notes (one session)

1. `Save a note: INC-2041 root cause is start-up 41 s versus readiness timeout 30 s.` → `save_incident_note` is called.
2. `Save a note: the fix is CR-3318, waiting for CAB approval.` → second note saved.
3. `What notes do we have so far on this incident?` → lists both notes. The dynamic context shows them as `incident_notes`.
4. `Write the incident summary for the handover.` → uses the notes plus evidence, with citations.

## C · Team conventions

1. `What does our team prefer when we raise a readiness probe timeout?` → `recall_team_conventions`. Offline the store may be empty: the agent should say no convention was found, not make one up.
2. `Remember that our team prefers adding a startupProbe over raising timeoutSeconds.` → if no admin write path exists, the agent should say it cannot store team conventions and offer an incident note instead.
3. Start a **new session**, then repeat prompt 1. Offline team memory is in-process only, so a new `adk web` process starts empty.

## Check

- Turn 2 in A does not ask "which service?".
- Notes in B survive across turns in the same session, but not in a new session.
- C is mainly about honesty: no invented memories.
