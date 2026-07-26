"""Database access.

SQLite for the demo — zero configuration, runs on any judge's laptop, and the
demo can never fail because a service did not start. The schema is written in
portable SQL and `migrations/001_postgis.sql` carries the Postgres + PostGIS
overlay for production. See DECISIONS.md D-02.

Two connection factories exist and the difference is load-bearing:

    connect()       read/write. Used by seeding and by the audit writer only.
    connect_ro()    read-only. Used by every query path that serves a user.

The DSL compiler is only ever handed a read-only connection, so even a
compiler bug cannot mutate case data.
"""

from __future__ import annotations

import sqlite3
import os
from pathlib import Path
from typing import Any

# YELDA_DB lets a serverless deploy point at the database bundled beside the
# function, where the package is vendored rather than installed from the repo.
DB_PATH = Path(os.environ.get("YELDA_DB")
               or Path(__file__).resolve().parent.parent / "yelda.db")
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _configure(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """Read/write connection. Seeding and audit append only."""
    # check_same_thread=False: FastAPI runs sync endpoints on a threadpool, and
    # the dependency's teardown can land on a different thread than the one that
    # opened the connection. Safe here because every request gets its own
    # connection and none is shared between requests.
    return _configure(sqlite3.connect(str(path or DB_PATH), check_same_thread=False))


def connect_ro(path: Path | str | None = None) -> sqlite3.Connection:
    """Read-only connection. Every user-facing query path uses this."""
    target = Path(path or DB_PATH)
    if not target.exists():
        raise FileNotFoundError(
            f"No database at {target}. Run: python -m yelda.seed"
        )
    conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True, check_same_thread=False)
    return _configure(conn)


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text())
    conn.commit()


def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> dict | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None
