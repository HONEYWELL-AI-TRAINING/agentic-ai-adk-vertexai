"""The release record: the five things that change behaviour, pinned together.

A prompt, a model id, a tuned model, a tool service and the golden set that defined "passing" are one release.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .settings import M06, OUTPUT_DIR

ROLES = ("TRIAGE", "DIAGNOSTICS", "CHANGE_RISK", "COMMUNICATIONS")


def fingerprint(path: Path) -> str:
    """A short, stable hash of a file's bytes: the same text always gives the same value."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def tools_digest() -> str:
    """A stand-in for the MCP image digest: one hash over the server's source files.

    In CI the real value is the image digest of the revision you deployed (``sha256:...``).
    """
    files = sorted((M06 / "service_desk_mcp").glob("*.py"))
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]


def models_from_env() -> dict[str, str]:
    """The model id per role: ``<ROLE>_MODEL`` if set, otherwise ``AGENT_MODEL``, otherwise the offline stand-in."""
    default = os.getenv("AGENT_MODEL") or "offline-stand-in"
    return {role.lower(): os.getenv(f"{role}_MODEL") or default for role in ROLES}


def release_record(prompts: dict[str, Path], models: dict[str, str], tuned_model: str | None,
                   tools: str, golden: str) -> dict:
    """Build the record. ``release_id`` is a hash of the five pins, so any change to any pin changes it."""
    pins = {"prompts": {name: fingerprint(p) for name, p in sorted(prompts.items())},
            "models": dict(sorted(models.items())),
            "tuned_model": tuned_model or "none",
            "tools": tools,
            "golden": golden}
    release_id = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()[:10]
    return {"release_id": release_id, **pins}


def current_release(diagnostics_prompt: Path) -> dict:
    """The record for the release that would ship ``diagnostics_prompt`` today."""
    from .settings import use_modules
    use_modules()
    from evalkit.golden import golden_hash
    return release_record({"diagnostics": diagnostics_prompt}, models_from_env(), os.getenv("TUNED_MODEL"),
                          tools_digest(), golden_hash())


def save(record: dict, name: str = "release.json") -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / name
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path
