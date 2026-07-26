"""Engine tests: clock arithmetic, evidence gaps, linkage, audit chain."""

from __future__ import annotations

from datetime import datetime, time, timedelta

import pytest

from yelda.audit.log import record, verify_chain
from yelda.db import connect, connect_ro
from yelda.engines.clock import (
    ClockState,
    EFILING_CUTOFF,
    effective_deadline,
    escalation_for,
    evaluate_predicate,
    is_court_working_day,
    previous_working_day,
    state_for,
    statutory_deadline,
)
from yelda.engines.evidence import gap_report, gaps_by_artefact
from yelda.engines.linkage import CaseGraph

NOW = datetime(2026, 7, 26, 11, 0, 0)


@pytest.fixture(scope="module")
def conn():
    c = connect_ro()
    yield c
    c.close()


# --- clock: predicate grammar --------------------------------------------

def test_predicate_always():
    assert evaluate_predicate("always", {}) is True


def test_predicate_comparison():
    facts = {"max_punishment_years": 10, "offence_class": "women"}
    assert evaluate_predicate("max_punishment_years >= 10", facts)
    assert not evaluate_predicate("max_punishment_years < 10", facts)
    assert evaluate_predicate("offence_class == women", facts)
    assert not evaluate_predicate("offence_class == property", facts)


def test_predicate_conjunction():
    facts = {"max_punishment_years": 5, "offence_class": "body"}
    assert evaluate_predicate(
        "max_punishment_years >= 3 and max_punishment_years < 7", facts
    )


def test_predicate_rejects_unknown_field():
    """A typo in a rule must fail loudly, not silently apply to every case."""
    with pytest.raises(ValueError):
        evaluate_predicate("officer_rank >= 5", {"officer_rank": 6})


def test_predicate_rejects_garbage():
    with pytest.raises(ValueError):
        evaluate_predicate("__import__('os').system('rm -rf /')", {})


# --- clock: the Kerala High Court case ------------------------------------

def test_effective_deadline_lands_on_the_efiling_cutoff():
    """A chargesheet filed at 6:02pm on the 60th day is late.

    Kerala HC granted default bail on a 62-minute overrun because e-filings
    after 5pm are deemed made the next working day. The effective deadline must
    therefore be the cutoff time, not end of day.
    """
    arrest = datetime(2026, 3, 2, 9, 0, 0)   # +60 days = 1 May 2026, a Friday
    effective = effective_deadline(arrest, 60)
    assert effective.time() == EFILING_CUTOFF
    filed_at = datetime.combine(effective.date(), time(18, 2))
    assert filed_at > effective, "6:02pm filing must be late against the cutoff"
    assert (filed_at - effective).total_seconds() / 60 == 62


def test_effective_deadline_never_after_statutory_date():
    """The operative deadline may fall earlier than the statute's date, never later."""
    for offset in (60, 90, 14, 7):
        for day in range(1, 29):
            trigger = datetime(2026, 4, day, 10, 0)
            assert effective_deadline(trigger, offset) <= statutory_deadline(trigger, offset)


def test_effective_deadline_rolls_back_off_a_holiday():
    """If the statutory date is a court holiday, filing must land before it."""
    # 15 Aug 2026 is Independence Day and falls on a Saturday.
    trigger = datetime(2026, 6, 16, 10, 0)          # +60 = 15 Aug 2026
    effective = effective_deadline(trigger, 60)
    assert is_court_working_day(effective.date())
    assert effective.date() < datetime(2026, 8, 15).date()


def test_previous_working_day_skips_weekends():
    sunday = datetime(2026, 8, 16).date()
    assert previous_working_day(sunday).weekday() == 4   # Friday


# --- clock: state and escalation -----------------------------------------

@pytest.mark.parametrize("days,expected", [
    (40, ClockState.CLEAR),
    (10, ClockState.WATCH),
    (2, ClockState.URGENT),
    (-1, ClockState.BREACHED),
])
def test_state_thresholds(days, expected):
    assert state_for(NOW + timedelta(days=days), NOW) == expected


def test_satisfied_beats_breached():
    """A filed chargesheet is not a breach, however late the clock ran."""
    assert state_for(NOW - timedelta(days=30), NOW, satisfied_at=NOW) == ClockState.SATISFIED


def test_escalation_ladder_picks_the_highest_rung():
    ladder = "SHO@14,DySP@7,SP@3"
    assert escalation_for(ladder, 20) is None
    assert escalation_for(ladder, 12) == "SHO"
    assert escalation_for(ladder, 5) == "DySP"
    assert escalation_for(ladder, 1) == "SP"


# --- clock: rules that are not yet law ------------------------------------

def test_unnotified_rule_generates_no_live_deadline(conn):
    """BNSS 176(3) awaits State notification. It must not produce a live clock."""
    rule = conn.execute(
        "SELECT * FROM clock_rule WHERE code = 'FORENSIC_SCENE_VISIT'"
    ).fetchone()
    assert rule["notification_status"] == "awaiting_state_notification"
    count = conn.execute(
        "SELECT COUNT(*) FROM clock_instance WHERE rule_id = ?", (rule["id"],)
    ).fetchone()[0]
    assert count == 0, "an unnotified rule generated live deadlines"


def test_clock_rules_live_in_the_database_not_in_code(conn):
    """Every offset and ladder is a data row a legal SME can edit."""
    rules = conn.execute("SELECT * FROM clock_rule").fetchall()
    assert len(rules) >= 8
    for r in rules:
        assert r["owner"], f"{r['code']} has no accountable owner"
        assert r["statute_ref"], f"{r['code']} cites no statute"
        assert r["escalation_ladder"], f"{r['code']} has no escalation ladder"


# --- evidence -------------------------------------------------------------

def test_gap_report_returns_a_work_list_not_a_score(conn):
    fir_id = conn.execute("SELECT id FROM fir LIMIT 1").fetchone()[0]
    report = gap_report(conn, fir_id, NOW)
    assert "missing" in report and "present" in report
    forbidden = {"score", "case_strength", "conviction_likelihood", "rank", "priority_score"}
    assert not (set(report) & forbidden), "gap report emitted a score"
    for gap in report["missing"]:
        assert gap["statute_ref"], "every gap must cite the statute requiring it"
        assert gap["owner"], "every gap must name the rule owner"


def test_gap_report_carries_station_resourcing(conn):
    """Gaps are never shown without the resourcing context that explains them."""
    fir_id = conn.execute("SELECT id FROM fir LIMIT 1").fetchone()[0]
    report = gap_report(conn, fir_id, NOW)
    ctx = report["station_context"]
    assert ctx["sanctioned_strength"] > 0
    assert "vacancy_rate_pct" in ctx


def test_unnotified_evidence_rule_is_pending_not_missing(conn):
    """A rule awaiting notification is disclosed, never counted as a gap."""
    fir_id = conn.execute(
        """SELECT f.id FROM fir f JOIN fir_section fs ON fs.fir_id=f.id
           JOIN bns_section s ON s.code=fs.section_code
           WHERE s.max_punishment_years >= 7 LIMIT 1"""
    ).fetchone()[0]
    report = gap_report(conn, fir_id, NOW)
    missing_codes = {g["artefact_code"] for g in report["missing"]}
    pending_codes = {p["artefact_code"] for p in report["pending_notification"]}
    assert not (missing_codes & pending_codes)


def test_sc_st_case_requires_caste_certificate(conn):
    """Offence-class keying actually works against a real special act."""
    row = conn.execute(
        """SELECT f.id FROM fir f JOIN fir_section fs ON fs.fir_id=f.id
           WHERE fs.section_code LIKE 'SC/ST%' LIMIT 1"""
    ).fetchone()
    if row is None:
        pytest.skip("no SC/ST case in this seed")
    report = gap_report(conn, row[0], NOW)
    codes = {a["artefact_code"] for a in report["missing"]} | \
            {a["artefact_code"] for a in report["present"]}
    assert "CASTE_CERTIFICATE" in codes


def test_gaps_by_artefact_is_aggregate_only(conn):
    rows = gaps_by_artefact(conn, limit=5)
    assert rows
    for r in rows:
        assert set(r) >= {"artefact_code", "required", "missing", "completeness_pct"}
        assert "fir_number" not in r


# --- linkage --------------------------------------------------------------

def test_graph_nodes_are_cases(conn):
    g = CaseGraph.load(conn, limit=3000)
    assert g.node_count > 0
    node = g._node(next(iter(g._meta)))
    assert node["fir_number"], "nodes must be FIRs"
    assert "party" not in node and "accused" not in node


def test_shortest_path_explains_every_hop(conn):
    g = CaseGraph.load(conn, limit=6000)
    ids = list(g._meta)
    for source in ids[:60]:
        neigh = g.neighbours(source)
        if len(neigh) < 1:
            continue
        hop1 = neigh[0]["fir_id"]
        onward = [n for n in g.neighbours(hop1) if n["fir_id"] != source]
        if not onward:
            continue
        result = g.shortest_path(source, onward[0]["fir_id"])
        if not result["found"]:
            continue
        assert result["hops"] >= 1
        for edge in result["path"]:
            assert edge["explanation"], "every edge must carry its justification"
            assert edge["fir_a"] and edge["fir_b"]
        assert "disclaimer" in result
        return
    pytest.skip("no two-hop path in this seed sample")


def test_missing_path_explains_itself(conn):
    g = CaseGraph.load(conn, limit=1000)
    result = g.shortest_path(-1, -2)
    assert result["found"] is False
    assert result["reason"]


def test_ego_respects_the_node_cap(conn):
    g = CaseGraph.load(conn, limit=8000)
    root = max(g._meta, key=lambda n: len(g._adj.get(n, [])))
    ego = g.ego(root, depth=3, cap=50)
    assert len(ego["nodes"]) <= 50
    assert ego["cap_applied"] in (True, False)


def test_communities_are_readable(conn):
    g = CaseGraph.load(conn, limit=6000)
    clusters = g.communities()
    for c in clusters[:5]:
        assert c["size"] >= 3
        assert c["explanation"]
        assert c["members"], "a cluster must list its member cases"


# --- audit ----------------------------------------------------------------

def test_audit_chain_verifies(tmp_path):
    from yelda.db import init_schema

    db = tmp_path / "audit.db"
    c = connect(db)
    init_schema(c)
    for i in range(5):
        record(
            c, officer_code="KSP-ULS-2001", officer_rank="SP", station_code="ULS",
            query_text=f"question {i}", query_language="en", response_type="VALUE",
            rows_touched=i, confidence=0.8,
        )
    assert verify_chain(c)["intact"] is True
    assert verify_chain(c)["entries_checked"] == 5
    c.close()


def test_audit_log_rejects_update_and_delete(tmp_path):
    import sqlite3

    from yelda.db import init_schema

    db = tmp_path / "audit2.db"
    c = connect(db)
    init_schema(c)
    record(c, officer_code="X", officer_rank="SP", station_code="ULS",
           query_text="q", query_language="en", response_type="VALUE")
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE audit_log SET query_text = 'tampered' WHERE id = 1")
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("DELETE FROM audit_log WHERE id = 1")
    c.close()


def test_audit_chain_detects_tampering(tmp_path):
    """Bypassing the triggers must still be detectable."""
    from yelda.db import init_schema

    db = tmp_path / "audit3.db"
    c = connect(db)
    init_schema(c)
    for i in range(3):
        record(c, officer_code="X", officer_rank="SP", station_code="ULS",
               query_text=f"q{i}", query_language="en", response_type="VALUE")
    c.execute("DROP TRIGGER audit_log_no_update")
    c.execute("UPDATE audit_log SET query_text = 'tampered' WHERE id = 2")
    c.commit()
    result = verify_chain(c)
    assert result["intact"] is False
    assert result["broken_at_id"] == 2
    c.close()
