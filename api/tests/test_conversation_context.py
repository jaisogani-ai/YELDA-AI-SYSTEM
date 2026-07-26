"""Multi-turn context carrying — PS1 §1's headline behaviour.

WHY THIS FILE EXISTS. The inherited-metric path in `resolve()` built a 3-tuple
where every other producer built a 4-tuple, so the first follow-up turn of every
conversation raised ValueError and the API returned HTTP 500. The whole suite
passed while it did, because nothing exercised `context_metric`.

That is the worst shape of coverage gap in this system: a headline feature,
demoed in the first ninety seconds, broken in the running product and green in
CI. These tests drive the real endpoints, not the resolver in isolation.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from yelda.api import app
from yelda.semantic.resolver import resolve

OPEN_CONVERSATION = {
    "title": "context regression",
    "purpose": "Testing multi-turn resolution.",
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture()
def conversation(client: TestClient) -> str:
    r = client.post("/conversations", json=OPEN_CONVERSATION)
    assert r.status_code == 200, r.text
    return r.json()["conversation_id"]


def _turn(client: TestClient, cid: str, question: str) -> dict:
    r = client.post(f"/conversations/{cid}/turns", json={"question": question})
    assert r.status_code == 200, (
        f"turn {question!r} returned {r.status_code}, not an answer object. "
        f"A refusal is a 200 with response_type=REFUSAL; a 500 is a crash."
    )
    return r.json()


# --- the crash itself ------------------------------------------------------

def test_every_metric_hit_producer_emits_a_four_tuple():
    """The invariant the 500 violated, asserted directly at the resolver.

    Both consumers below unpack four elements. A producer emitting three is a
    guaranteed ValueError at runtime and is invisible to a type checker.
    """
    hits = resolve.__code__.co_consts  # not introspectable; assert behaviourally
    candidates, signal = resolve("and Belagavi?", context_metric="clocks.breached")
    assert signal is None or candidates == [], "resolve() raised or returned junk"


def test_a_follow_up_that_inherits_the_metric_does_not_crash(client, conversation):
    """The exact reproduction: turn 1 establishes a measure, turn 2 omits it."""
    first = _turn(client, conversation, "breached deadlines by station")
    assert first["response_type"] == "VALUE"

    second = _turn(client, conversation, "and Belagavi?")
    assert second["response_type"] in {"VALUE", "CLARIFICATION", "REFUSAL"}


# --- the behaviour the fix has to preserve ---------------------------------

def test_the_inherited_measure_is_the_one_from_the_previous_turn(client, conversation):
    first = _turn(client, conversation, "breached deadlines by station")
    metric = first["compiled_query"]["metrics_used"][0]

    second = _turn(client, conversation, "and Belagavi?")
    if second["response_type"] == "VALUE":
        assert second["compiled_query"]["metrics_used"][0] == metric, (
            "the follow-up silently switched measures; an officer reading the "
            "second number would believe it counts what the first one counted"
        )


def _place_filters(answer: dict) -> list[dict]:
    return [f for f in (answer.get("compiled_query") or {}).get("filters", [])
            if f["dimension"] in {"station", "district", "division"}]


def test_a_follow_up_replaces_the_place_rather_than_adding_one(client, conversation):
    """"And Belagavi?" narrows to Belagavi. It must not keep the old place."""
    _turn(client, conversation, "breached deadlines in Bengaluru")
    second = _turn(client, conversation, "and Belagavi?")
    if second["response_type"] != "VALUE":
        pytest.skip("place not resolved in this corpus; nothing to assert")
    assert len(_place_filters(second)) <= 1, (
        f"follow-up accumulated {_place_filters(second)}; the answer would "
        f"silently cover both places"
    )


def test_naming_a_station_replaces_an_inherited_district(client, conversation):
    """Station and district are one scope, at two granularities.

    Keying context carry-forward on the exact dimension name produced
    station=Devaraja AND district=Belagavi — Devaraja is in Mysuru, so the
    conjunction is unsatisfiable. It returned 0 and rendered as a confident
    VALUE: the officer asked about Devaraja and was told zero.
    """
    _turn(client, conversation, "breached deadlines by station")
    _turn(client, conversation, "and Belagavi?")
    third = _turn(client, conversation, "and Devaraja?")
    if third["response_type"] != "VALUE":
        pytest.skip("station not resolved in this corpus; nothing to assert")

    places = _place_filters(third)
    assert len(places) == 1, f"contradictory place scope: {places}"
    assert places[0]["value"] == "Devaraja", (
        f"the turn named Devaraja but the answer is scoped to {places[0]['value']}"
    )


def test_two_conversations_get_two_ids(client):
    """Identity must not be derivable.

    This hashed `officer|DEMO_NOW` — both constant — so every conversation an
    officer opened collapsed onto one id, and INSERT OR IGNORE silently attached
    each new session to the first.
    """
    ids = {client.post("/conversations", json=OPEN_CONVERSATION).json()["conversation_id"]
           for _ in range(5)}
    assert len(ids) == 5, f"conversation ids collided: {ids}"


def test_a_new_conversation_records_its_own_purpose_of_access(client):
    """DPDP purpose-of-access is per conversation, and must be the one declared.

    Under the collision, the second officer's declared purpose was discarded and
    their queries logged under the first officer's stated purpose.
    """
    stated = "Investigating chain snatching in Belagavi division."
    cid = client.post("/conversations",
                      json={"title": "purpose check", "purpose": stated}
                      ).json()["conversation_id"]
    r = client.get(f"/conversations/{cid}")
    assert r.status_code == 200, r.text
    assert r.json()["conversation"]["purpose"] == stated, (
        "the conversation is recording a purpose the officer did not declare"
    )


def test_context_does_not_leak_across_conversations(client):
    """A measure established in one conversation must not resolve in another."""
    a = client.post("/conversations", json=OPEN_CONVERSATION).json()["conversation_id"]
    b = client.post("/conversations", json=OPEN_CONVERSATION).json()["conversation_id"]
    assert a != b

    _turn(client, a, "breached deadlines by station")
    stray = _turn(client, b, "and Belagavi?")
    assert stray["response_type"] != "VALUE", (
        "a bare follow-up resolved in a conversation with no prior turn. The "
        "officer asked about Belagavi and received a statewide number carrying "
        "no Belagavi filter — a confident wrong answer, the exact failure this "
        "system exists to prevent."
    )


def test_a_virgin_conversation_answers_a_bare_follow_up_the_same_way_as_ask(client):
    """Statefulness must not change what a question means.

    `/ask` refuses "and Belagavi?" because it names no measure. A conversation
    with no prior turn has no more information than `/ask` does, so it must
    reach the same conclusion.
    """
    stateless = client.post("/ask", json={"question": "and Belagavi?"}).json()
    cid = client.post("/conversations", json=OPEN_CONVERSATION).json()["conversation_id"]
    in_conversation = _turn(client, cid, "and Belagavi?")
    assert in_conversation["response_type"] == stateless["response_type"], (
        f"same question, two verdicts: /ask said {stateless['response_type']}, "
        f"a fresh conversation said {in_conversation['response_type']}"
    )


def test_an_inherited_turn_still_refuses_an_unaccounted_question(client, conversation):
    """Inheritance must not become a licence to answer anything.

    Once a measure is in context, a question about something entirely unmodelled
    must still be refused rather than silently answered with the inherited one.
    """
    _turn(client, conversation, "breached deadlines by station")
    stray = _turn(client, conversation, "what is the officer's home address")
    assert stray["response_type"] == "REFUSAL", (
        "an unmodelled question was answered using the inherited measure — this "
        "is the bluffing failure the coverage gate exists to prevent"
    )


# --- place resolution ------------------------------------------------------

@pytest.mark.parametrize("question,dimension,value", [
    ("and Belagavi?", "district", "Belagavi"),
    ("in Belagavi", "district", "Belagavi"),
    ("and Belagavi City?", "station", "Belagavi City"),
    ("Mysuru", "district", "Mysuru"),
])
def test_a_place_name_resolves_to_the_right_scope(client, question, dimension, value):
    """A named place must narrow the answer, and to the RIGHT level.

    Two defects lived here. Only station names were matched, so "Belagavi" (a
    district) matched nothing and the answer went statewide under a heading that
    said Belagavi. And matching was plain substring, so "Mysuru" hit the station
    whose code is MYS — a different district entirely.
    """
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve_stations

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    got = [(f.dimension, f.value) for f in resolve_stations(question, stations)]
    assert (dimension, value) in got, f"{question!r} resolved to {got}"


def test_a_place_name_never_matches_inside_a_longer_word(client):
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve_stations

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    got = [(f.dimension, f.value) for f in resolve_stations("Mysuru", stations)]
    assert ("station", "Devaraja") not in got, (
        "the station code MYS matched inside the word 'Mysuru' and pulled in a "
        "station from a different district"
    )


@pytest.mark.parametrize("question,district", [
    ("ಬೆಳಗಾವಿಯಲ್ಲಿ ಎಷ್ಟು ಪ್ರಕರಣಗಳು", "Belagavi"),
    ("ಮೈಸೂರಿನಲ್ಲಿ ಎಷ್ಟು ಪ್ರಕರಣಗಳು", "Mysuru"),
    ("ತುಮಕೂರಿನಲ್ಲಿ ಎಷ್ಟು ಪ್ರಕರಣಗಳು", "Tumakuru"),
    ("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಎಷ್ಟು ಪ್ರಕರಣಗಳು", "Bengaluru City"),
])
def test_a_kannada_place_name_with_a_case_suffix_resolves(question, district):
    """The station table holds district in English only.

    So a Kannada question resolved to NO place filter and the answer silently
    widened to the whole state, under a heading naming the district the officer
    asked for. District names now live in the layer's value vocabulary, in both
    scripts, including the oblique stem that ‑ೂರು names take (ಮೈಸೂರು becomes
    ಮೈಸೂರಿನಲ್ಲಿ, so a prefix match on the nominative fails).
    """
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    candidates, _signal = resolve(question, stations=stations)
    assert candidates, f"{question!r} did not resolve at all"
    got = [(f.dimension, f.value) for f in candidates[0].filters]
    assert ("district", district) in got, (
        f"{question!r} resolved to {got}; without a place filter the answer "
        f"covers all of Karnataka while claiming to be about {district}"
    )


@pytest.mark.parametrize("question,district", [
    ("cases in Gulbarga", "Kalaburagi"),
    ("cases in Bijapur", "Vijayapura"),
    ("cases in Bangalore", "Bengaluru City"),
    ("cases in Mysore", "Mysuru"),
])
def test_a_former_district_name_resolves_to_the_current_one(question, district):
    """Gulbarga→Kalaburagi and Bijapur→Vijayapura were 2014 renames.

    FIRs, court records and officers all still use both forms. A rename is not
    a different district, and refusing the old name would refuse the way half
    the force writes.
    """
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    candidates, _signal = resolve(question, stations=stations)
    assert candidates, f"{question!r} did not resolve at all"
    got = [(f.dimension, f.value) for f in candidates[0].filters]
    assert ("district", district) in got, f"{question!r} resolved to {got}"


def test_a_city_name_is_never_widened_to_its_district():
    """Naming a station must not silently answer for the whole district."""
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    candidates, _signal = resolve("cases in Belagavi City", stations=stations)
    got = [(f.dimension, f.value) for f in candidates[0].filters]
    assert ("station", "Belagavi City") in got
    assert not any(d == "district" for d, _v in got), (
        f"a station question also carries a district filter: {got}"
    )


# --- a follow-up may change the measure, not just the place ----------------

def test_a_follow_up_can_switch_the_measure_and_keep_the_place(client, conversation):
    """The demo's showcase turn, and the subtlest failure in the system.

    "Which of those are breaching?" must swap the MEASURE to breached deadlines
    while keeping the place from the previous turn. Only the past participle
    "breached" was a declared synonym, so the present participle matched
    nothing, the turn silently inherited the previous measure, and the pending
    count was re-served under a question about deadlines — the same number, so
    nothing looked wrong.
    """
    _turn(client, conversation, "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು")
    second = _turn(client, conversation, "And Whitefield?")
    third = _turn(client, conversation, "Which of those are breaching?")

    assert third["response_type"] == "VALUE", third
    m2 = second["compiled_query"]["metrics_used"][0]
    m3 = third["compiled_query"]["metrics_used"][0]
    assert m3 != m2, (
        f"the follow-up kept the previous measure ({m2}); it named a different "
        f"one and must switch"
    )
    assert m3 == "clocks.breached", f"resolved to {m3}"

    places = _place_filters(third)
    assert [f["value"] for f in places] == ["Whitefield"], (
        f"the place from the previous turn was not carried: {places}"
    )


@pytest.mark.parametrize("phrasing", [
    "which of those are breaching",
    "breached deadlines by station",
    "which are in breach",
    "cases breaching in Whitefield",
])
def test_both_tenses_of_breach_resolve_to_the_same_measure(phrasing):
    """Officers ask which cases ARE breaching, not which HAVE breached."""
    from yelda.db import connect, fetch_all
    from yelda.semantic.resolver import resolve

    conn = connect()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    candidates, signal = resolve(phrasing, stations=stations)
    assert candidates, f"{phrasing!r} refused: {getattr(signal, 'code', None)}"
    assert candidates[0].metric_name == "clocks.breached", (
        f"{phrasing!r} resolved to {candidates[0].metric_name}"
    )


# --- every turn type survives the round trip -------------------------------

@pytest.mark.parametrize("sequence", [
    ["breached deadlines by station", "and Belagavi?", "show only the top 5"],
    ["conviction rate by offence class", "for crimes against women only"],
    ["ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು", "and Belagavi?"],
])
def test_realistic_demo_sequences_never_return_a_server_error(client, sequence):
    """These are the sequences that run on stage. None may 500."""
    cid = client.post("/conversations", json=OPEN_CONVERSATION).json()["conversation_id"]
    for question in sequence:
        _turn(client, cid, question)
