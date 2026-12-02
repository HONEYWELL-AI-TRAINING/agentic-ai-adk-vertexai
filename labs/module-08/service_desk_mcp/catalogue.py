# service_desk_mcp/catalogue.py: a database behind the server, opened read-only (Module 6 guide §4.4)
"""The service catalogue and the on-call rota, in SQLite. ``build()`` creates the file from the
lab fixtures (the lab ships a build script, not a binary); the server only ever *reads* it."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

from .settings import MODULE, OUTPUTS

DB = OUTPUTS / "catalogue.db"
ONCALL = {"payments-platform": "eng-104", "commerce-core": "eng-117", "identity-platform": "eng-131"}


def build() -> None:
    """(Re)create ``outputs/catalogue.db`` from ``data/services.json``. Run once, as the setup step."""
    OUTPUTS.mkdir(exist_ok=True)
    DB.unlink(missing_ok=True)
    services = json.loads((MODULE / "data" / "services.json").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(DB)) as con:
        con.execute("CREATE TABLE services (name TEXT PRIMARY KEY, owner_team TEXT, tier TEXT, latest_deployment TEXT)")
        con.execute("CREATE TABLE oncall (team TEXT PRIMARY KEY, primary_engineer TEXT)")
        con.executemany("INSERT INTO services VALUES (?, ?, ?, ?)",
                        [(n, s["owner_team"], s["tier"], s["latest_deployment"]) for n, s in services.items()])
        con.executemany("INSERT INTO oncall VALUES (?, ?)", ONCALL.items())
        con.commit()


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2.0)   # read-only at the driver
    con.execute("PRAGMA query_only = ON")                               # and at the engine
    con.row_factory = sqlite3.Row
    return con


def service_entry(service: str) -> dict | None:
    """One service with its owning team and that team's on-call engineer."""
    with closing(_connect()) as con:
        row = con.execute(
            "SELECT s.name, s.owner_team, s.tier, s.latest_deployment, o.primary_engineer AS oncall "
            "FROM services s LEFT JOIN oncall o ON o.team = s.owner_team WHERE s.name = ?",   # bound, never formatted
            (service,),
        ).fetchone()
    return dict(row) if row else None
