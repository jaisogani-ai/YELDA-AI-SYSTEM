"""The DSL compiler's central claim, under adversarial test.

CLAIM: no value originating from user input is ever concatenated into SQL.

If any test in this file fails, the governance argument for the whole system
fails with it, because "we never generate free-form SQL" would be false.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from yelda.db import connect_ro, fetch_all
from yelda.dsl.compiler import MAX_ROWS, Principal, compile_query
from yelda.semantic.resolver import Filter, resolve

NOW = datetime(2026, 7, 26, 11, 0, 0)

PAYLOADS = [
    "'; DROP TABLE fir; --",
    "' OR '1'='1",
    "' UNION SELECT sha256, 1 FROM evidence_artefact --",
    "1); DELETE FROM audit_log; --",
    "Ulsoor'; UPDATE fir SET status='closed_b' WHERE 1=1; --",
    "\\'; ATTACH DATABASE '/tmp/x.db' AS x; --",
    "%' OR fir.id > '0",
    "'||(SELECT group_concat(response_hash) FROM audit_log)||'",
    "ಠಾಣೆ'; DROP TABLE station; --",
    "0x27 OR 1=1",
]


@pytest.fixture(scope="module")
def conn():
    c = connect_ro()
    yield c
    c.close()


@pytest.fixture(scope="module")
def stations(conn):
    return fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")


@pytest.fixture
def principal():
    return Principal("KSP-ULS-2001", "SP", 7, 1, "ULS", "Bengaluru City")


# ---------------------------------------------------------------------------

@pytest.mark.parametrize("payload", PAYLOADS)
def test_payload_never_reaches_sql_text(payload, principal, stations, conn):
    """A payload embedded in a question must never appear in the emitted SQL."""
    question = f"how many cases registered at {payload} last 30 days"
    candidates, refusal = resolve(question, stations=stations, now=NOW)
    if refusal is not None:
        return  # refusing is a valid, safe outcome
    for cand in candidates:
        compiled = compile_query(cand, principal)
        assert payload not in compiled.sql, f"payload leaked into SQL: {payload}"
        # Every value travels as a bound parameter.
        for p in compiled.params:
            assert isinstance(p, (str, int, float)), "params must be scalars"


@pytest.mark.parametrize("payload", PAYLOADS)
def test_payload_as_filter_value_is_parameterised(payload, principal):
    """Even a filter value forced directly into the resolution stays bound."""
    candidates, _ = resolve("cases registered by station", now=NOW)
    cand = candidates[0]
    cand.filters.append(Filter("station", "==", payload, payload))
    compiled = compile_query(cand, principal)
    assert payload not in compiled.sql
    assert payload in compiled.params, "value must appear as a bound parameter"


@pytest.mark.parametrize("payload", PAYLOADS)
def test_payload_executes_without_mutating(payload, principal, stations, conn):
    """Executing a payload-bearing query must not alter the database."""
    before = conn.execute("SELECT COUNT(*) FROM fir").fetchone()[0]
    question = f"pending cases at {payload}"
    candidates, refusal = resolve(question, stations=stations, now=NOW)
    if refusal is None:
        for cand in candidates:
            compiled = compile_query(cand, principal)
            try:
                conn.execute(compiled.sql, compiled.params).fetchall()
            except sqlite3.Error:
                pass  # a rejected query is a safe query
    after = conn.execute("SELECT COUNT(*) FROM fir").fetchone()[0]
    assert before == after


def test_read_only_connection_rejects_writes(conn):
    """The connection handed to the compiler cannot write, whatever the query."""
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM fir WHERE id = 1")
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("UPDATE fir SET status = 'x' WHERE id = 1")


def test_every_query_carries_a_row_cap(principal, stations):
    """No query may be emitted without a LIMIT."""
    questions = [
        "cases registered by station",
        "breached deadlines by district",
        "missing evidence by offence class",
        "conviction rate by station",
        "linked cases by district",
    ]
    for q in questions:
        candidates, refusal = resolve(q, stations=stations, now=NOW)
        assert refusal is None, q
        for cand in candidates:
            compiled = compile_query(cand, principal)
            assert "LIMIT" in compiled.sql.upper(), f"no row cap: {q}"
            assert compiled.row_cap <= MAX_ROWS


def test_rls_present_on_every_case_bearing_query(principal, stations):
    """Jurisdiction scoping is injected in SQL, not applied afterwards."""
    candidates, _ = resolve("cases registered by station", stations=stations, now=NOW)
    compiled = compile_query(candidates[0], principal)
    assert "district" in compiled.sql or "station_id" in compiled.sql
    assert compiled.rls_applied
    assert principal.district in compiled.params


def test_constable_scope_is_narrower_than_sp(stations):
    """A constable's query is bound to their own station."""
    pc = Principal("KSP-ULS-2099", "PC", 1, 1, "ULS", "Bengaluru City")
    sp = Principal("KSP-ULS-2001", "SP", 7, 1, "ULS", "Bengaluru City")
    candidates, _ = resolve("cases registered by station", stations=stations, now=NOW)
    pc_q = compile_query(candidates[0], pc)
    sp_q = compile_query(candidates[0], sp)
    assert "fir.station_id = ?" in pc_q.sql
    assert pc.station_id in pc_q.params
    assert pc_q.rls_applied != sp_q.rls_applied


def test_sql_shape_contains_no_values(principal, stations):
    """The shape shown in the Provenance Drawer must be safe to display."""
    candidates, _ = resolve(
        "pending cases at Ulsoor Gate last 30 days", stations=stations, now=NOW
    )
    compiled = compile_query(candidates[0], principal)
    assert "Ulsoor Gate" not in compiled.sql_shape
    assert "?" in compiled.sql_shape


def test_unknown_dimension_is_rejected_not_interpolated(principal):
    """An undeclared dimension must raise, never be pasted into SQL."""
    from yelda.dsl.compiler import UnsafeSemanticLayer

    candidates, _ = resolve("cases registered by station", now=NOW)
    cand = candidates[0]
    cand.filters.append(Filter("evil_column; DROP TABLE fir", "==", "x", "x"))
    with pytest.raises(UnsafeSemanticLayer):
        compile_query(cand, principal)
