"""Append-only audit log with a tamper-evident hash chain.

Two properties, both enforced below the application layer:

  * SQL triggers abort any UPDATE or DELETE on audit_log (see schema.sql), so
    there is no code path — including a compromised one — that can rewrite
    history through the application.

  * Each row carries prev_hash. Recomputing the chain detects any row that was
    altered or removed by a route that bypassed the triggers, e.g. direct
    database access. `verify_chain()` is exposed through the API so the
    integrity claim is checkable rather than asserted.

Every query is logged, including refusals. A refusal that leaves no trace is
indistinguishable from a question never asked, which defeats the point.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from typing import Any

GENESIS = "0" * 64


def _hash_row(payload: dict, prev_hash: str) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(f"{prev_hash}|{canonical}".encode()).hexdigest()


def latest_hash(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT response_hash FROM audit_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return row[0] if row else GENESIS


def record(
    conn: sqlite3.Connection,
    *,
    officer_code: str,
    officer_rank: str,
    station_code: str,
    query_text: str,
    query_language: str,
    response_type: str,
    compiled_dsl: str | None = None,
    sql_shape: str | None = None,
    refusal_reason: str | None = None,
    rows_touched: int = 0,
    fir_ids: list[str] | None = None,
    confidence: float | None = None,
    occurred_at: datetime | None = None,
) -> dict[str, Any]:
    """Append one entry. Returns the stored row including its hash."""
    occurred = (occurred_at or datetime.now()).replace(microsecond=0).isoformat()
    fir_id_csv = ",".join(fir_ids or [])
    prev = latest_hash(conn)

    payload = {
        "occurred_at": occurred,
        "officer_code": officer_code,
        "officer_rank": officer_rank,
        "station_code": station_code,
        "query_text": query_text,
        "query_language": query_language,
        "compiled_dsl": compiled_dsl,
        "sql_shape": sql_shape,
        "response_type": response_type,
        "refusal_reason": refusal_reason,
        "rows_touched": rows_touched,
        "fir_ids": fir_id_csv,
        "confidence": confidence,
    }
    digest = _hash_row(payload, prev)

    cur = conn.execute(
        """INSERT INTO audit_log
           (occurred_at, officer_code, officer_rank, station_code, query_text,
            query_language, compiled_dsl, sql_shape, response_type, refusal_reason,
            rows_touched, fir_ids, confidence, response_hash, prev_hash)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (occurred, officer_code, officer_rank, station_code, query_text,
         query_language, compiled_dsl, sql_shape, response_type, refusal_reason,
         rows_touched, fir_id_csv, confidence, digest, prev),
    )
    conn.commit()
    return {"id": cur.lastrowid, "response_hash": digest, "prev_hash": prev, **payload}


def verify_chain(conn: sqlite3.Connection) -> dict[str, Any]:
    """Recompute the chain end to end. Returns the first break, if any."""
    prev = GENESIS
    checked = 0
    for row in conn.execute("SELECT * FROM audit_log ORDER BY id ASC"):
        r = dict(row)
        payload = {
            "occurred_at": r["occurred_at"],
            "officer_code": r["officer_code"],
            "officer_rank": r["officer_rank"],
            "station_code": r["station_code"],
            "query_text": r["query_text"],
            "query_language": r["query_language"],
            "compiled_dsl": r["compiled_dsl"],
            "sql_shape": r["sql_shape"],
            "response_type": r["response_type"],
            "refusal_reason": r["refusal_reason"],
            "rows_touched": r["rows_touched"],
            "fir_ids": r["fir_ids"],
            "confidence": r["confidence"],
        }
        expected = _hash_row(payload, prev)
        if r["prev_hash"] != prev or r["response_hash"] != expected:
            return {
                "intact": False,
                "entries_checked": checked,
                "broken_at_id": r["id"],
                "detail": "hash mismatch — a row was altered or removed outside the application",
            }
        prev = r["response_hash"]
        checked += 1
    return {"intact": True, "entries_checked": checked, "head": prev}
