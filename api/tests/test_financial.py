"""PS1 §7 financial link analysis: motifs, and the scope gate.

The load-bearing tests are the scope-gate ones. A financial analysis engine that
can be run without a case is a surveillance tool; the same engine gated to a
case is an investigation tool. The gate is the entire ethical difference.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from yelda.api import app
from yelda.db import connect_ro
from yelda.engines.financial import detect_motifs

NOW = datetime(2026, 7, 26, 11, 0, 0)


@pytest.fixture(scope="module")
def conn():
    c = connect_ro()
    yield c
    c.close()


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def _case_with(conn, motif: str) -> int | None:
    for r in conn.execute(
        "SELECT DISTINCT fir_id FROM financial_account ORDER BY fir_id"):
        result = detect_motifs(conn, r["fir_id"])
        if any(m["motif"] == motif for m in result["motifs"]):
            return r["fir_id"]
    return None


# --- the scope gate --------------------------------------------------------

def test_financial_endpoint_requires_a_purpose(client):
    """No financial query without a documented purpose of access."""
    r = client.get("/cases/10/financial")
    assert r.status_code == 422, "purpose must be mandatory"


def test_financial_endpoint_requires_a_case_id():
    """There is no financial route that is not scoped to a case.

    Enforced by inspecting the route table: every path containing 'financial'
    that returns motif data must carry {fir_id}.
    """
    for route in app.routes:
        path = getattr(route, "path", "")
        if "financial" in path and "motif" not in path:
            # /financial/thresholds is config, not case data — allowed.
            if path.endswith("/thresholds"):
                continue
            assert "{fir_id}" in path, \
                f"financial route {path} is not scoped to a case"


def test_no_scan_all_accounts_function_exists():
    """The module must have no entry point that ignores case scope."""
    import inspect

    import yelda.engines.financial as fin

    for name, obj in vars(fin).items():
        if name.startswith("_") or not callable(obj) or not inspect.isfunction(obj):
            continue
        sig = inspect.signature(obj)
        if "fir_id" in sig.parameters or name in {"seed_thresholds"}:
            continue
        # A public function touching accounts must be case-scoped.
        src = inspect.getsource(obj)
        assert "financial_account" not in src or "fir_id" in src, \
            f"{name} queries accounts without a case scope"


# --- motifs ----------------------------------------------------------------

def test_fan_in_is_detected(conn):
    fid = _case_with(conn, "fan_in")
    assert fid is not None, "no fan-in case in the seed"
    m = next(x for x in detect_motifs(conn, fid)["motifs"] if x["motif"] == "fan_in")
    assert len(m["accounts"]) >= 5           # 4 sources + hub, at least
    assert m["transaction_ids"]
    assert "fan_in.min_sources" in m["threshold_fired"]


def test_layering_chain_is_detected(conn):
    fid = _case_with(conn, "layering")
    assert fid is not None
    m = next(x for x in detect_motifs(conn, fid)["motifs"] if x["motif"] == "layering")
    assert len(m["accounts"]) >= 4           # 3 hops = 4 nodes
    assert "→" in m["explanation"]


def test_cycle_is_detected(conn):
    fid = _case_with(conn, "cycle")
    assert fid is not None
    m = next(x for x in detect_motifs(conn, fid)["motifs"] if x["motif"] == "cycle")
    assert "returned to origin" in m["explanation"]


def test_pass_through_is_detected(conn):
    fid = _case_with(conn, "pass_through")
    assert fid is not None
    m = next(x for x in detect_motifs(conn, fid)["motifs"] if x["motif"] == "pass_through")
    assert m["transaction_ids"]


# --- every detection is explainable and evidenced --------------------------

def test_every_motif_carries_evidence_and_threshold(conn):
    for r in conn.execute("SELECT DISTINCT fir_id FROM financial_account"):
        for m in detect_motifs(conn, r["fir_id"])["motifs"]:
            assert m["explanation"], "a motif with no plain-English explanation"
            assert m["transaction_ids"], "a motif with no constituent transactions"
            assert m["accounts"], "a motif with no accounts"
            assert "=" in m["threshold_fired"], "a motif with no stated threshold"


def test_thresholds_are_data_with_a_reviewer(conn):
    rows = conn.execute("SELECT * FROM motif_threshold").fetchall()
    assert rows, "no thresholds seeded"
    for r in rows:
        assert r["last_reviewed_by"], f"{r['motif']} has no reviewer"


# --- no person, and no holder identity -------------------------------------

def test_accounts_are_pseudonymous(conn):
    cols = {r["name"].lower() for r in conn.execute("PRAGMA table_info(financial_account)")}
    forbidden = {"holder_name", "name", "account_number", "ifsc", "balance",
                 "pan", "aadhaar", "mobile"}
    assert not (cols & forbidden), \
        f"financial_account stores holder identity: {cols & forbidden}"


def test_no_account_handle_leaks_a_real_number(conn):
    for r in conn.execute("SELECT handle FROM financial_account LIMIT 50"):
        assert r["handle"].startswith("ACC-"), \
            f"account handle looks like a real number: {r['handle']}"
