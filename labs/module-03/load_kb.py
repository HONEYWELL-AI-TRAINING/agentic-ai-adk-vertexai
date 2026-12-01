"""Build the knowledge base in PostgreSQL with pgvector (Module 3 guide §3.1).

Usage, from labs/module-03 with the course venv active and KB_DSN in the repo-root .env:

    python load_kb.py            # (instructor) once per shared instance, or once for your container

It creates the schema (the vector extension included) over a plain connection first,
because ``register_vector_async`` fails on a database that has no vector type yet. Then it
chunks and embeds the 18 documents with EMBED_MODEL (or the offline stand-in) and loads
the change records. Rerun it after you change the corpus, the chunking or EMBED_MODEL.
Without KB_DSN the labs use an in-memory copy and you do not need this script.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "setup"))
sys.path.insert(0, str(HERE))

INSERT_CHUNK = """INSERT INTO kb_chunks (doc_id, source, service, title, body, updated_at, embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s)"""
INSERT_CHANGE = """INSERT INTO change_records (id, service, title, status, started_at, ended_at)
VALUES (%s, %s, %s, %s, %s, %s)"""


async def load() -> None:
    import psycopg
    from pgvector import Vector

    from service_desk_agent import kb

    dsn = os.environ["KB_DSN"]
    async with await psycopg.AsyncConnection.connect(dsn, autocommit=True) as conn:   # no vector type needed
        await conn.execute(kb.SCHEMA)
        await conn.execute("TRUNCATE kb_chunks, change_records")
        await conn.execute("INSERT INTO kb_meta VALUES ('embed_model', %s) "
                           "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", [kb.embed_model()])

    docs = kb.load_corpus()
    pieces = [(doc, text) for doc in docs for text in kb.chunk(doc)]
    print(f"embedding {len(pieces)} chunks with {kb.embed_model()} ...")
    vectors = await kb.embed([text for _, text in pieces], "RETRIEVAL_DOCUMENT")
    changes = kb.load_changes()
    async with await kb.connect() as conn:
        async with conn.cursor() as cur:
            await cur.executemany(INSERT_CHUNK, [
                (doc["doc_id"], doc["source"], doc["service"], doc["title"], text, doc["updated_at"], Vector(vector))
                for (doc, text), vector in zip(pieces, vectors)])
            await cur.executemany(INSERT_CHANGE, [
                (c["id"], c["service"], c["title"], c["status"], c["started_at"], c["ended_at"]) for c in changes])
    print(f"loaded {len(docs)} documents as {len(pieces)} chunks and {len(changes)} change records")


def main() -> int:
    load_dotenv(find_dotenv(usecwd=True))
    if not os.environ.get("KB_DSN"):
        print("KB_DSN is not set: the labs use the in-memory knowledge base, so there is nothing to load.")
        print("To use PostgreSQL, start a pgvector container (see the lab README) and set KB_DSN in the .env.")
        return 2
    from lab_env import cloud_problems

    if not os.getenv("AGENT_MODEL", "").startswith("offline-") and cloud_problems():
        os.environ["AGENT_MODEL"] = "offline-stand-in"
        print("Google Cloud is not configured: embedding with the offline stand-in.")
    asyncio.run(load())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
