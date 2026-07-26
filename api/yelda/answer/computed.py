"""Metrics computed in Python rather than compiled to SQL.

WHY THIS EXISTS. `rate.crime_per_1000` declares `sql: "NULL"` and
`computed_by: yelda.population.cell_rates`, because its interval combines a
±25% denominator error band with Poisson uncertainty on the count — arithmetic
that does not belong in a SQL string. But the compiler had no branch for it, so
every rate question raised `UnsafeSemanticLayer: unknown base population_cell`
and came back as UNRESOLVED_METRIC.

The cost of that was not one broken query. It was:

  * "Crime rate by district" — a suggestion chip on the landing screen — always
    refused
  * "as a rate per 1,000 residents" — a follow-up chip the system GENERATES
    for itself — always refused
  * the central finding of the whole submission, that Bengaluru City is first of
    nine by raw count and last of nine by rate, unreachable from the ask path

The governance that applies to compiled queries applies here too, and is
re-implemented rather than assumed:

  * dispatch is a WHITELIST of `computed_by` strings to functions. No import by
    name, no getattr on a user string, no eval.
  * RLS is applied to the returned rows, by the same rank-and-jurisdiction rule
    the compiler uses. A district-scoped officer sees their district.
  * suppressed cells stay suppressed — the floor is enforced upstream in
    population.py and rows carrying `suppressed` are dropped here.
"""

from __future__ import annotations

from typing import Any, Callable

from .. import population
from ..dsl.compiler import Principal, UnsafeSemanticLayer

# Dimensions a rate may be grouped by. Narrower than the metric's declared
# dimension list because population cells only carry these.
GROUPABLE = ("station", "district", "division", "urbanisation_class")


def is_computed(metric: dict) -> bool:
    return bool(metric.get("computed_by"))


def _rates(conn, dimension: str, offence_class: str | None) -> list[dict]:
    return population.rate_by_dimension(conn, dimension, offence_class)["rows"]


# The whitelist. A metric naming anything not in here is refused, not resolved.
_DISPATCH: dict[str, Callable[..., list[dict]]] = {
    "yelda.population.cell_rates": _rates,
}


def _visible(row: dict, dimension: str, principal: Principal) -> bool:
    """Row-level security, same rule the SQL compiler applies.

    The rate helpers aggregate across the whole corpus, so scope has to be
    enforced on the way out. Returning all nine districts to a district-scoped
    officer would leak beyond their jurisdiction just as surely as an unscoped
    SELECT would.
    """
    if principal.scope == "state":
        return True
    group = row.get("group")
    if dimension == "district":
        return group == principal.district
    if dimension == "station":
        return principal.scope != "station" or group == principal.station_code
    # For division and urbanisation_class the group is not a jurisdiction, so
    # it cannot be checked row-wise. Those are refused rather than guessed at.
    return False


def compute(conn, resolution, principal: Principal) -> tuple[dict, list[dict]]:
    """Run a computed metric and return (value_payload, rows).

    Raises UnsafeSemanticLayer for anything outside the whitelist, so a layer
    edit that introduces an uncomputable metric fails loudly at query time
    rather than silently answering something else.
    """
    metric = resolution.metric
    fn = _DISPATCH.get(metric["computed_by"])
    if fn is None:
        raise UnsafeSemanticLayer(
            f"metric {metric['name']} declares computed_by "
            f"{metric['computed_by']!r}, which is not whitelisted"
        )

    dimension = next((d for d in resolution.group_by if d in GROUPABLE), None)
    offence_class = next(
        (f.value for f in resolution.filters if f.dimension == "offence_class"), None
    )

    grouped = dimension is not None
    rows = fn(conn, dimension or "district", offence_class)
    rows = [r for r in rows if not r.get("suppressed")]
    rows = [r for r in rows if _visible(r, dimension or "district", principal)]

    if not grouped:
        # Ungrouped: one figure for the officer's own jurisdiction, with the
        # interval carried through so ScalarAnswer can render the bracket.
        row = rows[0] if rows else None
        return {
            "kind": "scalar",
            "unit": metric.get("unit", "per_1000"),
            "label": metric["label"],
            "label_kn": metric["label_kn"],
            "data": row["rate"] if row else None,
            "rate_low": row["rate_low"] if row else None,
            "rate_high": row["rate_high"] if row else None,
            "row_count": 1 if row else 0,
            "row_cap_applied": False,
        }, rows

    ordered = sorted(rows, key=lambda r: r.get("rate") or 0, reverse=True)
    if resolution.limit:
        ordered = ordered[: resolution.limit]
    return {
        "kind": "table",
        "unit": metric.get("unit", "per_1000"),
        "label": metric["label"],
        "label_kn": metric["label_kn"],
        "columns": [dimension, "value"],
        "data": [{dimension: r["group"], "value": r["rate"],
                  "rate_low": r["rate_low"], "rate_high": r["rate_high"]}
                 for r in ordered],
        "row_count": len(ordered),
        "row_cap_applied": False,
    }, ordered


def describe(resolution, dimension: str | None) -> dict[str, Any]:
    """The compiled-query payload for a computed metric.

    There is no SQL to show, and pretending otherwise would be worse than
    saying so: the provenance drawer states the function that produced the
    number, which is the thing a reviewer would actually want to check.
    """
    metric = resolution.metric
    return {
        "dsl": (f"metric({metric['name']})"
                + (f".by({dimension})" if dimension else "")
                + f".denominator({metric.get('denominator', '-')})"),
        "sql_shape": f"-- computed in {metric['computed_by']}, not in SQL",
        "param_count": 0,
        "metrics_used": [metric["name"]],
        "group_by": [dimension] if dimension else [],
        "filters": [
            {"dimension": f.dimension, "operator": f.operator,
             "value": f.value, "source_phrase": f.source_phrase}
            for f in resolution.filters
        ],
        "row_cap": 0,
        "rls_applied": True,
        "computed_by": metric["computed_by"],
    }
