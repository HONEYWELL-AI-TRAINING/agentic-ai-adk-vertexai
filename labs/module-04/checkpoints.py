# checkpoints.py: the checkpointer every Module 4 script shares (Module 4 guide §3.2)
"""PostgreSQL when CHECKPOINT_DSN is set: the lab's container, the trainer's instance, production.
Without it, a SQLite file (outputs/checkpoints.sqlite) that also survives a restart, on one machine."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

SQLITE_PATH = Path(__file__).resolve().parent / "outputs" / "checkpoints.sqlite"


def backend() -> str:
    return "PostgreSQL (CHECKPOINT_DSN)" if os.environ.get("CHECKPOINT_DSN") else f"SQLite ({SQLITE_PATH.parent.name}/{SQLITE_PATH.name})"


@asynccontextmanager
async def open_checkpointer():
    """An AsyncPostgresSaver on CHECKPOINT_DSN, with its tables created or migrated."""
    if not os.environ.get("CHECKPOINT_DSN"):                 # offline fallback: the same API on a local file
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        SQLITE_PATH.parent.mkdir(exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(SQLITE_PATH)) as saver:
            await saver.setup()
            yield saver
        return
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver   # imported only when PostgreSQL is used

    async with AsyncPostgresSaver.from_conn_string(os.environ["CHECKPOINT_DSN"]) as saver:
        await saver.setup()                          # idempotent: creates and migrates the checkpoint tables
        yield saver
