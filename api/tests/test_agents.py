"""Supervisor, VER, and replay.

The load-bearing test in this file is `test_ver_detects_a_real_disagreement`.
Without it, "the verifier agrees" means only that the verifier exists — a
verifier that can never disagree is worse than none, because it manufactures
confidence.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from yelda import agents
from yelda.agents import CONTRACTS, Status, Verdict
from yelda.db import connect, connect_ro, init_schema
from yelda.seed import seed

NOW = datetime(2026, 7, 26, 11, 0, 0)


@pytest.fixture(scope="module")
def conn():
    c = connect_ro()
    yield c
    c.close()


@pytest.fixture(scope="module")
def fir_id(conn):
    return conn.execute(
        """SELECT ci.fir_id FROM clock_instance ci
           WHERE ci.state = 'breached' AND ci.satisfied_at IS NULL
           GROUP BY ci.fir_id HAVING COUNT(*) >= 1 LIMIT 1"""
    ).fetchone()[0]


# --- contracts -------------------------------------------------------------

def test_every_agent_declares_a_contract():
    for key, _fn in agents.AGENTS:
        c = CONTRACTS[key]
        assert c.inputs and c.outputs, f"{key} declares no interface"
        assert c.tools, f"{key} declares no tool allowance"
        assert c.max_ms > 0 and c.max_rows > 0, f"{key} has no budget"


def test_contract_is_reported_in_the_ledger(conn, fir_id):
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    for e in result["entries"]:
        assert e["contract"], f"{e['initials']} did not report its contract"
        assert "max_ms" in e["contract"]


def test_budget_overrun_cancels_visibly(conn, fir_id, monkeypatch):
    """An over-budget agent is cancelled and says so. It is never silently kept."""
    tight = CONTRACTS["LNK"].__class__(
        **{**CONTRACTS["LNK"].__dict__, "max_ms": 0}
    )
    monkeypatch.setitem(CONTRACTS, "LNK", tight)
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    lnk = next(e for e in result["entries"] if e["initials"] == "LNK")
    assert lnk["status"] == Status.CANCELLED
    assert "budget exceeded" in lnk["concluded"]
    assert lnk["claims"] == {}, "a cancelled agent must not carry claims forward"


def test_failed_agent_is_reported_never_fabricated(conn, fir_id, monkeypatch):
    def explode(*_a, **_k):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(agents, "AGENTS",
                        [("GEO", explode)] + [a for a in agents.AGENTS if a[0] != "GEO"])
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    geo = next(e for e in result["entries"] if e["initials"] == "GEO")
    assert geo["status"] == Status.FAILED
    assert "failed" in geo["concluded"].lower()
    assert geo["finding_count"] == 0
    # The chain still returns; partial failure is normal.
    assert any(e["initials"] == "VER" for e in result["entries"])


# --- VER -------------------------------------------------------------------

def test_ver_runs_over_every_agent(conn, fir_id):
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    non_ver = [e for e in result["entries"] if e["initials"] != "VER"]
    for e in non_ver:
        assert e["verification"] is not None, f"{e['initials']} was not verified"
        assert e["verification"]["verdict"] in {
            Verdict.AGREE, Verdict.DISAGREE, Verdict.CANNOT_VERIFY}


def test_ver_detects_a_real_disagreement(tmp_path):
    """Corrupt a denormalised column and confirm VER catches it.

    The clock agent trusts `clock_instance.state`. VER recomputes breaches from
    `effective_due_at`. Flipping the stored column to a value the dates do not
    support is exactly the stale-denormalisation bug VER exists to catch — and
    it is invisible to every other part of the system.
    """
    db = tmp_path / "ver.db"
    seed(db, fir_count=300, verbose=False)

    w = connect(db)
    target = w.execute(
        """SELECT fir_id FROM clock_instance
           WHERE state = 'breached' AND satisfied_at IS NULL LIMIT 1"""
    ).fetchone()[0]
    # Lie: mark every live clock on this case 'clear' without moving the dates.
    w.execute(
        "UPDATE clock_instance SET state = 'clear' "
        "WHERE fir_id = ? AND satisfied_at IS NULL", (target,),
    )
    w.commit()
    w.close()

    ro = connect_ro(db)
    try:
        result = agents.run_case_review(ro, target, NOW, persist=False)
        clk = next(e for e in result["entries"] if e["initials"] == "CLK")
        assert clk["verification"]["verdict"] == Verdict.DISAGREE, (
            "VER failed to detect a stale status column — the verifier is "
            "decorative"
        )
        assert result["verification"]["disagree"] >= 1
        assert result["verification"]["conflicts"], "conflict not surfaced"

        ver = next(e for e in result["entries"] if e["initials"] == "VER")
        assert "disagreement" in ver["concluded"].lower()
        assert ver["rule_weight"] == 3, "a disagreement must raise ledger salience"
    finally:
        ro.close()


def test_ver_says_cannot_verify_rather_than_rubber_stamping(conn, fir_id):
    """SIM has no second derivation. VER must decline, not agree by default."""
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    sim = next(e for e in result["entries"] if e["initials"] == "SIM")
    assert sim["verification"]["verdict"] == Verdict.CANNOT_VERIFY


# --- determinism -----------------------------------------------------------

def test_replay_reproduces_byte_identically(conn, fir_id):
    first = agents.run_case_review(conn, fir_id, NOW, persist=True)
    result = agents.replay(conn, first["chain_id"], NOW)
    assert result["reproduced"] is True
    assert result["original_hash"] == result["replayed_hash"]


def test_two_runs_of_the_same_case_agree(conn, fir_id):
    a = agents.run_case_review(conn, fir_id, NOW, persist=False)
    b = agents.run_case_review(conn, fir_id, NOW, persist=False)
    assert a["result_hash"] == b["result_hash"]


def test_agent_chain_is_append_only(conn, fir_id, tmp_path):
    db = tmp_path / "chain.db"
    c = connect(db)
    init_schema(c)
    # fir_id NULL: this test is about the append-only trigger, not the FK.
    c.execute("INSERT INTO agent_chain VALUES (?,?,?,?,?,?,?,?)",
              ("chain_x", None, None, NOW.isoformat(), 5, 1, "[]", "sha256:x"))
    c.commit()
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE agent_chain SET result_hash = 'tampered'")
    c.close()


# --- the hard guard --------------------------------------------------------

def test_no_agent_returns_a_person_level_value(conn, fir_id):
    """No agent output may carry a score, rank or risk for a person."""
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    forbidden = {"risk", "threat", "propensity", "dangerous", "recidivism"}
    for e in result["entries"]:
        for key in e["claims"]:
            assert not any(f in key.lower() for f in forbidden), \
                f"{e['initials']} claims {key}"
        # A-1 / V-1 handles must not appear in any conclusion.
        assert " A-" not in e["concluded"], f"{e['initials']} names a party"
        assert " V-" not in e["concluded"], f"{e['initials']} names a party"


def test_sim_reports_a_base_rate_not_a_forecast(conn, fir_id):
    result = agents.run_case_review(conn, fir_id, NOW, persist=False)
    sim = next(e for e in result["entries"] if e["initials"] == "SIM")
    if sim["status"] != Status.OK or not sim["claims"]:
        pytest.skip("SIM had nothing to compare in this fixture")
    assert "base rate" in sim["concluded"].lower() or "no comparable" in sim["concluded"].lower()
    assert "will" not in sim["concluded"].lower(), "SIM must not phrase a prediction"
