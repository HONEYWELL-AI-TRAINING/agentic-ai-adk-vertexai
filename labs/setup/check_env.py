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
import subprocess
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
    ("psycopg", "psycopg", "3.3.9"),                              # Module 3: the knowledge base
    ("pgvector", "pgvector", "0.5.1"),
    ("google.cloud.discoveryengine_v1", "google-cloud-discoveryengine", "0.20.7"),   # Module 3: ranking API
    ("PIL", "pillow", "13.0.0"),                                  # Module 3 Lab 05: figures
    ("langgraph.checkpoint.postgres", "langgraph-checkpoint-postgres", "3.2.1"),   # Module 4: checkpoints
    ("langgraph.checkpoint.sqlite", "langgraph-checkpoint-sqlite", "3.1.3"),
    ("mcp", "mcp", "2.3.0"),                                      # Module 5: the MCP Python SDK
    ("fastmcp", "fastmcp", "4.2.6"),                              # Module 5: review script, lab servers
    ("numpy", "numpy", "2.5.5"),                                  # Module 7: the local adapter and stand-ins
    ("a2a", "a2a-sdk", "1.4.0"),                                  # Module 8: the A2A protocol SDK (google-adk[a2a])
]
# Packages a later module adds: a per-module uv environment (labs/module-01) may not have them yet.
LATER_MODULE = {"google-cloud-agentplatform": "Module 2", "psycopg": "Module 3", "pgvector": "Module 3",
                "google-cloud-discoveryengine": "Module 3", "pillow": "Module 3",
                "langgraph-checkpoint-postgres": "Module 4", "langgraph-checkpoint-sqlite": "Module 4",
                "mcp": "Module 5", "fastmcp": "Module 5", "numpy": "Module 7", "a2a-sdk": "Module 8"}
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
        if dist in LATER_MODULE:
            return WARN, dist, f"not installed: needed from {LATER_MODULE[dist]}"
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
    from lab_env import apply_auth_env

    mode = apply_auth_env()
    rows = []
    model = os.getenv("AGENT_MODEL", "")
    offline = model.startswith("offline-")
    rows.append((OK if model else FAIL, "AGENT_MODEL", model or "not set"))
    if mode == "api_key":
        rows.append((OK, "Auth mode", "Gemini API key (GOOGLE_API_KEY); Vertex switches forced off"))
        return rows
    rows.append((OK, "Auth mode", "ADC on Google Cloud (set GOOGLE_API_KEY to use a Gemini API key instead)"))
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


def check_module3_settings() -> list[tuple[str, str, str]]:
    """Optional Module 3 settings: without KB_DSN the labs use an in-memory knowledge base."""
    rows = []
    dsn = os.getenv("KB_DSN")
    if not dsn:
        rows.append((WARN, "KB_DSN", "not set: Module 3 uses the in-memory knowledge base"))
    else:
        try:
            import psycopg

            with psycopg.connect(dsn, connect_timeout=5) as conn:
                n = conn.execute("SELECT count(*) FROM kb_chunks").fetchone()[0]
            rows.append((OK, "KB_DSN", f"reachable, {n} chunks loaded"))
        except Exception as exc:  # never print the DSN: it holds a password
            rows.append((WARN, "KB_DSN", f"set but not usable ({exc.__class__.__name__}): run load_kb.py or check the host"))
    ranker = os.getenv("RANKER_MODEL")
    rows.append((OK if ranker else WARN, "RANKER_MODEL", ranker or "not set: no re-ranking (Lab 04 uses a stand-in offline)"))
    return rows


def check_module4_settings() -> list[tuple[str, str, str]]:
    """Optional Module 4 setting: without CHECKPOINT_DSN, checkpoints go to a local SQLite file."""
    dsn = os.getenv("CHECKPOINT_DSN")
    if not dsn:
        return [(WARN, "CHECKPOINT_DSN", "not set: Module 4 checkpoints go to outputs/checkpoints.sqlite")]
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=5) as conn:
            conn.execute("SELECT 1")
        return [(OK, "CHECKPOINT_DSN", "reachable")]
    except Exception as exc:  # never print the DSN: it holds a password
        return [(WARN, "CHECKPOINT_DSN", f"set but not reachable ({exc.__class__.__name__})")]


def check_module5_settings() -> list[tuple[str, str, str]]:
    """Module 5: which GitHub MCP route the labs use. Reports whether GITHUB_PAT is set, never its value."""
    mode = os.getenv("GITHUB_MCP") or ("docker" if os.getenv("GITHUB_PAT") else "standin")
    token = bool(os.getenv("GITHUB_PAT"))
    rows = []
    if mode == "standin":
        rows.append((OK, "GITHUB_MCP", "standin: the offline stand-in server, no token needed"))
    elif mode in ("docker", "remote"):
        rows.append((OK if token else FAIL, "GITHUB_MCP",
                     f"{mode}: GITHUB_PAT {'is set in the shell' if token else 'is not set: export it, or use standin'}"))
        if mode == "docker":
            running = shutil.which("docker") and subprocess.run(
                ["docker", "info"], capture_output=True, timeout=20).returncode == 0
            rows.append((OK if running else FAIL, "Docker", "running" if running else "not running: start it, or use standin"))
        if not os.getenv("GITHUB_OWNER"):
            rows.append((FAIL, "GITHUB_OWNER", "not set: the trainer's sandbox organisation"))
    else:
        rows.append((FAIL, "GITHUB_MCP", f"{mode!r}: use standin, docker or remote"))
    rows.append(check_cli("npx", "not on PATH: install Node.js 22.23+ for MCP Inspector (optional)"))
    return rows


def check_adc() -> tuple[str, str, str]:
    from lab_env import adc_status, auth_mode

    if auth_mode() == "api_key":
        return OK, "Application Default Credentials", "not needed: using a Gemini API key"

    ok, detail = adc_status()
    if ok:
        return OK, "Application Default Credentials", f"found ({detail})"
    offline = os.getenv("AGENT_MODEL", "").startswith("offline-")
    return (WARN if offline else FAIL), "Application Default Credentials", "missing: gcloud auth application-default login (or set GOOGLE_API_KEY)"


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
    rows += check_module3_settings()
    rows += check_module4_settings()
    rows += check_module5_settings()
    rows.append(check_adc())
    rows.append(check_cli("adk", "not on PATH: activate the course venv"))
    rows.append(check_cli("gcloud", "not on PATH: needed only to create ADC (not needed with a Gemini API key)"))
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
