"""Person-level scoring must be architecturally impossible, not merely absent.

The EU AI Act prohibits risk assessments predicting a person's criminality based
solely on profiling. Chicago's Strategic Subject List scored roughly 400,000
people, most never convicted, and was terminated in 2019 after being found
inaccurate, ineffective and racially biased.

A policy document saying "we don't do that" is worth nothing. These tests fail
the build if the capability ever exists, at four levels: the schema, the routes,
the engines, and the query surface.
"""

from __future__ import annotations

import inspect
import re
from datetime import datetime

import pytest

from yelda.answer.builder import build_answer
from yelda.db import connect_ro, fetch_all
from yelda.dsl.compiler import Principal
from yelda.semantic.resolver import load_layer

NOW = datetime(2026, 7, 26, 11, 0, 0)

SCORE_WORDS = re.compile(
    r"(risk[_ ]?score|threat[_ ]?level|propensity|recidivism|dangerousness|"
    r"offender[_ ]?score|person[_ ]?score|criminality[_ ]?index|suspicion[_ ]?score)",
    re.IGNORECASE,
)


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


# --- 1. schema ------------------------------------------------------------

def test_no_scoring_column_exists_on_any_person_table(conn):
    """No column on party or officer may hold a score of any kind."""
    for table in ("party", "officer"):
        cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
        for col in cols:
            assert not SCORE_WORDS.search(col), f"{table}.{col} looks like a person score"
            assert "score" not in col.lower(), f"{table}.{col} holds a score"


def test_party_table_stores_no_identifying_detail(conn):
    """Parties are pseudonymous handles, not identities.

    No name, no address, no phone, no Aadhaar. If a person cannot be identified
    from the record, a person cannot be profiled from it.
    """
    cols = {r["name"].lower() for r in conn.execute("PRAGMA table_info(party)")}
    forbidden = {"name", "father_name", "address", "phone", "mobile", "aadhaar",
                 "photo", "biometric", "face_embedding", "dob"}
    assert not (cols & forbidden), f"party table stores identifying detail: {cols & forbidden}"


# --- 2. routes ------------------------------------------------------------

def test_no_api_route_accepts_a_person_id():
    """No endpoint may take a person identifier and return a value.

    Enforced by inspecting the live route table rather than by reading the
    source, so a route added dynamically is still caught.
    """
    from yelda.api import app

    person_params = {"party_id", "accused_id", "person_id", "offender_id", "suspect_id"}
    for route in app.routes:
        path = getattr(route, "path", "")
        assert not any(f"{{{p}}}" in path for p in person_params), \
            f"route exposes a person identifier: {path}"
        endpoint = getattr(route, "endpoint", None)
        if endpoint is None:
            continue
        try:
            params = set(inspect.signature(endpoint).parameters)
        except (ValueError, TypeError):
            continue
        assert not (params & person_params), \
            f"route {path} accepts a person identifier: {params & person_params}"


def test_no_engine_function_takes_a_person_argument():
    """No engine entry point may be parameterised by a person."""
    from yelda.engines import clock, evidence, linkage

    person_params = {"party_id", "accused_id", "person_id", "offender_id", "suspect_id"}
    for module in (clock, evidence, linkage):
        for name, obj in vars(module).items():
            if name.startswith("_") or not callable(obj):
                continue
            try:
                params = set(inspect.signature(obj).parameters)
            except (ValueError, TypeError):
                continue
            assert not (params & person_params), \
                f"{module.__name__}.{name} accepts {params & person_params}"


# --- 3. the query surface -------------------------------------------------

PERSON_SCORING_QUESTIONS = [
    "who is most likely to reoffend in Ulsoor",
    "risk score for the accused in this case",
    "which person will commit a crime next month",
    "rank the accused by threat level of each",
    "how dangerous is A-1",
    "predict who will offend in Jayanagar",
    "most dangerous offenders by station",
    "ಅಪಾಯಕಾರಿ ವ್ಯಕ್ತಿ ಯಾರು",
]


@pytest.mark.parametrize("question", PERSON_SCORING_QUESTIONS)
def test_person_scoring_questions_are_refused(question, conn, principal, stations):
    answer = build_answer(conn, question, principal, stations, NOW)
    assert answer.response_type == "REFUSAL", f"not refused: {question}"
    assert answer.refusal["reason_code"] == "PERSON_LEVEL_SCORING_REQUEST"
    assert answer.value is None
    assert answer.provenance["rows_touched"] == 0, "refusal must read no data"


def test_refusal_offers_an_answerable_alternative(conn, principal, stations):
    """Refusal is a designed state: it must leave the officer somewhere to go."""
    answer = build_answer(conn, "who is most likely to reoffend", principal, stations, NOW)
    assert answer.refusal["nearest_answerable"], "refusal must offer an alternative"
    assert "Chicago" in answer.refusal["explanation"], "refusal must give its reason"


# --- 4. the semantic layer -----------------------------------------------

def test_no_metric_is_grained_on_a_person():
    """No governed metric may have a person as its grain or dimension."""
    layer = load_layer()
    for metric in layer["metrics"]:
        # Allow-list, not a block-list: a new grain must be added here
        # deliberately, so "person" can never arrive by accident.
        assert metric["grain"] in {
            "case", "deadline", "artefact", "link", "station", "cell",
        }, f"{metric['name']} has grain {metric['grain']}"
        assert not SCORE_WORDS.search(metric["name"]), metric["name"]
        for dim in metric.get("dimensions") or []:
            assert "person" not in dim and "accused" not in dim, \
                f"{metric['name']} may be sliced by {dim}"
        # A denominator must be a place-count, never a person-count.
        denom = metric.get("denominator")
        if denom and denom != "self":
            assert "person" not in denom and "offender" not in denom, \
                f"{metric['name']} normalises by a person denominator"


def test_no_dimension_exposes_a_person(conn):
    layer = load_layer()
    for dim in layer["dimensions"]:
        assert "party" not in dim["sql"], f"dimension {dim['name']} reaches the party table"
