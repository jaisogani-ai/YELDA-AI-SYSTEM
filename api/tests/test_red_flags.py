"""Standing CI guards for the safety commitments.

Each test here corresponds to a claim made in public-facing material. A claim
without a test that fails when it stops being true is marketing.
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

import pytest

from yelda.provenance import DataSource, RETENTION_POLICY, policy_report

API_ROOT = Path(__file__).resolve().parents[1] / "yelda"
# The Next.js client lives at the repository root, so its source is app/,
# components/ and lib/ rather than a single web/ tree. Scanning the root
# itself would drag in node_modules, .next and the exported client/.
REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIRS = [REPO_ROOT / d for d in ("app", "components", "lib")]


def _web_glob(*patterns: str) -> list[Path]:
    return [p for d in WEB_DIRS if d.exists()
            for pat in patterns for p in d.rglob(pat)]


def _py_files() -> list[Path]:
    return [p for p in API_ROOT.rglob("*.py") if "__pycache__" not in str(p)]


def _web_files() -> list[Path]:
    return _web_glob("*.tsx", "*.ts")


# --- 1. no facial recognition, anywhere ------------------------------------

FACE_LIBS = [
    "face_recognition", "facenet", "deepface", "dlib", "insightface",
    "mtcnn", "retinaface", "arcface", "facelib", "face_detection",
]


def test_no_face_recognition_dependency_is_importable():
    """No face-detection library may be installed or importable.

    Absence from requirements is not enough — a transitive dependency would
    still make the capability available.
    """
    for lib in FACE_LIBS:
        assert importlib.util.find_spec(lib) is None, \
            f"face recognition library is importable: {lib}"


def test_no_source_file_imports_a_face_library():
    for path in _py_files():
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                root = n.split(".")[0].lower()
                assert root not in FACE_LIBS, f"{path.name} imports {n}"


def test_no_face_or_person_bounding_box_in_the_ui():
    """Object and plate detections only. A person box is an automatic failure."""
    banned = re.compile(
        r"(faceBox|face_box|personBox|person_box|faceDetection|"
        r"drawFaceRect|identityLabel)", re.IGNORECASE)
    for path in _web_files():
        hit = banned.search(path.read_text())
        assert hit is None, f"{path.name} references {hit.group(0) if hit else ''}"


# --- 2. redaction is opaque, never reversible ------------------------------

def test_redaction_never_uses_blur_or_pixelation():
    """Blur and pixelation are computationally reversible.

    Shipping either as redaction in a police export is a security defect, not a
    style choice.
    """
    banned = re.compile(r"(filter:\s*blur|backdrop-filter:\s*blur|pixelat|mosaic)",
                        re.IGNORECASE)
    targets = _web_files() + _web_glob("*.css")
    for path in targets:
        text = path.read_text()
        for m in banned.finditer(text):
            line = text[:m.start()].count("\n") + 1
            # A comment explaining why blur is banned is allowed.
            context = text.splitlines()[line - 1]
            if context.strip().startswith(("*", "//", "/*", "#")):
                continue
            pytest.fail(f"{path.name}:{line} uses reversible redaction: {m.group(0)}")


# --- 3. one provenance vocabulary ------------------------------------------

def test_data_source_enum_is_the_only_vocabulary():
    # Allow-list. A new provenance value must be added here deliberately, so
    # a vague or flattering one ("verified", "trusted") cannot arrive quietly.
    assert {d.value for d in DataSource} == {
        "synthetic", "fixture", "cached", "live", "uploaded",
    }
    for d in DataSource:
        assert d.label and d.explanation, f"{d} has no human-readable form"


def test_every_case_bearing_endpoint_declares_provenance():
    """No route may return case data without saying where it came from."""
    from fastapi.testclient import TestClient

    from yelda.api import app

    client = TestClient(app)
    paths = [
        "/health", "/stations", "/horizon?days=14&limit=5",
        "/cases?limit=3", "/evidence/aggregate", "/linkage/communities",
    ]
    for p in paths:
        r = client.get(p)
        assert r.status_code == 200, p
        assert "data_source" in r.text, f"{p} returns data without provenance"


# --- 4. aggregate-only public-security views -------------------------------

MIN_CELL = 10


def test_crowd_density_suppresses_small_cells():
    """Cells below the threshold are suppressed, not rounded or shown faintly."""
    from yelda.geo_aggregate import density_cells

    from yelda.db import connect_ro
    conn = connect_ro()
    try:
        cells = density_cells(conn, min_count=MIN_CELL)
        for c in cells:
            assert c["count"] >= MIN_CELL, f"cell of {c['count']} was not suppressed"
            assert "fir_ids" not in c, "density cell leaks case identifiers"
            assert "lat" in c and "lon" in c
    finally:
        conn.close()


# --- 5. retention and purpose limitation -----------------------------------

def test_every_data_class_has_a_retention_rule_and_an_owner():
    for r in RETENTION_POLICY:
        assert r.basis, f"{r.data_class} states no basis"
        assert r.owner, f"{r.data_class} has no accountable owner"
        assert r.on_expiry, f"{r.data_class} does not say what happens at expiry"
        # Indefinite retention is permitted only with declared statutory
        # backing. This is the DPDP storage-limitation obligation.
        if r.retain_days is None:
            assert r.statutory_basis, \
                f"{r.data_class} retains indefinitely without statutory backing"
        else:
            assert r.retain_days > 0


def test_retention_report_states_the_dpdp_dates_correctly():
    report = policy_report()
    m = report["milestones"]
    # RESEARCH.md 2.8: these are the corrected dates.
    assert m["consent_manager_registration_opens"] == "2026-11-13"
    assert m["substantive_obligations_enforceable"] == "2027-05-13"


def test_purpose_of_access_is_required_to_open_a_conversation():
    from fastapi.testclient import TestClient

    from yelda.api import app

    client = TestClient(app)
    r = client.post("/conversations", json={"purpose": "x"})
    assert r.status_code == 422, "purpose must be validated, not merely accepted"


# --- 6. drone remains a status card ----------------------------------------

def test_drone_is_a_legal_status_card_not_a_feature():
    from fastapi.testclient import TestClient

    from yelda.api import app

    client = TestClient(app)
    body = client.get("/drone/status").json()
    assert body["live_feed"] is False
    rules = " ".join(c["rule"] + c["detail"] for c in body["constraints"]).lower()
    for required in ["visual line of sight", "400 ft", "daylight", "uin", "npnt"]:
        assert required in rules, f"drone card omits {required}"
    assert "digitalsky" in rules or "DigitalSky" in body["path_to_capability"]


# --- 7. no empty modules implying capability -------------------------------

def test_no_module_is_an_empty_stub():
    """A package with only an __init__ implies a capability that does not exist."""
    for pkg in API_ROOT.rglob("*/"):
        if "__pycache__" in str(pkg) or not (pkg / "__init__.py").exists():
            continue
        members = [p for p in pkg.glob("*.py") if p.name != "__init__.py"]
        init_body = (pkg / "__init__.py").read_text().strip()
        assert members or init_body, \
            f"{pkg.name}/ is an empty module implying capability"
