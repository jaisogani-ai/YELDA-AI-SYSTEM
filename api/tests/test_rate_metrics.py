"""Rate metrics, denominators, and the no-mappable-counts rule.

The claim these tests defend: YELDA never shades a map by a raw crime count.

Counts encode where police record, not where crime happens. Over-policed areas
generate more records, are flagged high-risk, and receive more patrols. A
choropleth of counts closes that loop and calls the result a hotspot. Every test
here fails if that becomes possible again.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from yelda.db import connect_ro
from yelda.population import (
    DEFAULT_ERROR_BAND_PCT,
    DIVERGENCE_THRESHOLD_PCT,
    MIN_POPULATION_FOR_RATE,
    cell_rates,
    classify_urbanisation,
    compute_rate,
    urbanisation_correlation,
)
from yelda.semantic.resolver import load_layer
from yelda.semantic.validate import _is_mappable, validate

# The Next.js client lives at the repository root, so its source is app/,
# components/ and lib/ rather than a single web/ tree. Scanning the root
# itself would drag in node_modules, .next and the exported client/.
REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIRS = [REPO_ROOT / d for d in ("app", "components", "lib")]


def _web_glob(*patterns: str) -> list[Path]:
    return [p for d in WEB_DIRS if d.exists()
            for pat in patterns for p in d.rglob(pat)]


@pytest.fixture(scope="module")
def conn():
    c = connect_ro()
    yield c
    c.close()


# --- the semantic-layer rule ----------------------------------------------

def test_semantic_layer_validates_clean():
    """The whole rule set, run as CI. Empty means shippable."""
    violations = validate()
    assert not violations, "\n".join(str(v) for v in violations)


def test_no_mappable_metric_lacks_a_denominator():
    for m in load_layer()["metrics"]:
        if _is_mappable(m):
            assert m.get("denominator"), \
                f"{m['name']} is mappable with no population denominator"
            assert m.get("min_denominator"), \
                f"{m['name']} is mappable with no minimum-denominator floor"


def test_count_metrics_are_explicitly_not_mappable():
    """A count may be tabulated by station. It may never be shaded onto a map."""
    for m in load_layer()["metrics"]:
        if m.get("aggregation") == "count":
            assert m.get("mappable") is False, (
                f"{m['name']} is a count and does not declare mappable: false. "
                f"Counts are tabular only."
            )


def test_adding_a_mappable_count_fails_validation():
    """The rule must actually bite, not merely be satisfied by current data."""
    layer = load_layer()
    poisoned = {
        **layer,
        "metrics": layer["metrics"] + [{
            "name": "cases.hotspot_count", "label": "Hotspot count",
            "label_kn": "x", "owner": "test", "aggregation": "count",
            "kind": "rate", "spatial": True, "mappable": True,
            "sql": "COUNT(*)", "base": "fir", "grain": "cell",
            "caveat": "x", "dimensions": ["station"],
        }],
    }
    violations = validate(poisoned)
    assert any(v.rule.startswith("R1") for v in violations), \
        "a mappable raw count passed validation"


def test_protected_attribute_as_predictor_fails_validation():
    """Caste, religion and community may measure equity. Never predict crime."""
    layer = load_layer()
    poisoned = {
        **layer,
        "metrics": layer["metrics"] + [{
            "name": "predict.by_caste", "label": "Crime by caste share",
            "label_kn": "x", "owner": "test", "aggregation": "ratio",
            "role": "predictor", "sql": "x", "base": "fir", "grain": "case",
            "caveat": "x", "synonyms_en": ["caste composition"],
        }],
    }
    violations = validate(poisoned)
    assert any(v.rule == "R2-protected-attribute" for v in violations)


def test_protected_attribute_is_permitted_as_an_equity_measure():
    """Disparity in police response across jurisdictions is a legitimate metric."""
    layer = load_layer()
    permitted = {
        **layer,
        "metrics": layer["metrics"] + [{
            "name": "equity.chargesheet_disparity",
            "label": "Chargesheet-rate disparity", "label_kn": "x",
            "owner": "test", "aggregation": "ratio", "role": "equity_measure",
            "sql": "x", "base": "fir", "grain": "case", "caveat": "x",
            "synonyms_en": ["sc st chargesheet disparity"],
        }],
    }
    assert not [v for v in validate(permitted) if v.rule == "R2-protected-attribute"]


# --- the UI rule -----------------------------------------------------------

def test_no_choropleth_binds_to_a_raw_count():
    """No map layer in the UI may take a count field as its colour scale."""
    if not any(d.exists() for d in WEB_DIRS):
        pytest.skip("no client tree")
    banned = re.compile(
        r"(choropleth|fillColor|colorScale|densityFill)[^;\n]{0,80}"
        r"(count|incidents|cases\.registered|cases\.pending)",
        re.IGNORECASE)
    for path in _web_glob("*.tsx", "*.ts"):
        if "node_modules" in str(path):
            continue
        hit = banned.search(path.read_text())
        assert hit is None, \
            f"{path.name} binds a map colour scale to a raw count: {hit.group(0)}"


# --- rate arithmetic -------------------------------------------------------

def test_rate_is_incidents_per_thousand_modelled_residents():
    r = compute_rate(50, 10_000)
    assert r.value == 5.0
    assert r.suppressed is False


def test_every_rate_carries_an_interval():
    """A point estimate with no interval is a bug."""
    r = compute_rate(50, 10_000)
    assert r.low is not None and r.high is not None
    assert r.low < r.value < r.high


def test_interval_widens_as_the_count_falls():
    """Three incidents is not a reliable rate however good the population is."""
    big = compute_rate(500, 100_000)
    small = compute_rate(5, 1_000)
    big_w = (big.high - big.low) / big.value
    small_w = (small.high - small.low) / small.value
    assert small_w > big_w * 2, "small-n uncertainty is not being propagated"


def test_denominator_error_makes_the_interval_asymmetric():
    """A population UNDERestimate inflates the rate. The bounds must cross."""
    r = compute_rate(100, 10_000, error_band_pct=25.0)
    assert r.high - r.value > r.value - r.low


def test_low_population_cells_are_suppressed_not_shown():
    r = compute_rate(2, MIN_POPULATION_FOR_RATE - 1)
    assert r.suppressed is True
    assert r.value is None, "a suppressed cell must not carry a rate at all"
    assert "below" in (r.suppression_reason or "")


def test_suppression_floor_cannot_be_lowered_below_the_constant(conn):
    """The floor is a constant, not an API-tunable knob."""
    out = cell_rates(conn)
    assert out["min_population_for_rate"] == MIN_POPULATION_FOR_RATE
    for c in out["cells"]:
        assert c["population_modelled"] >= MIN_POPULATION_FOR_RATE


# --- honesty about what population is --------------------------------------

def test_population_is_labelled_modelled_never_observed():
    r = compute_rate(10, 5_000)
    d = r.to_dict()
    assert d["denominator_label"] == "modelled residential population"
    assert "population_modelled" in d
    assert "population" not in d, \
        "a bare 'population' key invites reading a model as an observation"


def test_no_function_reports_live_occupancy():
    """Live headcount is not a capability of this system."""
    import yelda.population as pop

    banned = re.compile(r"(live_occupancy|current_crowd|headcount|people_now|"
                        r"crowd_size|occupancy_now)", re.IGNORECASE)
    assert banned.search(Path(pop.__file__).read_text()) is None


def test_two_population_models_are_carried_and_divergence_is_flagged(conn):
    rows = conn.execute(
        "SELECT pop_primary, pop_secondary, divergence_pct, confidence, "
        "error_band_pct FROM population_cell"
    ).fetchall()
    assert rows, "no population cells seeded"
    for r in rows:
        expected = "low" if r["divergence_pct"] > DIVERGENCE_THRESHOLD_PCT else "high"
        assert r["confidence"] == expected, "divergence not driving confidence"
        if r["confidence"] == "low":
            assert r["error_band_pct"] > DEFAULT_ERROR_BAND_PCT, \
                "a low-confidence cell must carry a wider band, not just a label"


def test_low_confidence_cells_exist_in_the_seed(conn):
    """A demo where two population models always agree teaches the wrong lesson."""
    n = conn.execute(
        "SELECT COUNT(*) FROM population_cell WHERE confidence = 'low'"
    ).fetchone()[0]
    assert n > 0, "no divergent cells — model disagreement is not being shown"


# --- urbanisation ----------------------------------------------------------

@pytest.mark.parametrize("now,prev,expected", [
    (10_000, 9_800, "stable_rural"),
    (10_000, 5_000, "rapid_growth"),
    (200_000, 195_000, "stable_urban"),
    (200_000, 100_000, "densifying"),
])
def test_urbanisation_classification(now, prev, expected):
    assert classify_urbanisation(now, prev) == expected


def test_urbanisation_correlation_states_it_is_not_causal(conn):
    out = urbanisation_correlation(conn)
    assert out["caveat"] == "Association only; not a causal claim."
    assert out["confounders_not_controlled"], \
        "a correlation shipped with no named confounders is a causal claim in disguise"
    for row in out["by_class"]:
        assert "rate" in row and "rate_low" in row


def test_cell_rates_never_headlines_a_count(conn):
    out = cell_rates(conn)
    assert out["headline_metric"] == "incidents per 1,000 modelled residents"
    assert out["why_not_counts"]
    # The raw count is available per cell, but under a name that cannot be
    # mistaken for the headline figure.
    assert all("incidents" in c for c in out["cells"][:5])


def test_every_vocabulary_entry_in_the_layer_is_a_string():
    """A YAML flow-sequence comma trap, guarded.

    layer.yaml writes synonyms as flow sequences: [a, b, c]. An unquoted entry
    containing a comma — "rate per 1,000" — silently splits into "rate per 1"
    and "000", and "000" parses as the INTEGER 0. That integer reaches
    normalise(), which calls .strip() on it, and every question in the system
    raises AttributeError. One unquoted thousands separator takes down the whole
    resolver, and the layer still parses as valid YAML.
    """
    from yelda.semantic.resolver import load_layer

    layer = load_layer()
    fields = ("synonyms_en", "synonyms_kn", "synonyms_jargon",
              "patterns_en", "patterns_kn", "nearest")
    offenders = []
    for section in ("metrics", "dimensions", "entities", "refusals"):
        for item in layer.get(section) or []:
            for field in fields:
                for entry in item.get(field) or []:
                    if not isinstance(entry, str):
                        offenders.append((section, item.get("name") or item.get("code"),
                                          field, entry))
            for canonical, aliases in (item.get("values") or {}).items():
                if not isinstance(canonical, str):
                    offenders.append((section, item.get("name"), "values-key", canonical))
                for entry in aliases or []:
                    if not isinstance(entry, str):
                        offenders.append((section, item.get("name"), "values", entry))
    assert not offenders, (
        f"non-string vocabulary entries (quote any value containing a comma): "
        f"{offenders}"
    )
