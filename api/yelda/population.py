"""Modelled population and rate computation.

THE CORRECTION THIS MODULE EXISTS TO MAKE

A crime count encodes where police *record*, not where crime *happens*.
Over-policed areas generate more records, get flagged high-risk, and receive
more patrols. That feedback loop is the standard and fatal criticism of every
crime analytics platform, and it is why every spatial figure in YELDA is a rate
against a population denominator, with the raw count available on demand but
never as the default.

    crime_rate = incidents / (modelled_population / 1000)

THE HONESTY CONSTRAINT, WHICH IS NOT NEGOTIABLE

Satellites cannot count people. Gridded population is a *model* — building
footprints, height, land use and night-lights regressed against census totals —
with typical accuracy of ±15-30% at sub-district level. Therefore:

  * The field is `pop_modelled`, never `population`. The UI label is
    "modelled residential population".
  * Every rate carries a confidence interval derived from that error band,
    combined with Poisson uncertainty on the count itself.
  * This module contains no function that returns live occupancy, crowd size, or
    how many people are somewhere now. That is not a capability of this system
    and any UI copy implying it is a build failure.

TWO ESTIMATES, NOT ONE

Two independent population estimates are carried per cell. Where they diverge
by more than DIVERGENCE_THRESHOLD_PCT the cell is marked low-confidence and the
UI says so, rather than the system silently picking one. Disagreement between
two models is information.

In this build both estimates are SYNTHETIC, generated with a deliberate
divergence structure. The real layers this is shaped for are GHS-POP R2023A
(100m, JRC, open with attribution) and WorldPop Global 2 (100m). Neither is
ingested here — see DECISIONS.md D-26.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Cells where the two population models disagree by more than this are
# low-confidence. 25% is the threshold in the brief and is roughly the upper
# bound of the published sub-district error band, so a divergence above it means
# at least one model is outside its own stated accuracy.
DIVERGENCE_THRESHOLD_PCT = 25.0

# Default error band on a modelled population value, as ±%. Drives every
# interval. Deliberately at the pessimistic end of the published 15-30% range.
DEFAULT_ERROR_BAND_PCT = 25.0

# Rates below this denominator are suppressed. A cell of 40 people with 2 cases
# computes to 50 per 1,000 and is meaningless — small denominators manufacture
# spurious hot cells, and a hot cell drives patrol allocation.
MIN_POPULATION_FOR_RATE = 200

CELL_SIZE_M = 500
CELL_DEGREES = 0.0045          # ~500m at Karnataka's latitude

RATE_PER = 1000                # incidents per 1,000 residents


@dataclass(frozen=True)
class Rate:
    """A rate with its interval. A point estimate with no interval is a bug."""
    value: float | None
    low: float | None
    high: float | None
    numerator: int
    denominator: float
    suppressed: bool
    suppression_reason: str | None
    confidence: str
    per: int = RATE_PER

    def to_dict(self) -> dict:
        return {
            "rate": self.value, "rate_low": self.low, "rate_high": self.high,
            "per": self.per, "incidents": self.numerator,
            "population_modelled": round(self.denominator, 1),
            "suppressed": self.suppressed,
            "suppression_reason": self.suppression_reason,
            "confidence": self.confidence,
            "denominator_label": "modelled residential population",
            "caveat": (
                "Rate against modelled population. Population is a model output, "
                "not an observation; the interval reflects a "
                f"±{DEFAULT_ERROR_BAND_PCT:.0f}% denominator error band combined "
                "with Poisson uncertainty on the incident count."
            ),
        }


def compute_rate(incidents: int, pop_modelled: float,
                 error_band_pct: float = DEFAULT_ERROR_BAND_PCT,
                 confidence: str = "high",
                 min_population: int = MIN_POPULATION_FOR_RATE) -> Rate:
    """Incidents per 1,000 modelled residents, with a propagated interval.

    Two sources of uncertainty are combined:

      * DENOMINATOR — the ±error band on modelled population. Because the
        denominator is inverted, a population underestimate inflates the rate,
        so the interval is asymmetric.
      * NUMERATOR — Poisson counting error on the incidents themselves,
        approximated as ±1.96·sqrt(n). At small n this dominates, which is the
        correct behaviour: three incidents is not a reliable rate however good
        the population figure is.
    """
    if pop_modelled < min_population:
        return Rate(
            None, None, None, incidents, pop_modelled, True,
            f"Modelled population {pop_modelled:.0f} is below the "
            f"{min_population}-resident floor. A rate over a denominator this "
            f"small is not meaningful and is suppressed rather than shown.",
            confidence,
        )

    denom = pop_modelled / RATE_PER
    value = incidents / denom

    # Numerator: Poisson 95% interval, clamped at zero.
    n_err = 1.96 * math.sqrt(max(incidents, 1))
    n_low, n_high = max(incidents - n_err, 0.0), incidents + n_err

    # Denominator: a LARGER population gives a LOWER rate, so the bounds cross.
    band = error_band_pct / 100.0
    d_low = (pop_modelled * (1 + band)) / RATE_PER
    d_high = (pop_modelled * (1 - band)) / RATE_PER

    return Rate(
        value=round(value, 2),
        low=round(n_low / d_low, 2),
        high=round(n_high / d_high, 2) if d_high > 0 else None,
        numerator=incidents,
        denominator=pop_modelled,
        suppressed=False,
        suppression_reason=None,
        confidence=confidence,
    )


def classify_urbanisation(built_now: float, built_prev: float) -> str:
    """Urbanisation class from built-up surface change across two epochs.

    Delivers the 'correlation of crime with urbanization' PS1 §4 asks for. The
    classes are deliberately coarse and named for what an officer would
    recognise, not for a statistical construct.
    """
    URBAN_THRESHOLD = 60_000.0        # m² built-up within a 500m cell (~24%)
    GROWTH_THRESHOLD = 0.35           # 35% growth between epochs

    growth = (built_now - built_prev) / built_prev if built_prev > 0 else (
        1.0 if built_now > 0 else 0.0)

    if built_now < URBAN_THRESHOLD:
        return "rapid_growth" if growth >= GROWTH_THRESHOLD else "stable_rural"
    return "densifying" if growth >= GROWTH_THRESHOLD else "stable_urban"


def cell_key(lat: float, lon: float) -> tuple[float, float]:
    return (round(lat / CELL_DEGREES) * CELL_DEGREES,
            round(lon / CELL_DEGREES) * CELL_DEGREES)


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def cell_rates(conn, *, offence_class: str | None = None,
               since: str | None = None,
               include_suppressed: bool = False) -> dict:
    """Crime rate per 500m cell. Never a raw count as the headline figure."""
    sql = """
        SELECT pc.id, pc.cell_lat, pc.cell_lon, pc.pop_modelled,
               pc.error_band_pct, pc.confidence, pc.divergence_pct,
               pc.urbanisation_class,
               COUNT(f.id) AS incidents
        FROM population_cell pc
        LEFT JOIN fir f
          ON ROUND(f.lat / ?) * ? = pc.cell_lat
         AND ROUND(f.lon / ?) * ? = pc.cell_lon
    """
    params: list = [CELL_DEGREES, CELL_DEGREES, CELL_DEGREES, CELL_DEGREES]
    joins, where = "", []
    if offence_class:
        joins = (" LEFT JOIN fir_section fs ON fs.fir_id = f.id"
                 " LEFT JOIN bns_section s ON s.code = fs.section_code")
        where.append("(s.offence_class = ? OR f.id IS NULL)")
        params.append(offence_class)
    if since:
        where.append("(f.registered_at >= ? OR f.id IS NULL)")
        params.append(since)
    sql += joins
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " GROUP BY pc.id ORDER BY pc.id"

    cells, suppressed = [], 0
    for r in conn.execute(sql, params).fetchall():
        rate = compute_rate(int(r["incidents"]), r["pop_modelled"],
                            r["error_band_pct"], r["confidence"])
        if rate.suppressed:
            suppressed += 1
            if not include_suppressed:
                continue
        cells.append({
            "cell_id": r["id"],
            "lat": round(r["cell_lat"], 4), "lon": round(r["cell_lon"], 4),
            "cell_size_m": CELL_SIZE_M,
            "urbanisation_class": r["urbanisation_class"],
            "model_divergence_pct": round(r["divergence_pct"], 1),
            **rate.to_dict(),
        })

    cells.sort(key=lambda c: -(c["rate"] or 0))
    return {
        "cells": cells,
        "cell_count": len(cells),
        "suppressed_count": suppressed,
        "min_population_for_rate": MIN_POPULATION_FOR_RATE,
        "low_confidence_cells": sum(1 for c in cells if c["confidence"] == "low"),
        "headline_metric": "incidents per 1,000 modelled residents",
        "why_not_counts": (
            "Counts encode where police record, not where crime happens. "
            "Over-policed areas generate more records, are flagged high-risk, "
            "and receive more patrols. Rates against a population denominator "
            "break that loop. Raw counts are available per cell but are never "
            "the headline figure."
        ),
        "data_source": "synthetic",
    }


def urbanisation_correlation(conn) -> dict:
    """Crime rate by urbanisation class — the analysis PS1 §4 asks for.

    Association only. Reported with n per class and an explicit non-causal
    caveat, because 'rapid-growth areas have a higher crime rate' is a sentence
    that gets misread as causal within about four seconds.
    """
    rows = conn.execute("""
        SELECT pc.urbanisation_class,
               COUNT(DISTINCT pc.id) AS cells,
               SUM(pc.pop_modelled) AS pop,
               COUNT(f.id) AS incidents
        FROM population_cell pc
        LEFT JOIN fir f
          ON ROUND(f.lat / ?) * ? = pc.cell_lat
         AND ROUND(f.lon / ?) * ? = pc.cell_lon
        GROUP BY pc.urbanisation_class
    """, (CELL_DEGREES, CELL_DEGREES, CELL_DEGREES, CELL_DEGREES)).fetchall()

    out = []
    for r in rows:
        rate = compute_rate(int(r["incidents"]), float(r["pop"] or 0))
        out.append({
            "urbanisation_class": r["urbanisation_class"],
            "cells": int(r["cells"]),
            "population_modelled": round(float(r["pop"] or 0)),
            **rate.to_dict(),
        })
    out.sort(key=lambda x: -(x["rate"] or 0))
    return {
        "by_class": out,
        "method": "Built-up surface delta between epochs, classified into four "
                  "bands, joined to incident counts per 500m cell.",
        "caveat": "Association only; not a causal claim.",
        "confounders_not_controlled": [
            "Reporting propensity differs between urban and rural jurisdictions.",
            "Station density and response capacity are not held constant.",
            "Modelled population error is larger in rapidly-changing cells, "
            "which is precisely the rapid_growth class.",
        ],
        "data_source": "synthetic",
    }


_DIMENSION_SQL = {
    "station": "st.name",
    "district": "st.district",
    "division": "st.division",
    "urbanisation_class": "pc.urbanisation_class",
}


def rate_by_dimension(conn, dimension: str = "district",
                      offence_class: str | None = None) -> dict:
    """Crime rate grouped by an administrative or settlement dimension.

    Aggregates numerator and denominator FIRST, then divides. Averaging
    per-cell rates would weight a 200-person cell the same as a 4,000-person
    one, which is Simpson's paradox waiting to happen.
    """
    col = _DIMENSION_SQL.get(dimension)
    if col is None:
        raise ValueError(f"'{dimension}' is not a groupable dimension for rates")

    sql = f"""
        SELECT {col} AS grp,
               SUM(pc.pop_modelled) AS pop,
               AVG(pc.error_band_pct) AS band,
               SUM(CASE WHEN pc.confidence = 'low' THEN 1 ELSE 0 END) AS low_cells,
               COUNT(DISTINCT pc.id) AS cells,
               COUNT(f.id) AS incidents
        FROM population_cell pc
        JOIN station st ON st.id = pc.station_id
        LEFT JOIN fir f
          ON ROUND(f.lat / ?) * ? = pc.cell_lat
         AND ROUND(f.lon / ?) * ? = pc.cell_lon
    """
    params: list = [CELL_DEGREES, CELL_DEGREES, CELL_DEGREES, CELL_DEGREES]
    if offence_class:
        sql += (" LEFT JOIN fir_section fs ON fs.fir_id = f.id"
                " LEFT JOIN bns_section s ON s.code = fs.section_code"
                " WHERE (s.offence_class = ? OR f.id IS NULL)")
        params.append(offence_class)
    sql += " GROUP BY grp ORDER BY grp"

    rows = []
    for r in conn.execute(sql, params).fetchall():
        low_share = (r["low_cells"] / r["cells"]) if r["cells"] else 0.0
        rate = compute_rate(
            int(r["incidents"]), float(r["pop"] or 0),
            error_band_pct=float(r["band"] or DEFAULT_ERROR_BAND_PCT),
            confidence="low" if low_share > 0.33 else "high",
        )
        rows.append({
            "group": r["grp"], "dimension": dimension,
            "cells": int(r["cells"]),
            "low_confidence_cells": int(r["low_cells"]),
            **rate.to_dict(),
        })
    rows.sort(key=lambda x: -(x["rate"] or 0))
    return {
        "dimension": dimension, "rows": rows,
        "method": ("Numerator and denominator aggregated before division. "
                   "Averaging per-cell rates would weight a 200-person cell "
                   "equally with a 4,000-person one."),
        "data_source": "synthetic",
    }
