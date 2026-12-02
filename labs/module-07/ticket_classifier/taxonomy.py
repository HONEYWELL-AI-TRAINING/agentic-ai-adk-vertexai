"""The house taxonomy, the two prompts and the one function that builds a ticket's prompt (guide §3.3, §4.5)."""

from __future__ import annotations

import json
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent
DATA = MODULE_DIR / "data"
OUTPUTS = MODULE_DIR / "outputs"

_TAX = json.loads((DATA / "taxonomy.json").read_text())
VERSION: str = _TAX["version"]
CATEGORIES: list[dict] = _TAX["categories"]
CODES: list[str] = [c["code"] for c in CATEGORIES]
RULES: list[dict] = _TAX["house_rules"]
RARE: list[str] = [c["code"] for c in CATEGORIES if c["frequency"] == "R"]


def domain(code: str) -> str:
    """``deploy.rollout_stuck`` -> ``deploy``: what a general model already knows."""
    return code.split(".")[0]


DOMAINS: list[str] = sorted({domain(c) for c in CODES})


def _prompted_system() -> str:
    lines = [f"You triage incident tickets for the service desk. Reply with exactly one category code from taxonomy {VERSION}.",
             "", "Categories (code: definition. Example title):"]
    lines += [f"- {c['code']}: {c['definition']}. Example: {c['example']}" for c in CATEGORIES]
    lines += ["", "House rules, which override the wording of a ticket:"]
    lines += [f"{r['id']}. {r['rule']}" for r in RULES]
    return "\n".join(lines)


SYSTEM_PROMPTED: str = _prompted_system()        # what you would ship today: every definition, rule and example
SYSTEM_TUNED: str = (f"You triage incident tickets for the service desk. "
                     f"Reply with one category code from taxonomy {VERSION} and nothing else.")


def ticket_prompt(t: dict) -> str:
    """The user turn, for training AND serving. Only fields known when the ticket is created (guide §4.4).

    ``resolution``, ``priority`` after triage and the label are never included.
    """
    return f"Service: {t['service']}\nTitle: {t['title']}\nDescription: {t['description']}"


def estimate_tokens(text: str) -> int:
    """About four characters a token. An estimate: the API's usage counts are what the bill uses."""
    return max(1, round(len(text) / 4))
