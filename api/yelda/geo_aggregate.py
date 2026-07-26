"""Area-level crime density. Never person-level, never a track.

PS1 §3 asks for hotspots and emerging clusters. This provides them as an
aggregate density field over a fixed grid, with three constraints that are not
configurable downward:

  1. CELL SUPPRESSION. A cell containing fewer than `MIN_CELL_COUNT` cases is
     omitted entirely — not rounded, not shown faintly, not returned with a
     null. In a sparse rural cell, "3 cases in this square kilometre" combined
     with local knowledge is an identification.

  2. NO IDENTIFIERS. A cell carries a count and a centroid. It does not carry
     FIR numbers, and there is no drill-through from a cell to a case list —
     which would defeat the suppression by letting a caller reconstruct the
     small cells from the large ones.

  3. NO TRACKS. There is no path, trajectory, or movement structure anywhere in
     this module, for cases or for anything else.

On the Lum & Isaac critique: this surfaces *reported* crime density and is
therefore subject to the enforcement-geography feedback loop if it were used to
direct patrol allocation. It is exposed as a descriptive layer, and the bias
audit in EVAL.md reports surfacing ratio per district against reporting rate so
the distortion is measurable rather than assumed away.
"""

from __future__ import annotations

# Below this, a cell is suppressed. Not a tunable in any API surface.
MIN_CELL_COUNT = 10

# ~1.1 km at Karnataka's latitude. Coarse on purpose.
CELL_DEGREES = 0.01


def density_cells(conn, *, offence_class: str | None = None,
                  since: str | None = None,
                  min_count: int = MIN_CELL_COUNT) -> list[dict]:
    """Aggregate case density over a fixed grid, with small cells suppressed."""
    min_count = max(int(min_count), MIN_CELL_COUNT)

    sql = f"""
        SELECT
            ROUND(f.lat / {CELL_DEGREES}) * {CELL_DEGREES} AS cell_lat,
            ROUND(f.lon / {CELL_DEGREES}) * {CELL_DEGREES} AS cell_lon,
            COUNT(*) AS n
        FROM fir f
    """
    where, params = [], []
    if offence_class:
        sql += (" JOIN fir_section fs ON fs.fir_id = f.id"
                " JOIN bns_section s ON s.code = fs.section_code")
        where.append("s.offence_class = ?")
        params.append(offence_class)
    if since:
        where.append("f.registered_at >= ?")
        params.append(since)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " GROUP BY cell_lat, cell_lon HAVING COUNT(*) >= ? ORDER BY n DESC LIMIT 500"
    params.append(min_count)

    return [
        {"lat": round(r["cell_lat"], 4), "lon": round(r["cell_lon"], 4),
         "count": int(r["n"]), "cell_size_deg": CELL_DEGREES}
        for r in conn.execute(sql, params).fetchall()
    ]


def density_report(conn, **kwargs) -> dict:
    cells = density_cells(conn, **kwargs)
    total_shown = sum(c["count"] for c in cells)
    total_all = conn.execute("SELECT COUNT(*) FROM fir").fetchone()[0]
    return {
        "cells": cells,
        "cell_count": len(cells),
        "cases_in_shown_cells": total_shown,
        "cases_total": total_all,
        "cases_suppressed": total_all - total_shown,
        "min_cell_count": MIN_CELL_COUNT,
        "suppression_note": (
            f"Cells containing fewer than {MIN_CELL_COUNT} cases are omitted "
            f"entirely. {total_all - total_shown:,} cases fall in suppressed "
            f"cells and are not represented anywhere on this layer."
        ),
        "limits": [
            "Aggregate only. No individual case is locatable from this layer.",
            "No tracks, paths or movement are computed for anything.",
            "Reported-crime density, not crime density. Subject to enforcement "
            "geography; see the bias audit in EVAL.md.",
        ],
        "data_source": "synthetic",
    }
