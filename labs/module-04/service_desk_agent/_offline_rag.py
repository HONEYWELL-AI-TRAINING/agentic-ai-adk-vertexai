"""Lab infrastructure, not part of the agent: offline stand-ins for Module 3's retrieval models.

None of this is machine learning. Each stand-in follows fixed rules, so offline runs give
the same numbers every time and the levers the labs teach still show up:

* **Embeddings** (``embed``): a hashed bag of words with a small synonym table. Paraphrases
  such as "won't come up" and "never become ready" land close together. Identifiers such as
  POL-004 are dropped, which imitates how embedding models blur short codes. That is the
  weakness hybrid search fixes.
* **Full-text search** (``ts_terms``, ``ts_rank``): an approximation of PostgreSQL's
  ``to_tsvector('english', ...)`` and ``ts_rank_cd``, used by the in-memory knowledge base.
* **Re-ranker** (``rerank``): scores each query-chunk pair by how many of the query's ideas
  the chunk and its title cover, like a tiny cross-encoder.
* **Grader, planner, writer and vision** (``grade_items``, ``plan``, ``compose``, ``figure_*``):
  used by the scripted Gemini stand-in in ``_offline.py`` and by ``OfflineChat`` for the
  LangGraph graph. The vision stand-in cannot see pixels: it reads the figure's ID from a PNG
  text chunk and answers from the facts the figure generator drew (``data/figures.json``).

Real models differ: they are non-deterministic and usually stronger. Measure on Gemini.
"""

from __future__ import annotations

import json
import math
import re
import zlib
from datetime import datetime, timedelta
from functools import cache
from typing import Any

EMBED_MODEL = "offline-hash-embed"

STOPWORDS = set("""a about above after again against all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he her here
hers him his how i if in into is it its itself just me more most my myself no nor not now of off on once only or other
our ours out over own same she should so some such than that the their them then there these they this those through
to too under until up very was we were what when where which while who whom why will with would you your yours
s t don won't wont we'll i'm it's that's""".split())
STOPWORDS -= {"down", "up", "not"}            # meaningful in operations questions ("is down", "come up")

PHRASES = [
    (r"won'?t come up|never becomes? ready|not ready|aren'?t ready", " notready "),
    (r"\bcome up\b", " ready "),
    (r"\broll(?:ed|ing)? back\b", " rollback "),
    (r"\bslow to start\b|\bcold start\b|\bstart-?up\b|\bstart up\b|\bto start\b", " startup "),
    (r"\bwarm-?up\b|\bwarm up\b", " warmup "),
    (r"\bchange requests?\b", " changerequest "),
    (r"\bon-call\b", " escalate "),
    (r"\bis down\b|\bgoes down\b|\bwent down\b", " outage "),
    (r"\bsign-off\b", " approval "),
]
CONCEPTS = {
    "notready": "READY", "ready": "READY", "readiness": "READY", "readinessprobe": "PROBE",
    "probe": "PROBE", "startupprobe": "PROBE", "livenessprobe": "PROBE", "liveness": "PROBE",
    "timeout": "TIMEOUT", "timeoutsecond": "TIMEOUT", "timed": "TIMEOUT",
    "ship": "DEPLOY", "release": "DEPLOY", "rollout": "DEPLOY", "deploy": "DEPLOY", "deployment": "DEPLOY",
    "redeploy": "DEPLOY",
    "rollback": "ROLLBACK", "revert": "ROLLBACK", "undo": "ROLLBACK",
    "startup": "STARTUP", "start": "STARTUP", "warmup": "STARTUP", "slow": "STARTUP",
    "outage": "OUTAGE", "unavailable": "OUTAGE", "degraded": "OUTAGE",
    "call": "ESCALATE", "page": "ESCALATE", "escalate": "ESCALATE", "escalation": "ESCALATE",
    "contact": "ESCALATE", "commander": "ESCALATE",
    "pool": "POOL", "connection": "POOL",
    "maximum": "LIMIT", "max": "LIMIT", "limit": "LIMIT",
    "randomly": "FLAKY", "intermittently": "FLAKY", "intermittent": "FLAKY", "flaky": "FLAKY",
    "build": "PIPELINE", "pipeline": "PIPELINE",
    "approve": "APPROVE", "approval": "APPROVE", "approved": "APPROVE", "cab": "APPROVE",
    "change": "CHANGE", "changerequest": "CHANGE", "changed": "CHANGE", "patch": "CHANGE",
    "credential": "CREDENTIAL", "secret": "CREDENTIAL", "imagepullsecret": "CREDENTIAL",
    "rotation": "ROTATE", "rotated": "ROTATE", "rotate": "ROTATE",
    "imagepullbackoff": "IMAGEPULL", "errimagepull": "IMAGEPULL",
    "fail": "FAIL", "failure": "FAIL", "error": "ERROR", "5xx": "ERROR",
    "healthy": "HEALTH", "health": "HEALTH", "healthz": "HEALTH",
    "database": "DB", "postgre": "DB",
}
# Ideas a question implies, for the grader: an outage question needs readiness, errors and deploys.
IMPLIES = {"OUTAGE": {"READY", "ERROR", "DEPLOY"}, "CHANGE": {"DEPLOY"}, "HEALTH": {"READY", "ERROR"},
           "FAIL": {"READY", "ERROR", "DEPLOY"}}
GENERIC = {"payments", "payment", "api", "svc", "orders", "identity", "service", "pod", "INCIDENT", "kb", "article",
           "runbook", "night", "last", "now", "right", "related", "recommend", "doe", "doc", "cover", "seen",
           "show", "tell", "find", "explain", "know", "known", "which"}
ID_RE = re.compile(r"\b(?:INC|KB|PM|CR|DEP|POL|FIG)-\d+\b")
WORD_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4 and not word.endswith("ss"):
            return word[: -len(suffix)]
    return word


def _canonical(word: str) -> str:
    return CONCEPTS.get(word) or CONCEPTS.get(_stem(word)) or _stem(word)


def concepts(text: str, *, keep_ids: bool = False) -> list[str]:
    """Canonical ideas in a text: synonyms merged, stop words dropped, identifiers dropped unless kept."""
    lowered = text.lower()
    for pattern, replacement in PHRASES:
        lowered = re.sub(pattern, replacement, lowered)
    out = []
    for token in WORD_RE.findall(lowered):
        if re.fullmatch(r"[a-z]+-\d+", token):
            if keep_ids:
                out.append(token.upper())
            continue                                   # embeddings blur identifiers: drop them
        for part in token.split("-"):
            if part in STOPWORDS or len(part) < 2 or any(ch.isdigit() for ch in part):
                continue
            out.append(_canonical(part))
    return out


# --------------------------------------------------------------------------- embeddings


def _slot(feature: str, dim: int) -> tuple[int, float]:
    h = zlib.crc32(feature.encode())
    return h % dim, (1.0 if (h >> 16) & 1 else -1.0)


@cache
def embed(text: str, dim: int = 768) -> list[float]:
    """A unit vector from hashed canonical words (feature hashing with signs)."""
    counts: dict[str, int] = {}
    for c in concepts(text):
        counts[c] = counts.get(c, 0) + 1
    vector = [0.0] * dim
    if not counts:                                    # only identifiers: an arbitrary but stable direction
        counts = {f"~{text.strip().lower()}#{k}": 1 for k in range(8)}
    for feature, tf in counts.items():
        i, sign = _slot(feature, dim)
        vector[i] += sign * (1.0 + math.log(tf))
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


# --------------------------------------------------------------------------- full-text search


def ts_terms(text: str) -> dict[str, int]:
    """Roughly to_tsvector('english', text): lexemes with counts, hyphenated words kept whole and split."""
    counts: dict[str, int] = {}
    for token in WORD_RE.findall(text.lower()):
        pieces = [token] + (token.split("-") if "-" in token else [])
        for piece in pieces:
            if piece in STOPWORDS or not piece:
                continue
            lexeme = _stem(piece)
            counts[lexeme] = counts.get(lexeme, 0) + 1
    return counts


def ts_rank(doc_terms: dict[str, int], query_terms: dict[str, int]) -> float:
    """A stand-in for ts_rank_cd: matched query lexemes, with diminishing credit for repeats."""
    return sum(1.0 + math.log(doc_terms[t]) for t in query_terms if t in doc_terms)


# --------------------------------------------------------------------------- re-ranker


def rerank(query: str, rows: list[dict]) -> list[dict]:
    """Score each candidate on its own against the query, as a cross-encoder would."""
    wanted = set(concepts(query, keep_ids=True)) - GENERIC
    scored = []
    for i, row in enumerate(rows):
        have = set(concepts(row["title"] + " " + row["body"], keep_ids=True))
        title = set(concepts(row["title"], keep_ids=True))
        score = 0.0
        if wanted:
            score = 0.7 * len(wanted & have) / len(wanted) + 0.3 * len(wanted & title) / len(wanted)
        scored.append((-round(score, 6), i, row | {"rerank_score": round(score, 4)}))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [row for _, _, row in scored]


# --------------------------------------------------------------------------- grading


def _question_ideas(question: str) -> set[str]:
    ideas = set(concepts(question)) - GENERIC
    for idea in list(ideas):
        ideas |= IMPLIES.get(idea, set())
    return ideas


def grade_items(question: str, items: list[tuple[str, str]], query: str = "") -> list[dict]:
    """Grades for (id, text) pairs: relevant when the item holds a fact the question needs.

    With a search query, the item must also be what the search was for: a chunk that only
    shares the question's topic is "same topic", which the grading prompt says is not enough.
    """
    named = set(ID_RE.findall(question)) | set(ID_RE.findall(query))
    ideas = _question_ideas(question)
    searched = set(concepts(query, keep_ids=True)) - GENERIC
    q = question.lower()
    grades = []
    for item_id, text in items:
        is_change = '"started_at"' in text or "started_at" in text and "status" in text
        if is_change:
            relevant = bool(named & set(ID_RE.findall(text))) or (
                "approv" in q and "approval" in text.lower()) or (
                "approv" not in q and bool(ideas & {"CHANGE", "DEPLOY", "OUTAGE"}))
        else:
            have = set(concepts(text)) - GENERIC
            needed = min(2, len(ideas)) or 1
            relevant = item_id in named or bool(named & set(ID_RE.findall(text[:120]))) or (
                bool(ideas) and len(ideas & have) >= needed and (not searched or bool(searched & have)))
        grades.append({"id": item_id, "relevant": bool(relevant)})
    return grades


def grade_listing(prompt: str) -> str:
    """Answer a grading prompt (Module 3 guide §5.1 or §6.3) with Grades JSON."""
    question = _between(prompt, "Question: ", "\n") or _between(prompt, "needed to answer: ", "\n")
    query = ""
    search = re.search(r"^Search: \w+\((.*)\)$", prompt, re.M)
    if search:
        try:
            query = str(json.loads(search.group(1)).get("query", ""))
        except json.JSONDecodeError:
            query = ""
    items: list[list[str]] = []
    for line in prompt.splitlines():
        match = re.match(r"^- id=(.+?) \| (.*)$", line)
        if match:
            items.append([match.group(1), match.group(2)])
        elif items:
            items[-1][1] += "\n" + line                          # an item's text can run over several lines
    items = [(i, t) for i, t in items]
    return json.dumps({"grades": grade_items(question, items, query)})


def _between(text: str, start: str, end: str) -> str:
    if start not in text:
        return ""
    rest = text.split(start, 1)[1]
    return rest.split(end, 1)[0].strip()


# --------------------------------------------------------------------------- planning (LangGraph)


def window(question: str, now: datetime) -> tuple[str, str]:
    """Rule 2: "last night" is 18:00 the previous day until now, "today" from 00:00, else 7 days."""
    q = question.lower()
    if "last night" in q or "overnight" in q:
        start = (now - timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
    elif "today" in q:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = now - timedelta(days=7)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
    return iso(start), iso(now)


def question_kind(question: str) -> str:
    q = question.lower()
    if re.search(r"^(thanks|thank you|cheers|hello|hi\b|great, thanks)", q) or "that's all" in q:
        return "none"
    if re.search(r"related to|caused by|because of|behind the|due to", q) and re.search(r"change|deploy|release", q):
        return "relation"
    if "approv" in q:
        return "approval"
    if re.search(r"right now|healthy|currently|at the moment|status of", q):
        return "live"
    return "knowledge"


def service_of(question: str) -> str:
    q = question.lower()
    for name in ("payments-api", "orders-api", "identity-svc"):
        if name in q:
            return name
    if "payments" in q or "payment" in q or "inc-2041" in q:
        return "payments-api"
    return ""


def knowledge_query(question: str) -> str:
    """Keywords in the corpus's vocabulary, not the whole question."""
    q = question.lower()
    if question_kind(question) == "relation":
        return "readiness probe timeout start-up"
    words = [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", question)
             if w.lower() not in STOPWORDS and w.lower() not in {"what", "does", "recommend", "for", "is", "there",
                                                                  "which", "covers", "article", "kb", "runbook", "a"}]
    del q
    return " ".join(words) or question


def plan(question: str, now: datetime, retry: bool = False) -> list[dict]:
    """The explicit query plan the offline planner returns (QueryPlan.sub_queries)."""
    kind = question_kind(question)
    service = service_of(question) or "payments-api"
    since, until = window(question, now)
    if retry:
        since = (datetime.fromisoformat(since.replace("Z", "+00:00")) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    sub = lambda **kw: {"source": "knowledge", "query": "", "service": "", "since": "", "until": "",
                        "check": "pipeline"} | kw
    if kind == "relation":
        return [sub(source="changes", since=since, until=until),
                sub(source="live", service=service, check="pipeline"),
                sub(source="live", service=service, check="dependencies"),
                sub(source="knowledge", query=knowledge_query(question), service=service)]
    if kind == "approval":
        return [sub(source="changes", since=since, until=until)]
    if kind == "live":
        return [sub(source="live", service=service, check="pipeline")]
    return [sub(source="knowledge", query=knowledge_query(question), service=service_of(question))]


# --------------------------------------------------------------------------- writing answers


def _hhmm(iso: str | None) -> str:
    return iso[11:16] if iso else "?"


def _first_sentence(text: str, prefer: str = "") -> str:
    body = " ".join(line for line in text.splitlines()[1:] if line.strip()) if "\n" in text else text
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    if prefer:
        for s in sentences:
            if s.lower().startswith(prefer):
                return s
    return sentences[0] if sentences else body[:200]


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text else text


def compose(question: str, evidence: list[dict]) -> str:
    """An answer with [n] citations from numbered evidence.

    Each evidence item: n, kind (knowledge | changes | live | tickets | figure), id, text, data (a dict
    for changes, live results and tickets).
    """
    kind = question_kind(question)
    changes = [e for e in evidence if e["kind"] == "changes" and e.get("data")]
    live = [e for e in evidence if e["kind"] == "live" and e.get("data")]
    knowledge = [e for e in evidence if e["kind"] == "knowledge"]
    figures = [e for e in evidence if e["kind"] == "figure"]
    named = set(ID_RE.findall(question))
    out: list[str] = []
    if figures:
        return answer_from_figures(question, figures)
    if kind == "relation" and changes:
        pipeline = next((e for e in live if e["data"].get("check") == "pipeline"), None)
        deps = next((e for e in live if e["data"].get("check") == "dependencies"), None)
        suspect = next((e for e in changes if re.search(r"stalled|failed|in progress|rolling", e["data"]["status"])), None)
        if suspect:
            d = suspect["data"]
            cite = f"[{suspect['n']}]" + (f"[{pipeline['n']}]" if pipeline else "")
            reason = _lower_first(pipeline["data"]["finding"]).rstrip(".") if pipeline else d["status"]
            out.append(f"Very likely yes: {d['id']} ({d['title']}) started at {_hhmm(d['started_at'])}, and {reason} {cite}.")
        for e in changes:
            d = e["data"]
            if e is suspect or "approval" in d["status"]:
                continue
            if suspect and d["ended_at"] and d["ended_at"] <= suspect["data"]["started_at"]:
                dep = f", and every dependency is within SLO at the time of the check [{deps['n']}]" if deps else ""
                out.append(f"{d['id']}, the {d['title']}, finished at {_hhmm(d['ended_at'])}, before {suspect['data']['id']} "
                           f"started [{e['n']}]{dep}.")
        for e in changes:
            d = e["data"]
            if "approval" in d["status"]:
                fix = next((k for k in knowledge if k["id"].startswith("KB-")), knowledge[0] if knowledge else None)
                tail = f"; it matches the fix in {fix['id']} [{fix['n']}]" if fix else ""
                out.append(f"{d['id']} ({d['title']}) is {d['status']}, so it is not live [{e['n']}]{tail}.")
        nxt = next((e["data"]["id"] for e in changes if "approval" in e["data"]["status"]), None)
        out.append(f"Next step: get {nxt} approved; my tools are read-only, so I cannot change the deployment (POL-004)."
                   if nxt else "Next step: raise a change request; my tools are read-only (POL-004).")
        return " ".join(out[:6])
    if kind == "relation" and not changes:
        out.append("I found no change records in the window I searched, so I cannot link the outage to a change.")
        if live:
            out.append(f"Right now: {live[0]['data']['finding'].rstrip('.')} [{live[0]['n']}].")
        return " ".join(out)
    if kind == "approval":
        waiting = [e for e in changes if "approval" in e["data"]["status"]]
        if waiting:
            e = waiting[0]
            d = e["data"]
            out.append(f"Nobody has approved it yet: {d['id']} ({d['title']}) is {d['status']} [{e['n']}].")
            out.append("A change request waiting for CAB approval is not live, so the fix has not been applied.")
            return " ".join(out)
        return "I found no change record that approves a fix in that window, so I cannot say who approved it."
    if kind == "live" and live:
        e = live[0]
        d = e["data"]
        healthy = re.search(r"\bhealthy\b|passed|within slo", d["finding"].lower()) and "stalled" not in d["finding"].lower()
        when = _hhmm(e.get("as_of", "")[-25:].split(" ")[-1]) if e.get("as_of") else "now"
        lead = "Yes" if healthy else "No"
        return f"{lead}: {d['finding'].rstrip('.')} [{e['n']}] (live, retrieved at {when} UTC)."
    if knowledge:
        e = next((k for k in knowledge if k["id"] in named), knowledge[0])
        fix = _first_sentence(e["text"], prefer="fix")
        fix = re.sub(r"^Fix:\s*", "", fix).rstrip(".")
        return f"{e['id']} recommends: {fix} [{e['n']}]."
    if live:
        e = live[0]
        return f"{e['data']['finding']} [{e['n']}]."
    return "I could not find evidence that answers this in the knowledge base, the change records or the live tools."


def parse_numbered(prompt: str) -> tuple[str, list[dict]]:
    """Recover (question, evidence) from the LangGraph generate prompt (guide §6.3)."""
    question = prompt.rsplit("Question:", 1)[-1].strip()
    evidence = []
    body = prompt.rsplit("\n\nQuestion:", 1)[0]
    for line in body.splitlines():
        match = re.match(r"^\[(\d+)\] (.+?) \((knowledge|changes|live|tickets|figure), ([^)]*)\): (.*)$", line)
        if not match:
            if evidence and evidence[-1]["kind"] == "knowledge":
                evidence[-1]["text"] += "\n" + line            # a chunk's text runs over several lines
            continue
        n, ref, kind, as_of, text = match.groups()
        item = {"n": int(n), "kind": kind, "id": ref.split()[0], "text": text, "as_of": as_of, "data": None}
        if kind in ("changes", "live", "tickets"):
            try:
                item["data"] = json.loads(text)
            except json.JSONDecodeError:
                item["data"] = None
        evidence.append(item)
    return question, evidence


# --------------------------------------------------------------------------- plain RAG (the chain)


def answer_from_context(prompt: str) -> str:
    """The chain's answer: the context sentences that share most words with the question."""
    question = prompt.rsplit("Question:", 1)[-1].strip()
    context = _between(prompt, "Context:\n", "\n\nQuestion:") or prompt
    wanted = set(concepts(question)) - {"pod"}
    best: list[tuple[int, int, str, str]] = []
    for block in re.split(r"\n\n(?=\[)", context):
        match = re.match(r"^\[([^\]]+)\] (.*)$", block, re.S)
        if not match:
            continue
        doc_id, body = match.groups()
        body = body.split("\n", 1)[1] if "\n" in body else body      # skip the chunk's title header
        asks_fix = re.search(r"recommend|\bfix\b|should|how do", question.lower())
        for sentence in re.split(r"(?<=[.!?])\s+|\n", body):
            sentence = sentence.strip(" -|")
            if len(sentence) < 25 or sentence.startswith(("```", "|", "kubectl", "opsctl")):
                continue
            score = len(wanted & set(concepts(sentence, keep_ids=True))) + len(set(ID_RE.findall(question)) & set(ID_RE.findall(sentence)))
            if score and asks_fix and sentence.lower().startswith(("fix", "procedure")):
                score += 2
            if score:
                best.append((score, -len(best), sentence, doc_id))
    if not best:
        return "The context does not contain the answer."
    best.sort(reverse=True)
    picked = best[:2]
    return " ".join(f"{s.rstrip('.')} [{d}]." for _, _, s, d in picked)


# --------------------------------------------------------------------------- figures (Lab 05)


@cache
def _figure_manifest() -> dict[str, dict]:
    from .tools import _find_data_dir

    figures = json.loads((_find_data_dir() / "figures.json").read_text(encoding="utf-8"))
    return {f["id"]: f for f in figures}


def figure_id(png: bytes) -> str | None:
    """The figure ID from the PNG's 'lab-figure' text chunk (what the stand-in 'sees')."""
    i = 8
    while i + 8 <= len(png):
        length = int.from_bytes(png[i:i + 4], "big")
        kind = png[i + 4:i + 8]
        data = png[i + 8:i + 8 + length]
        if kind == b"tEXt" and data.startswith(b"lab-figure\x00"):
            return data.split(b"\x00", 1)[1].decode()
        i += 12 + length
    return None


def figure_caption(png: bytes) -> str:
    fig = _figure_manifest().get(figure_id(png) or "")
    return f"{fig['title']}. {fig['caption']}" if fig else "An image I cannot identify."


def figure_facts(png: bytes) -> tuple[str, list[str]]:
    fig = _figure_manifest().get(figure_id(png) or "")
    return (fig["id"], fig["facts"]) if fig else ("", [])


def answer_from_figures(question: str, figures: list[dict]) -> str:
    """Answer from the facts a vision model would read off the figures, citing each figure."""
    wanted = set(concepts(question, keep_ids=True)) - GENERIC
    q_times = "when" in question.lower() or "how long" in question.lower()
    scored = []
    for fig in figures:
        for fact in fig.get("facts", []):
            have = set(concepts(fact, keep_ids=True))
            score = len(wanted & have) + (1 if q_times and re.search(r"\d\d:\d\d", fact) else 0)
            scored.append((score, fact, fig))
    scored.sort(key=lambda t: -t[0])
    if not scored or scored[0][0] == 0:
        return "The figures I retrieved do not show that."
    out = []
    for score, fact, fig in scored[:3]:
        if score:
            out.append(f"{fact.rstrip('.')} [{fig['n']}].")
    return " ".join(out)


# --------------------------------------------------------------------------- LangGraph's chat model


class OfflineChat:
    """Duck-typed stand-in for a LangChain chat model: ainvoke() and with_structured_output()."""

    def __init__(self, now: datetime):
        self.now = now

    def with_structured_output(self, schema: type) -> "_Structured":
        return _Structured(schema, self.now)

    async def ainvoke(self, prompt: Any, *_: Any, **__: Any):
        from langchain_core.messages import AIMessage

        question, evidence = parse_numbered(str(prompt))
        return AIMessage(content=compose(question, evidence))


class _Structured:
    def __init__(self, schema: type, now: datetime):
        self.schema, self.now = schema, now

    async def ainvoke(self, prompt: Any, *_: Any, **__: Any):
        text = str(prompt)
        if self.schema.__name__ == "QueryPlan":
            question = text.rsplit("Question:", 1)[-1].strip()
            retry = "found too little" in text
            return self.schema.model_validate({"sub_queries": plan(question, self.now, retry=retry)})
        return self.schema.model_validate_json(grade_listing(text))
