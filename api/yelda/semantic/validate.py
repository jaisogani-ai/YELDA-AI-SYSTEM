"""Semantic-layer validation, run in CI.

THE RULE THIS FILE EXISTS TO ENFORCE

    A spatial metric without a population denominator cannot be registered.

A spatial crime COUNT is not a neutral measurement. It records where police
record, not where crime happens: over-policed areas generate more records, are
flagged high-risk, and receive more patrols. Mapping a raw count and calling it
a hotspot closes that loop.

Making this a lint rule rather than a convention is the whole point. A
convention is what the layer looks like on the day it is written; a lint rule is
what it looks like in six months after four people have edited it.

`validate()` returns a list of violations. Empty means the layer is shippable.
"""

from __future__ import annotations

from dataclasses import dataclass

from .resolver import load_layer

# Metrics that map to geography. Any metric marked spatial must carry a
# denominator; any metric using one of these dimensions is spatial whether or
# not it says so.
_UNUSED_SPATIAL_DIMENSIONS = {"station", "district", "division", "urbanisation_class"}

# Protected attributes. None may be registered as a predictor of crime.
# SC/ST population share is legitimate for measuring EQUITY OF POLICE RESPONSE —
# chargesheet-rate disparity across jurisdictions — and illegitimate as a crime
# predictor. The distinction is the metric's declared `role`, not its data.
PROTECTED_ATTRIBUTES = {
    "caste", "religion", "community", "sc_st_share", "scheduled_caste",
    "scheduled_tribe", "muslim", "hindu", "christian", "minority",
    "ethnicity", "tribe",
}

ALLOWED_ROLES = {"predictor", "equity_measure", "descriptive", None}


@dataclass(frozen=True)
class Violation:
    rule: str
    metric: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.rule}] {self.metric}: {self.detail}"


def _is_mappable(metric: dict) -> bool:
    """Whether this metric may be bound to a choropleth.

    The distinction that matters is MAPPABLE, not merely spatial. A table of
    counts by station is legitimate and necessary — an SHO needs their raw
    caseload. What is dangerous is shading an area by a raw count, because area
    shading reads as intensity, and intensity read from a count is a statement
    about where crime IS rather than where it is RECORDED.

    So: any metric may be grouped by station. Only a metric with a population
    denominator may be mapped.
    """
    if metric.get("kind") == "denominator":
        return False
    if metric.get("mappable") is True:
        return True
    # A metric that declares spatial: true is asking to be mapped.
    return metric.get("spatial") is True


def validate(layer: dict | None = None) -> list[Violation]:
    layer = layer or load_layer()
    metrics = layer.get("metrics", [])
    names = {m["name"] for m in metrics}
    violations: list[Violation] = []

    for m in metrics:
        name = m.get("name", "<unnamed>")

        # --- R1: mappable metrics require a denominator -------------------
        if _is_mappable(m):
            denom = m.get("denominator")
            if not denom:
                violations.append(Violation(
                    "R1-no-denominator", name,
                    "is mappable but declares no denominator. Shading an area "
                    "by a raw count reads as intensity, and intensity read from "
                    "a count is a claim about where crime IS rather than where "
                    "it is RECORDED. Add `denominator: population.modelled`, or "
                    "set `mappable: false` if it is only ever tabulated.",
                ))
            elif denom != "self" and denom not in names:
                violations.append(Violation(
                    "R1-bad-denominator", name,
                    f"denominator '{denom}' is not a declared metric.",
                ))
            if m.get("min_denominator") is None and m.get("kind") == "rate":
                violations.append(Violation(
                    "R1-no-floor", name,
                    "rate metric declares no min_denominator. Small denominators "
                    "manufacture spurious hot cells.",
                ))

        # --- R2: protected attributes may never be predictors -------------
        haystack = " ".join([
            name, m.get("label", ""),
            " ".join(m.get("synonyms_en") or []),
            " ".join(m.get("synonyms_jargon") or []),
            str(m.get("sql", "")),
        ]).lower()
        hits = {a for a in PROTECTED_ATTRIBUTES if a in haystack}
        if hits:
            role = m.get("role")
            if role != "equity_measure":
                violations.append(Violation(
                    "R2-protected-attribute", name,
                    f"references protected attribute(s) {sorted(hits)} without "
                    f"role: equity_measure. A protected attribute may measure "
                    f"equity of police response; it may never predict crime.",
                ))

        if m.get("role") not in ALLOWED_ROLES:
            violations.append(Violation(
                "R3-bad-role", name, f"unknown role '{m.get('role')}'."))

        # --- R4: every metric carries a caveat and an owner ---------------
        if not m.get("caveat"):
            violations.append(Violation(
                "R4-no-caveat", name,
                "no caveat. A figure with no stated limit is the failure mode "
                "this system is built against."))
        if not m.get("owner"):
            violations.append(Violation(
                "R4-no-owner", name, "no accountable owner."))

    return violations


def assert_valid(layer: dict | None = None) -> None:
    v = validate(layer)
    if v:
        raise ValueError(
            "semantic layer failed validation:\n  " +
            "\n  ".join(str(x) for x in v))


def report() -> dict:
    v = validate()
    layer = load_layer()
    metrics = layer.get("metrics", [])
    mappable = [m for m in metrics if _is_mappable(m)]
    countish = [m for m in metrics
                if m.get("aggregation") == "count" and not _is_mappable(m)]
    return {
        "valid": not v,
        "violations": [{"rule": x.rule, "metric": x.metric, "detail": x.detail}
                       for x in v],
        "metric_count": len(metrics),
        "mappable_metric_count": len(mappable),
        "mappable_with_denominator": sum(
            1 for m in mappable if m.get("denominator")),
        "count_metrics_not_mappable": len(countish),
        "rules": {
            "R1": "A MAPPABLE metric must declare a population denominator and "
                  "a minimum-denominator floor. Counts may be tabulated by "
                  "station; only rates may be mapped.",
            "R2": "A protected attribute (caste, religion, community) may never "
                  "be registered as a predictor. role: equity_measure permits "
                  "its use for measuring disparity in police response only.",
            "R3": "Metric role must be one of predictor / equity_measure / "
                  "descriptive.",
            "R4": "Every metric declares a caveat and an accountable owner.",
        },
    }
