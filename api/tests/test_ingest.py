"""Operator data ingestion — the "feed it your own data" path.

A demo running on data the authors generated proves nothing. These tests defend
the claim that a reviewer can supply their own CSV and get a real answer.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from yelda import ingest
from yelda.db import connect, connect_ro
from yelda.engines.evidence import gap_report
from yelda.seed import seed

NOW = datetime(2026, 7, 26, 11, 0, 0)

GOOD = """fir_number,station_code,registered_at,sections,arrested_at,status
T-001/2026,ULS,2026-06-01,BNS 64,2026-06-02,under_investigation
T-002/2026,ULS,2026-07-10,BNS 303,2026-07-12,under_investigation
T-003/2026,ULS,2026-07-20,BNS 303,,under_investigation
"""


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    p = tmp_path_factory.mktemp("ingest") / "y.db"
    seed(p, fir_count=200, verbose=False)
    return p


@pytest.fixture(scope="module")
def ro(db):
    c = connect_ro(db)
    yield c
    c.close()


# --- validation never writes ----------------------------------------------

def test_validation_does_not_write(ro):
    before = ro.execute("SELECT COUNT(*) FROM fir").fetchone()[0]
    ingest.validate(ro, GOOD)
    assert ro.execute("SELECT COUNT(*) FROM fir").fetchone()[0] == before


def test_missing_required_column_is_reported(ro):
    r = ingest.validate(ro, "fir_number,station_code\nX-1/2026,ULS\n")
    assert "registered_at" in r.missing_columns
    assert "sections" in r.missing_columns
    assert r.ok is False


# --- errors are actionable -------------------------------------------------

def test_unknown_station_names_the_valid_codes(ro):
    r = ingest.validate(
        ro, "fir_number,station_code,registered_at,sections\nX-1/2026,ZZZ,2026-06-01,BNS 303\n")
    e = next(e for e in r.errors if e.column == "station_code")
    assert "ULS" in e.problem or "known codes" in e.problem.lower()


def test_impossible_date_is_rejected_with_the_expected_format(ro):
    r = ingest.validate(
        ro, "fir_number,station_code,registered_at,sections\nX-2/2026,ULS,31-02-2026,BNS 303\n")
    e = next(e for e in r.errors if e.column == "registered_at")
    assert "YYYY-MM-DD" in e.problem


def test_unknown_section_is_rejected(ro):
    r = ingest.validate(
        ro, "fir_number,station_code,registered_at,sections\nX-3/2026,ULS,2026-06-01,IPC 420\n")
    assert any(e.column == "sections" for e in r.errors)


def test_duplicate_fir_number_within_the_file_is_caught(ro):
    csv = ("fir_number,station_code,registered_at,sections\n"
           "X-4/2026,ULS,2026-06-01,BNS 303\n"
           "X-4/2026,ULS,2026-06-02,BNS 303\n")
    r = ingest.validate(ro, csv)
    assert any("duplicat" in e.problem.lower() for e in r.errors)


def test_every_error_carries_a_row_number_and_the_value(ro):
    csv = ("fir_number,station_code,registered_at,sections\n"
           "X-5/2026,NOPE,2026-06-01,BNS 303\n")
    r = ingest.validate(ro, csv)
    for e in r.errors:
        assert e.row >= 2, "row numbers must be 1-indexed with the header as row 1"
        assert e.column and e.problem


def test_out_of_bounds_coordinate_warns_but_does_not_reject(ro):
    csv = ("fir_number,station_code,registered_at,sections,lat,lon\n"
           "X-6/2026,ULS,2026-06-01,BNS 303,28.6,77.2\n")
    r = ingest.validate(ro, csv)
    assert r.valid_rows == 1, "a suspicious coordinate should warn, not reject"
    assert any(w.column == "lat" for w in r.warnings)


# --- commit derives real work ---------------------------------------------

def test_commit_ingests_and_labels_the_source(db):
    w = connect(db)
    try:
        report = ingest.validate(w, GOOD)
        assert report.ok, [e.to_dict() for e in report.errors]
        result = ingest.commit(w, report, NOW)
        assert result["ingested"] == 3
        rows = w.execute(
            "SELECT data_source FROM fir WHERE fir_number LIKE 'T-00%'").fetchall()
        assert rows and all(r[0] == "uploaded" for r in rows), \
            "ingested rows must be distinguishable from the synthetic corpus"
    finally:
        w.close()


def test_bnss_clocks_are_derived_from_the_same_rule_table(db):
    c = connect_ro(db)
    try:
        fid = c.execute(
            "SELECT id FROM fir WHERE fir_number = 'T-001/2026'").fetchone()[0]
        refs = {r[0] for r in c.execute(
            """SELECT cr.statute_ref FROM clock_instance ci
               JOIN clock_rule cr ON cr.id = ci.rule_id WHERE ci.fir_id = ?""",
            (fid,))}
        # BNS 64 is a sexual offence with an arrest: victim intimation,
        # completion, medical report and a 90-day chargesheet clock all apply.
        assert "BNSS 187(3)" in refs
        assert "BNSS 193(3)" in refs
    finally:
        c.close()


def test_no_arrest_means_no_chargesheet_clock_is_invented(db):
    """The honesty test. A missing field produces a missing clock, not a guess."""
    c = connect_ro(db)
    try:
        fid = c.execute(
            "SELECT id FROM fir WHERE fir_number = 'T-003/2026'").fetchone()[0]
        triggers = {r[0] for r in c.execute(
            """SELECT cr.trigger_event FROM clock_instance ci
               JOIN clock_rule cr ON cr.id = ci.rule_id WHERE ci.fir_id = ?""",
            (fid,))}
        assert "arrest" not in triggers, (
            "a chargesheet clock was fabricated for a case with no arrest date"
        )
    finally:
        c.close()


def test_short_sentence_offence_gets_the_60_day_clock_not_the_90(db):
    c = connect_ro(db)
    try:
        fid = c.execute(
            "SELECT id FROM fir WHERE fir_number = 'T-002/2026'").fetchone()[0]
        codes = {r[0] for r in c.execute(
            """SELECT cr.code FROM clock_instance ci
               JOIN clock_rule cr ON cr.id = ci.rule_id WHERE ci.fir_id = ?""",
            (fid,))}
        assert "CHARGESHEET_60" in codes
        assert "CHARGESHEET_90" not in codes
    finally:
        c.close()


def test_evidence_gaps_are_derived_for_ingested_cases(db):
    c = connect_ro(db)
    try:
        fid = c.execute(
            "SELECT id FROM fir WHERE fir_number = 'T-001/2026'").fetchone()[0]
        r = gap_report(c, fid, NOW)
        assert r["required_count"] > 0
        assert r["missing_count"] == r["required_count"], \
            "a freshly ingested case has no artefacts, so all are missing"
        for g in r["missing"]:
            assert g["statute_ref"]
    finally:
        c.close()


def test_reingesting_the_same_file_is_rejected(db):
    c = connect_ro(db)
    try:
        r = ingest.validate(c, GOOD)
        assert any("already exists" in e.problem for e in r.errors)
    finally:
        c.close()


# --- the template round-trips ---------------------------------------------

def test_template_validates_against_a_clean_database(tmp_path):
    p = tmp_path / "t.db"
    seed(p, fir_count=100, verbose=False)
    c = connect_ro(p)
    try:
        r = ingest.validate(c, ingest.template_csv())
        assert r.ok, [e.to_dict() for e in r.errors]
        assert r.valid_rows == 2
    finally:
        c.close()
