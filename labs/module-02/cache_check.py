"""Explicit context caching with google-genai, outside ADK (Module 2 guide §9.3, Lab 04 Part 3).

Usage, from labs/module-02 with the course venv active and Gemini configured:

    python cache_check.py

Caches the payments-api runbook (about 7,000 tokens, above the 4,096-token minimum),
asks two questions against the cache, prints prompt and cached token counts, then
deletes the cache, because storage is billed until it expires or is deleted.
Needs Gemini on Google Cloud: it does nothing offline, and Gemini 4 models reject it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

HERE = Path(__file__).resolve().parent


def main() -> int:
    load_dotenv(find_dotenv(usecwd=True))
    model = os.getenv("AGENT_MODEL", "")
    if not model or model.startswith("offline-"):
        print("cache_check.py needs Gemini (AGENT_MODEL is offline or unset).")
        return 2
    from google import genai
    from google.genai import types
    sys.path.insert(0, str(HERE.parent / "setup"))
    from lab_env import apply_auth_env

    apply_auth_env()                                         # API key or Vertex AI, from the .env variables
    client = genai.Client()
    runbook = (HERE / "data" / "runbooks" / "payments-api.md").read_text(encoding="utf-8")
    cache = client.caches.create(model=model, config=types.CreateCachedContentConfig(
        display_name="payments-api-runbook", ttl="900s",
        system_instruction="You are the Service Desk Agent. Answer from the runbook in two sentences.",
        contents=[types.Content(role="user", parts=[types.Part(text=runbook)])]))
    try:
        for question in ("What does the runbook say about slow start-up?", "How is a rollback approved?"):
            response = client.models.generate_content(
                model=model, contents=question,
                config=types.GenerateContentConfig(cached_content=cache.name))
            usage = response.usage_metadata
            print(f"prompt={usage.prompt_token_count} cached={usage.cached_content_token_count}  "
                  f"{(response.text or '')[:80]!r}")
    finally:
        client.caches.delete(name=cache.name)                # storage is billed until it expires or is deleted
    return 0


if __name__ == "__main__":
    sys.exit(main())
