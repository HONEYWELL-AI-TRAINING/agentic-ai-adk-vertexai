"""Lab 01: the service-desk inbox as ADK workflows (Module 9 guide §4.1).

The nodes here are small and mostly plain code. One is an agent (``reply_drafter``): a model is one node among
code nodes, which is the point of choosing a *workflow* over an autonomous agent when the steps are known.

Builders at the bottom assemble the three shapes the lab compares: ``build_sequential``, ``build_parallel``
and ``build_router``.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from google.adk import Context, Event, Workflow
from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode
from google.genai import types

from . import tools
from .settings import latency_scale, load, model_for

# Simulated round-trip time of each evidence source, in seconds. The ratio is what matters.
LATENCY = {"diagnostics": 0.6, "changes": 0.5, "history": 0.4, "kb": 0.3}


def text_of(node_input: Any) -> str:
    """The text of a workflow input: a user message, a string, or a dict."""
    if isinstance(node_input, types.Content):
        return " ".join(p.text or "" for p in node_input.parts or [])
    if isinstance(node_input, str):
        return node_input
    return json.dumps(node_input, default=str)


# --------------------------------------------------------------------------- Part 1: intake and classify


def intake(ctx: Context, node_input: Any) -> dict:
    """Load the ticket named in the message (an ID from data/inbox.json), or treat the text as a new ticket."""
    text = text_of(node_input).strip()
    match = re.search(r"INC-\d{4}", text)
    inbox = {t["id"]: t for t in load("inbox.json")}
    ticket = inbox.get(match.group(0)) if match else None
    ticket = ticket or {"id": "INC-0000", "reporter": "unknown", "service": None, "text": text}
    ctx.state["ticket"] = ticket
    return ticket


SECURITY_WORDS = ("phishing", "password", "credential", "clicked the link", "suspicious", "malware", "breach")
ACCESS_WORDS = ("give me access", "access to", "permission", "grant")
URGENT_WORDS = ("urgent", "customers cannot", "cannot pay", "stuck", "503", "fail", "down", "outage")


def classify(ctx: Context, node_input: dict) -> dict:
    """The reference classifier: rules, in code. Returns the ticket plus a ``triage`` dict (the ``Triage`` contract).

    Order matters: security first (a phishing report that mentions a password is not a password reset),
    then access requests, then anything about a tier-0 or tier-1 service that is failing, then self-service.
    """
    text = node_input["text"].lower()
    service = node_input.get("service")
    tier = load("services.json").get(service or "", {}).get("tier")
    if any(w in text for w in SECURITY_WORDS):
        triage = {"category": "security", "severity": "P2", "service": service, "reason": "credential or phishing wording"}
    elif any(w in text for w in ACCESS_WORDS):
        triage = {"category": "access", "severity": "P4", "service": service, "reason": "asks for access to a system"}
    elif tier in ("tier-0", "tier-1") and any(w in text for w in URGENT_WORDS):
        urgent = any(w in text for w in ("urgent", "customers cannot", "cannot pay"))
        triage = {"category": "incident", "severity": "P1" if urgent else "P2", "service": service,
                  "reason": f"{tier} service failing" + (" with customer impact" if urgent else "")}
    else:
        triage = {"category": "self_service", "severity": "P4", "service": service, "reason": "no failing tier-0/1 service"}
    ctx.state["triage"] = triage
    return {**node_input, "triage": triage}


def route(ctx: Context, node_input: dict) -> Event:
    """Route by category: the emitted route picks the outgoing edge (guide §4.1)."""
    return Event(route=node_input["triage"]["category"], output=node_input)


# --------------------------------------------------------------------------- Part 2: evidence sources


async def _source(ctx: Context, name: str, call) -> dict:
    await asyncio.sleep(LATENCY[name] * latency_scale())
    result = call()
    ctx.state[f"evidence:{name}"] = result
    return {"source": name, "ok": "error_message" not in result}


async def read_diagnostics(ctx: Context, node_input: Any) -> dict:
    return await _source(ctx, "diagnostics", lambda: tools.get_diagnostics(ctx.state["ticket"]["service"] or ""))


async def read_changes(ctx: Context, node_input: Any) -> dict:
    return await _source(ctx, "changes", lambda: tools.search_changes(ctx.state["ticket"]["service"] or ""))


async def read_history(ctx: Context, node_input: Any) -> dict:
    return await _source(ctx, "history", lambda: tools.search_tickets(ctx.state["ticket"]["service"] or ""))


async def read_kb(ctx: Context, node_input: Any) -> dict:
    return await _source(ctx, "kb", lambda: tools.search_kb(ctx.state["ticket"]["text"]))


def brief(ctx: Context, node_input: Any) -> dict:
    """Merge whatever the sources wrote into one incident brief, with the IDs it rests on."""
    diag = ctx.state.get("evidence:diagnostics", {})
    changes = [c for c in ctx.state.get("evidence:changes", {}).get("changes", []) if c["window"] in ("open", "pending")]
    open_tickets = [t for t in ctx.state.get("evidence:history", {}).get("tickets", []) if t["status"] == "open"]
    kb = ctx.state.get("evidence:kb", {}).get("articles", [])[:1]
    ids = [i for i in [diag.get("deployment"), *[c["id"] for c in changes], *[t["id"] for t in open_tickets],
                       *[a["id"] for a in kb]] if i]
    ticket = ctx.state["ticket"]
    return {"ticket": ticket["id"], "service": ticket["service"],
            "finding": diag.get("pipeline", "no diagnostics"), "evidence": list(dict.fromkeys(ids)),
            "sources_ok": [s for s in LATENCY if f"evidence:{s}" in ctx.state]}


# --------------------------------------------------------------------------- Part 3: the four routes


def kb_lookup(ctx: Context, node_input: dict) -> str:
    """Self-service: find the article and hand the drafter a plain-text brief."""
    ticket = ctx.state["ticket"]
    hits = tools.search_kb(ticket["text"])["articles"][:1]
    ctx.state["kb_ids"] = [h["id"] for h in hits]
    if not hits:
        return f"Ticket {ticket['id']}: {ticket['text']}\nNo matching article."
    hit = hits[0]
    return f"Ticket {ticket['id']}: {ticket['text']}\n{hit['id']} ({hit['title']}): {hit['fix']}"


REPLY_INSTRUCTION = """You are the first-response drafter for the service desk. Write a short, friendly reply to the person.
Use ONLY the article in the brief: quote its fix in plain words and cite its KB- ID in brackets once.
If the brief says there is no matching article, say an engineer will pick it up. Do not promise a time. Under 80 words."""


def make_reply_drafter() -> LlmAgent:
    return LlmAgent(name="reply_drafter", model=model_for("DRAFTER"), instruction=REPLY_INSTRUCTION,
                    description="Drafts the first reply to a self-service ticket from one knowledge article.")


def check_citations(ctx: Context, node_input: Any) -> dict:
    """Code, not a model, checks what is objective: every KB- ID in the reply must be one we looked up."""
    reply = text_of(node_input).strip()
    cited = set(re.findall(r"KB-\d{4}", reply))
    allowed = set(ctx.state.get("kb_ids", []))
    unsupported = sorted(cited - allowed)
    action = "send_reply" if not unsupported and (cited or not allowed) else "human_review"
    return {"ticket": ctx.state["ticket"]["id"], "action": action, "reply": reply, "unsupported_ids": unsupported}


def security_handoff(ctx: Context, node_input: dict) -> dict:
    """Security: a hand-off record to the security queue. Automation does nothing else (no resets, no blocks)."""
    t = node_input["triage"]
    return {"ticket": node_input["id"], "action": "handoff_security_queue", "priority": t["severity"],
            "note": "User may have entered credentials: security triages within 15 minutes (KB-0302).",
            "automated_actions": []}


def access_queue(ctx: Context, node_input: dict) -> dict:
    """Access: route to the owning team's approval queue. Access is granted by the owner, not by automation (KB-0303)."""
    service = node_input.get("service") or ""
    owner = load("services.json").get(service, {}).get("owner_team", "service desk")
    return {"ticket": node_input["id"], "action": "route_access_request", "approver": owner, "automated_actions": []}


def incident_next_step(ctx: Context, node_input: dict) -> dict:
    """Incident: open the incident room with the brief. (Lab 02 puts a supervised team behind this step.)"""
    triage = ctx.state.get("triage", {})
    return {"ticket": node_input["ticket"], "action": "open_incident_room", "service": node_input["service"],
            "brief": node_input["finding"], "evidence": node_input["evidence"], "severity": triage.get("severity")}


def finish(ctx: Context, node_input: dict) -> dict:
    """Every route ends here with one uniform outcome line."""
    return {"ticket": node_input.get("ticket"), "action": node_input.get("action"),
            "automated_actions": node_input.get("automated_actions", []),
            "needs_human": node_input.get("action") != "send_reply"}


# --------------------------------------------------------------------------- the three shapes


def build_sequential() -> Workflow:
    """Sequential: gather the four sources one after another."""
    return Workflow(name="inbox_sequential", edges=[
        ("START", intake, read_diagnostics, read_changes, read_history, read_kb, brief)])


def build_parallel() -> Workflow:
    """Parallel: fan out to the four sources, join, then brief. Total time is the slowest source, not the sum."""
    join = JoinNode(name="gather")
    return Workflow(name="inbox_parallel", edges=[
        ("START", intake, (read_diagnostics, read_changes, read_history, read_kb), join, brief)])


def build_router(drafter: LlmAgent | None = None) -> Workflow:
    """Routing: classify, then one of four routes. Incident work fans out; self-service uses a model for one step."""
    join = JoinNode(name="gather")
    drafter = drafter or make_reply_drafter()
    return Workflow(name="inbox_router", edges=[
        ("START", intake, classify, route),
        (route, {
            "incident": (read_diagnostics, read_changes, read_history, read_kb),
            "self_service": kb_lookup,
            "security": security_handoff,
            "access": access_queue,
        }),
        ((read_diagnostics, read_changes, read_history, read_kb), join, brief, incident_next_step, finish),
        (kb_lookup, drafter, check_citations, finish),
        (security_handoff, finish),
        (access_queue, finish),
    ])


def inbox_ids() -> list[str]:
    """The IDs of the five tickets in data/inbox.json."""
    return [t["id"] for t in load("inbox.json")]
