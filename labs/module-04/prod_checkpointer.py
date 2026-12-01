# prod_checkpointer.py: a pooled Postgres checkpointer for a long-running service (Module 4 guide §7.1)
import os

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


async def open_pool() -> AsyncConnectionPool:
    pool = AsyncConnectionPool(
        os.environ["CHECKPOINT_DSN"], min_size=2, max_size=10, open=False,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0})
    await pool.open()
    return pool


async def make_checkpointer(pool: AsyncConnectionPool) -> AsyncPostgresSaver:
    saver = AsyncPostgresSaver(pool)                 # one saver, shared by every request in the process
    await saver.setup()                              # run once per deployment, e.g. in a migration job
    return saver
