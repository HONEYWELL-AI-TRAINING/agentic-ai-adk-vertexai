"""Check the course lab environment and print a ✅ / ⚠️ / ❌ table.

Usage (from the repo root, with the course venv active):

    python labs/setup/check_env.py          # local checks only, no model call
    python labs/setup/check_env.py --ping   # also send one short request to AGENT_MODEL

The script never prints secret values: it reports whether settings are present.
"""

from __future__ import annotations

import argparse
import importlib
import os
import shutil
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

PACKAGES = [  # (import name, distribution, expected version from requirements.txt)
    ("google.adk", "google-adk", "2.15.1"),
    ("google.genai", "google-genai", "2.34.0"),
    ("pydantic", "pydantic", "2.14.4"),
    ("dotenv", "python-dotenv", "1.2.4"),
    ("langgraph", "langgraph", "1.2.24"),
    ("langchain", "langchain", "1.5.2"),
    ("langchain_google_genai", "langchain-google-genai", "4.4.3"),
    ("nbformat", "nbformat", "5.11.1"),
    ("agentplatform", "google-cloud-agentplatform", "2.10.0"),   # Module 2: Memory Bank
]
OK, WARN, FAIL = "✅", "⚠️ ", "❌"


def check_python() -> tuple[str, str, str]:
    v = sys.version_info
    label = f"{v.major}.{v.minor}.{v.micro}"
    if (v.major, v.minor) < (3, 11):
        return FAIL, "Python", f"{label}: google-adk 2.x needs 3.11 or later"
    if (v.major, v.minor) in {(3, 12), (3, 13)}:
        return OK, "Python", label
    return WARN, "Python", f"{label}: works, but the labs were validated on 3.12"


def check_package(module: str, dist: str, expected: str) -> tuple[str, str, str]:
    try:
        importlib.import_module(module)
        installed = version(dist)
    except (ImportError, PackageNotFoundError) as exc:
        return FAIL, dist, f"not importable ({exc.__class__.__name__}); pip install -r labs/setup/requirements.txt"
    if installed != expected:
        return WARN, dist, f"{installed} (labs pinned to {expected})"
    return OK, dist, installed


def check_env_file() -> tuple[str, str, str]:
    from dotenv import find_dotenv, load_dotenv

    path = find_dotenv(usecwd=True)
    if not path:
        return WARN, ".env", "not found: cp labs/setup/.env.example .env (repo root)"
    load_dotenv(path)
    return OK, ".env", "loaded from the repo root" if Path(path).parent == Path.cwd() else f"loaded ({path})"


def check_settings() -> list[tuple[str, str, str]]:
    rows = []
    model = os.getenv("AGENT_MODEL", "")
    offline = model.startswith("offline-")
    rows.append((OK if model else FAIL, "AGENT_MODEL", model or "not set"))
    for name in ("GOOGLE_GENAI_USE_ENTERPRISE", "GOOGLE_GENAI_USE_VERTEXAI"):
        value = os.getenv(name, "")
        good = value.lower() in {"true", "1"}
        rows.append((OK if good else (WARN if offline else FAIL), name, value or "not set"))
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "")
    rows.append((OK if location else (WARN if offline else FAIL), "GOOGLE_CLOUD_LOCATION", location or "not set"))
    project = os.getenv("GOOGLE_CLOUD_PROJECT")
    rows.append((OK if project else (WARN if offline else FAIL), "GOOGLE_CLOUD_PROJECT", "set" if project else "not set"))
    return rows


def check_module2_settings() -> list[tuple[str, str, str]]:
    """Optional Module 2 settings: each has an offline or placeholder fallback, so none is blocking."""
    bank = os.getenv("MEMORY_BANK_ID")
    priced = os.getenv("PRICE_INPUT_PER_MTOK") and os.getenv("PRICE_OUTPUT_PER_MTOK")
    return [
        (OK if bank else WARN, "MEMORY_BANK_ID", "set" if bank else "not set: Module 2 uses in-memory memory"),
        (OK if priced else WARN, "PRICE_*_PER_MTOK", "set" if priced else "not set: Module 2 uses placeholder prices"),
    ]


def check_adc() -> tuple[str, str, str]:
    from lab_env import adc_status

    ok, detail = adc_status()
    if ok:
        return OK, "Application Default Credentials", f"found ({detail})"
    offline = os.getenv("AGENT_MODEL", "").startswith("offline-")
    return (WARN if offline else FAIL), "Application Default Credentials", "missing: gcloud auth application-default login"


def check_cli(name: str, hint: str) -> tuple[str, str, str]:
    path = shutil.which(name)
    return (OK, f"{name} CLI", "on PATH") if path else (WARN, f"{name} CLI", hint)


def ping_model() -> tuple[str, str, str]:
    model = os.getenv("AGENT_MODEL", "")
    if model.startswith("offline-"):
        return WARN, "Model ping", "skipped: AGENT_MODEL is the offline stand-in"
    try:
        from google import genai

        client = genai.Client()
        reply = client.models.generate_content(model=model, contents="Reply with the single word OK.")
        return OK, "Model ping", f"{model} answered: {(reply.text or '').strip()[:20]!r}"
    except Exception as exc:  # surface the class and a short message, never credentials
        return FAIL, "Model ping", f"{exc.__class__.__name__}: {str(exc)[:120]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ping", action="store_true", help="send one short request to AGENT_MODEL")
    args = parser.parse_args()

    rows = [check_python()]
    rows += [check_package(*p) for p in PACKAGES]
    rows.append(check_env_file())
    rows += check_settings()
    rows += check_module2_settings()
    rows.append(check_adc())
    rows.append(check_cli("adk", "not on PATH: activate the course venv"))
    rows.append(check_cli("gcloud", "not on PATH: needed only to create ADC"))
    if args.ping:
        rows.append(ping_model())

    width = max(len(name) for _, name, _ in rows)
    for status, name, detail in rows:
        print(f"{status} {name:<{width}}  {detail}")
    failures = sum(1 for status, _, _ in rows if status == FAIL)
    print(f"\n{failures} blocking problem(s)." if failures else "\nReady for the labs.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
