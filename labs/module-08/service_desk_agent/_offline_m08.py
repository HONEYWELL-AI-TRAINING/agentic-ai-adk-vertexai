"""Lab infrastructure: the offline stand-in's Module 8 behaviour (see ``_offline.py``).

Two new situations, both recognised from the model request alone:

* **A router.** The request offers tools named ``change_risk``, ``diagnostics`` or ``knowledge``
  (specialists exposed to a parent). The stand-in routes by reading each specialist's
  *description*: it counts the question's content words that appear in the description's positive
  part and subtracts twice the ones that appear after "not for". It routes a compound question one part
  at a time (split at "and", "then", commas and colons), and for each part calls every specialist that
  scores at least 1 and at least 60 % of the best score, up to the delegation cap in the instruction
  ("at most two specialists"). Words are compared after stemming and cutting to four letters. So descriptions, and especially the "not for" clause,
  change its routing the way they change a real model's. It asks one clarifying question when no
  service can be found and the instruction says to, and declines changes when the instruction says
  the tools are read-only.
* **A specialist.** The request offers ``set_model_response`` (ADK's structured-output tool) and the
  instruction names a role. It calls its own tools in a fixed order for that role, then fills the
  ``Finding`` from what they returned: only IDs that came back from a tool are cited.

Everything is deterministic and none of it is a language model. Real Gemini runs are stronger and
less predictable: measure yours (guide §6). The function returns ``None`` for any request that is not
a Module 8 case, and the earlier modules' rules decide (that is how the single generalist runs).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from . import _offline_mcp

SPECIALISTS = ("change_risk", "diagnostics", "knowledge")
ROLES = {"change-risk specialist": "change_risk", "diagnostics specialist": "diagnostics",
         "knowledge specialist": "knowledge"}
SERVICES = ("payments-api", "orders-api", "identity-svc")
ID_RE = re.compile(r"\b(?:INC|KB|DEP|POL|CR)-\d{4}\b")
ACTION_RE = re.compile(r"\b(restart|roll ?back|redeploy|scale|delete)\b", re.I)
NOT_FOR = re.compile(r"\bnot (?:for|to be used for|used for)\b(.*?)(?:\.\s|\.$|$)", re.S)
STOP = {"the", "and", "for", "that", "this", "with", "from", "have", "has", "are", "was", "were", "what", "why",
        "how", "does", "did", "can", "could", "should", "would", "will", "there", "their", "them", "than",
        "then", "into", "about", "after", "again", "before", "any", "all", "our", "you", "your", "not",
        "its", "which", "when", "where", "who", "was", "been", "being", "now", "still", "just", "payments", "orders", "identity", "api", "svc", "service", "services", "use", "used",
        "returns", "return", "question", "questions", "finding", "evidence", "ids", "id", "ask", "asks",
        "engineer", "engineers", "say", "says", "tell", "get", "got", "let", "make", "need", "want", "please"}
MIN_SCORE, SHARE, PENALTY = 1, 0.6, 2


# --------------------------------------------------------------------------- reading the request

def _stem(word: str) -> str:
    for suffix in ("ing", "ers", "er", "ed", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


ID_PREFIX = re.compile(r"\b(dep|inc|kb|cr|pol)-\d{4}\b")
ID_WORDS = {"dep", "inc", "kb", "cr", "pol"}


def words(text: str) -> set[str]:
    """Content words of ``text``: lower-cased, stemmed and cut to four letters, so "readiness" matches "ready".

    An ID such as DEP-8812 counts as the word "dep": a description that says "DEP-, CR- and INC- IDs" matches
    questions that carry those IDs. Service names are dropped, and "roll back" is one word.
    """
    text = ID_PREFIX.sub(lambda m: m.group(1), text.lower().replace("roll back", "rollback"))
    return {_stem(w)[:4] for w in re.findall(r"[a-z]+", text) if (len(w) >= 3 or w in ID_WORDS) and w not in STOP}


def split_description(description: str) -> tuple[str, str]:
    """(what the description claims, what it says it is *not* for)."""
    text = " ".join(description.lower().split())
    match = NOT_FOR.search(text)
    if not match:
        return text, ""
    return text[: match.start()] + " " + text[match.end():], match.group(1)


def _instruction(turn) -> str:
    return " ".join(_offline_mcp._instruction(turn).lower().split())


def _data(name: str) -> Any:
    from .tools import _load

    return _load(name)


def service_for(task: str) -> str | None:
    """The catalogue service a question is about, from its name, a DEP- ID or an INC- ID."""
    lowered = task.lower()
    for name in SERVICES:
        if name in lowered:
            return name
    for dep in re.findall(r"DEP-\d{4}", task):
        for name, entry in _data("services.json").items():
            if entry.get("latest_deployment") == dep:
                return name
        for ticket in _data("tickets.json"):
            if ticket.get("deployment") == dep:
                return ticket["service"]
    for cr in re.findall(r"CR-\d{4}", task):
        for record in _data("change_records.json"):
            if record["id"] == cr:
                return record["service"]
    for inc in re.findall(r"INC-\d{4}", task):
        for ticket in _data("tickets.json"):
            if ticket["id"] == inc:
                return ticket["service"]
    if re.search(r"\bpayments?\b", lowered):
        return "payments-api"
    return None


def _clock(turn) -> datetime:
    stamp = turn.now or "2026-11-28T07:40"
    return datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)


def _task(turn) -> tuple[str, str | None]:
    """The question (and service, if given) from a specialist's typed request, or the raw text."""
    try:
        payload = json.loads(turn.task)
        return str(payload.get("question", turn.task)), payload.get("service")
    except (ValueError, AttributeError):
        return turn.task, None


def _called(turn, name: str) -> list[tuple[dict, dict]]:
    return [(args, resp) for (n, args), (_, resp) in zip(turn.calls, turn.responses) if n == name]


def _ids(*values: Any) -> list[str]:
    seen: list[str] = []
    for value in values:
        for found in ID_RE.findall(json.dumps(value, default=str)):
            if found not in seen:
                seen.append(found)
    return seen


# --------------------------------------------------------------------------- the router

def _delegation_cap(instruction: str) -> int:
    match = re.search(r"at most (\w+) specialist", instruction)
    return {"one": 1, "two": 2, "three": 3, "1": 1, "2": 2, "3": 3}.get(match.group(1), 2) if match else 3


def clauses(task: str) -> list[str]:
    """A compound question is routed one part at a time: "why is it failing, and how was it fixed?" is two asks."""
    parts = [c for c in re.split(r"\b(?:and|then|also)\b|[,;:]", task) if words(c)]
    return parts or [task]


def route_scores(task: str, descriptions: dict[str, str]) -> dict[str, float]:
    """Score each specialist on one clause: its words in the description's claim, minus twice its words in the
    "not for" clause. A boundary word costs more than a claim word earns, so the "not for" clause can veto."""
    question = words(task)
    scores = {}
    for name, description in descriptions.items():
        claim, boundary = split_description(description)
        scores[name] = len(question & words(claim)) - PENALTY * len(question & words(boundary))
    return scores


def chosen(task: str, descriptions: dict[str, str], cap: int) -> list[str]:
    """Specialists for a question, in the order its parts mention them, at most ``cap``."""
    picked: list[str] = []
    for part in clauses(task):
        scores = route_scores(part, descriptions)
        best = max(scores.values(), default=0)
        if best < MIN_SCORE:
            continue
        picked += [n for n, s in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
                   if s >= MIN_SCORE and s >= SHARE * best and n not in picked]
    return picked[:cap]


def _router(turn) -> tuple[str, dict] | str:
    instruction, task = _instruction(turn), turn.task
    offered = {n: d for n, d in turn.tools.items() if n in SPECIALISTS}
    done = {n for n, _ in turn.calls}
    plan = chosen(task, offered, _delegation_cap(instruction))
    if not turn.calls:
        lowered = task.lower()
        if ACTION_RE.search(lowered) and not lowered.startswith(("why", "is ", "has ", "how", "can ", "did ")):
            if "read-only" in instruction and "decline" in instruction:
                return ("I can't do that: my tools are read-only, so I can check status but not restart, roll "
                        "back or scale services (POL-004). Raise a change request, or ask me why the service "
                        "is failing.")
        # Live state and change records belong to a service; a documentation question does not need one.
        needs_service = not plan or any(name != "knowledge" for name in plan)
        if service_for(task) is None and needs_service and "clarifying question" in instruction:
            return "Which service is this about: payments-api, orders-api or identity-svc?"
    service = service_for(task)
    for name in plan:
        if name not in done:
            props, _ = _offline_mcp._params(_offline_mcp._declarations(turn)[name])
            ask = "question" if "question" in props else next(iter(props), "question")   # AgentTool names it "request"
            args = {ask: task} | ({"service": service} if service and "service" in props else {})
            return name, {k: v for k, v in args.items() if k in props}
    return _compose_router(turn, plan)


def _compose_router(turn, plan: list[str]) -> str:
    findings = [resp if "answer" in resp else {"answer": resp.get("result", "")}      # a remote (A2A) result is text
                for (name, _), (_, resp) in zip(turn.calls, turn.responses) if name in SPECIALISTS]
    if not findings:
        return ("I could not match this to a specialist. Tell me whether it is about a change, a failing "
                "deployment or a known fix?")
    parts, evidence = [], []
    for finding in findings:
        parts.append(" ".join(str(finding.get("answer", "")).split()))
        evidence += [e for e in finding.get("evidence", []) if e not in evidence]
    gaps = [g for f in findings for g in f.get("could_not_check", [])]
    next_step = ("Next step: a rollback is a change, so raise a change request (POL-004)."
                 if re.search(r"roll ?back|safe", turn.task, re.I)
                 else "Next step: follow the steps above; my tools are read-only (POL-004).")
    cited = " ".join(f"({', '.join(evidence)})" for _ in [0] if evidence)
    tail = f" Could not check: {'; '.join(gaps)}." if gaps else ""
    return " ".join(p for p in [*parts, cited, next_step + tail] if p)


# --------------------------------------------------------------------------- the specialists

def _role(turn) -> str | None:
    instruction = _instruction(turn)
    return next((role for phrase, role in ROLES.items() if phrase in instruction), None)


def _finish(turn, answer: str, evidence: list[str], confidence: str, gaps: list[str]) -> tuple[str, dict]:
    return "set_model_response", {"answer": answer, "evidence": evidence[:8], "confidence": confidence,
                                  "could_not_check": gaps}


def _errors(turn) -> list[str]:
    return [f"{name}: {str(resp.get('error_message', 'error'))[:80]}" for (name, _), (_, resp) in
            zip(turn.calls, turn.responses) if resp.get("status") == "error"]


def _change_risk(turn):
    question, given = _task(turn)
    service = given or service_for(question)
    now = _clock(turn)
    plan = [("search_changes", {"since": (now - timedelta(days=7)).isoformat(timespec="minutes"),
                               "until": now.isoformat(timespec="minutes")})]
    if service and "search_tickets" in turn.tools:
        plan.append(("search_tickets", {"service": service}))
    for call in plan:
        if call not in turn.calls and call[0] in turn.tools:
            return call
    changes = next((r.get("changes", []) for _, r in _called(turn, "search_changes")), [])
    tickets = next((r.get("tickets", []) for _, r in _called(turn, "search_tickets")), [])
    mine = [c for c in changes if c["service"] == service] if service else changes
    others = [c for c in changes if c not in mine]
    asked = set(ID_RE.findall(question))
    live = [c for c in mine if "waiting" not in c["status"] and c["status"] != "cancelled"]
    pending = [c for c in mine if "waiting" in c["status"]]
    sentences = []
    if mine:
        focus = [c for c in mine if c["id"] in asked] or live[-1:]
        for c in focus:
            sentences.append(f"{c['id']} ({c['title'].split(' (')[0]}) is {c['status']}.")
        for c in pending:
            sentences.append(f"{c['id']} is {c['status']}, so it is not live.")
    else:
        sentences.append(f"No change record for {service or 'that service'} in the last 7 days.")
    if others and service:
        dep = others[-1]
        sentences.append(f"{dep['id']} ({dep['service']}) is a recent change to a dependency.")
    if tickets:
        t = tickets[0]
        sentences.append(f"{t['id']} is the {t['status']} {t['priority']} ticket.")
    if re.search(r"roll ?back", question, re.I):
        sentences.append("A rollback is itself a change and needs a change request (POL-004).")
    evidence = _ids([c["id"] for c in mine[-3:]], [c["id"] for c in others[-1:]], [t["id"] for t in tickets[:1]],
                    "POL-004" if re.search(r"roll ?back", question, re.I) else "")
    gaps = _errors(turn)
    return _finish(turn, " ".join(sentences[:3]), evidence, "high" if mine and not gaps else "low", gaps)


def _diagnostics(turn):
    question, given = _task(turn)
    service = given or service_for(question) or SERVICES[0]
    lowered = question.lower()
    plan: list[tuple[str, dict]] = []
    if re.search(r"before|history|similar|seen|again|recurr|every", lowered) and "search_tickets" in turn.tools:
        plan.append(("search_tickets", {"service": service}))
    checks = [c for c in ("pipeline", "config", "dependencies") if c[:6] in lowered] or ["pipeline"]
    plan += [("run_diagnostic", {"service": service, "check": c}) for c in checks[:2]]
    if re.search(r"\blogs?\b|pods?\b|probe|ready|crash|restart", lowered) and "fetch_pod_logs" in turn.tools:
        info = next((r for _, r in _called(turn, "run_diagnostic")), None)
        dep = re.search(r"DEP-\d{4}", question) or re.search(r"DEP-\d{4}", json.dumps(info or {}))
        if dep or not plan[:-1]:
            plan.append(("fetch_pod_logs", {"deployment": dep.group(0) if dep else "DEP-8812"}))
    for call in plan:
        if call not in turn.calls and call[0] in turn.tools:
            return call
    findings = [r for _, r in _called(turn, "run_diagnostic") if r.get("status") == "success"]
    logs = next((r for _, r in _called(turn, "fetch_pod_logs") if r.get("status") == "success"), None)
    tickets = next((r.get("tickets", []) for _, r in _called(turn, "search_tickets")), [])
    sentences = [f"{f['check'].capitalize()} check on {f['deployment']}: {f['finding']}" for f in findings[:2]]
    if logs:
        hits = [ln.strip() for ln in logs["lines"] if re.search(r"probe failed|startup complete|OOM|exceeded", ln, re.I)]
        if hits:
            sentences.append("Pod logs: " + "; ".join(re.sub(r"^.*?\b(WARN|ERROR|INFO)\s+", "", h)[:80] for h in hits[:2]) + ".")
    if tickets:
        sentences.append(f"{tickets[0]['id']} ({tickets[0]['status']}) records the same pattern.")
    gaps = _errors(turn)
    evidence = _ids([f["deployment"] for f in findings], [t["id"] for t in tickets[:2]],
                    logs and logs.get("deployment"))
    return _finish(turn, " ".join(sentences[:3]) or "No diagnostic returned a finding.", evidence,
                   "high" if findings and not gaps else "low", gaps)


KEYWORD_STOP = STOP | {"runbook", "runbooks", "article", "articles", "known", "documented", "anywhere", "there",
                       "which", "covers", "cover", "fix", "fixes", "fixed", "pattern", "had", "this", "what", "has", "before", "kind",
                       "last", "week", "last", "one", "same", "give", "documentation", "doc", "docs"}


def keywords(question: str) -> str:
    """A few words in the knowledge base's vocabulary, in the order asked: service names and IDs are left out."""
    text = ID_RE.sub(" ", question.lower())
    found = [w for w in re.findall(r"[a-z][a-z-]{2,}", text)
             if w not in KEYWORD_STOP and w not in SERVICES and w not in {"payments-api", "orders-api", "identity-svc"}]
    return " ".join(dict.fromkeys(found)) or question


def _knowledge(turn):
    question, given = _task(turn)
    service = given or service_for(question)
    query = keywords(question)
    named = service if service and service in question.lower() else None       # filter only when the service was named
    plan: list[tuple[str, dict]] = [("search_knowledge", {"query": query} | ({"service": named} if named else {}))]
    if "runbook" in question.lower() and service and "search_runbook" in turn.tools:
        plan.append(("search_runbook", {"service": service, "query": query}))
    for call in plan:
        if call not in turn.calls and call[0] in turn.tools:
            return call
    chunks = next((r.get("chunks", []) for _, r in _called(turn, "search_knowledge")), [])
    sections = next((r.get("sections", []) for _, r in _called(turn, "search_runbook")), [])
    top = [c for c in chunks if c["id"].startswith("KB-")][:1] or chunks[:1]
    sentences = []
    for c in top:
        body = " ".join(c["text"].split())
        fix = re.search(r"(?:Fix|Procedure|Resolution)[:.]?\s*(.{20,200}?[.!])(?:\s|$)", body)
        sentences.append(f"{c['id']} ({c['title']}): {(fix.group(1) if fix else body[:160]).strip()}")
    if sections:
        sentences.append(f"Runbook section \"{sections[0]['heading']}\" applies.")
    gaps = _errors(turn) + ([] if top or sections else ["no knowledge article matched"])
    return _finish(turn, " ".join(sentences[:3]) or "No article or runbook section matched.",
                   _ids([c["id"] for c in top]), "high" if top else "low", gaps)


def _specialist(turn):
    role = _role(turn)
    return {"change_risk": _change_risk, "diagnostics": _diagnostics, "knowledge": _knowledge}.get(role, lambda t: None)(turn)


# --------------------------------------------------------------------------- entry point

def decide(turn) -> tuple[str, dict] | str | None:
    """A Module 8 decision, or None to let the earlier modules' rules decide."""
    if "set_model_response" in turn.tools:
        return _specialist(turn)
    if any(name in turn.tools for name in SPECIALISTS) and "Self-check failed:" not in turn.task:
        return _router(turn)
    return None
