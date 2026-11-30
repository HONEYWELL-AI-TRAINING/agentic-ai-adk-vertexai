"""Create the lab's Memory Bank instance (Module 2 guide §6.3). Trainer-run, once per lab project.

Usage, from labs/module-02 with the course venv active and Application Default Credentials:

    python create_memory_bank.py

It prints the new instance's ID. Put that ID in the repo-root .env as MEMORY_BANK_ID.
Needs google-cloud-agentplatform (labs/setup/requirements.txt). Creating an instance
is billable; delete it after the course (see labs/module-02/README.md, Clean-up).
"""

from __future__ import annotations

import os
import sys

from dotenv import find_dotenv, load_dotenv


def main() -> int:
    load_dotenv(find_dotenv(usecwd=True))
    missing = [v for v in ("GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION") if not os.getenv(v)]
    if missing:
        print(f"Set {', '.join(missing)} in the repo-root .env first.")
        return 2
    import agentplatform

    client = agentplatform.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"],
                                  location=os.environ["GOOGLE_CLOUD_LOCATION"])
    memory_bank = client.memory_banks.create(managed_semantic_memory_config={
        "unstructured_memory_configs": [{
            "memory_topics": [
                {"managed_memory_topic": {"managed_topic_enum": "USER_PREFERENCES"}},
                {"managed_memory_topic": {"managed_topic_enum": "EXPLICIT_INSTRUCTIONS"}},
                {"custom_memory_topic": {
                    "label": "team_conventions",
                    "description": "How the caller's team runs deployments and incidents: probe settings, "
                                   "rollout and rollback practice, escalation, preferred answer format."}},
            ],
        }],
        "ttl_config": {"default_ttl": f"{180 * 24 * 3600}s"},      # memories expire after 180 days
    })
    print(memory_bank.name)     # projects/.../locations/.../reasoningEngines/<MEMORY_BANK_ID>
    print(f"MEMORY_BANK_ID={memory_bank.name.rsplit('/', 1)[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
