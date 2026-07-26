"""E2 — Evidence gap engine.

For one case: which statutorily mandated artefact is absent from the file.

WHAT THIS ENGINE OUTPUTS AND WHAT IT REFUSES TO OUTPUT

It outputs a work list: the artefact, the statute that requires it, who owns the
rule, and how long the file has been without it. That is all.

It does NOT output a case-strength score, a conviction likelihood, or any
ranking of cases by completeness. This is a deliberate architectural refusal,
not an omission — see RESEARCH.md 7.2. A completeness score is trivially
repurposed into a triage instrument for quietly abandoning weak cases, and
gaps correlate with under-resourcing, which correlates with the jurisdictions
already worst served. `tests/test_no_case_ranking.py` fails the build if a
composite score is ever added.

For the same reason `gap_report()` returns station strength alongside the gaps,
so under-resourcing is legible in the same view rather than in an appendix.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .clock import evaluate_predicate


@dataclass(frozen=True)
class Gap:
    artefact_code: str
    label: str
    label_kn: str
    statute_ref: str
    owner: str
    note: str | None
    days_outstanding: int
    notification_status: str


@dataclass(frozen=True)
class Present:
    artefact_code: str
    label: str
    statute_ref: str
    collected_at: str
    sha256: str | None


def _facts_for(conn, fir_id: int) -> dict:
    """Offence facts driving which rules apply.

    Where a case carries several sections, the strictest governs: the highest
    maximum punishment, and any special offence class present. A case with both
    a property section and an SC/ST section must satisfy the SC/ST requirements.
    """
    rows = conn.execute(
        """SELECT s.max_punishment_years, s.offence_class, s.is_cognizable, s.special_act
           FROM fir_section fs JOIN bns_section s ON s.code = fs.section_code
           WHERE fs.fir_id = ?""",
        (fir_id,),
    ).fetchall()
    if not rows:
        return {}
    classes = [r["offence_class"] for r in rows]
    priority = ["sc_st", "women", "narcotics", "environment", "body", "economic",
                "property", "public_order"]
    dominant = next((c for c in priority if c in classes), classes[0])
    return {
        "max_punishment_years": max(r["max_punishment_years"] for r in rows),
        "offence_class": dominant,
        "is_cognizable": max(r["is_cognizable"] for r in rows),
        "special_act": next((r["special_act"] for r in rows if r["special_act"]), None),
        "all_classes": sorted(set(classes)),
    }


def gap_report(conn, fir_id: int, now: datetime | None = None) -> dict:
    """Full evidence ledger for one case: required, present, missing, pending."""
    now = now or datetime.now()
    fir = conn.execute(
        """SELECT f.*, st.name AS station_name, st.name_kn AS station_name_kn,
                  st.code AS station_code, st.district,
                  st.sanctioned_strength, st.actual_strength
           FROM fir f JOIN station st ON st.id = f.station_id WHERE f.id = ?""",
        (fir_id,),
    ).fetchone()
    if fir is None:
        raise KeyError(f"no such FIR: {fir_id}")
    fir = dict(fir)

    facts = _facts_for(conn, fir_id)
    rules = [dict(r) for r in conn.execute("SELECT * FROM evidence_rule").fetchall()]
    held = {
        r["artefact_code"]: dict(r)
        for r in conn.execute(
            "SELECT * FROM evidence_artefact WHERE fir_id = ?", (fir_id,)
        ).fetchall()
    }

    registered = datetime.fromisoformat(fir["registered_at"])
    age_days = max(0, (now - registered).days)

    missing: list[Gap] = []
    present: list[Present] = []
    pending_notification: list[dict] = []
    not_applicable: list[dict] = []

    for rule in rules:
        applies = evaluate_predicate(rule["applies_when"], facts) if facts else False
        if not applies:
            not_applicable.append({
                "artefact_code": rule["artefact_code"],
                "label": rule["label"],
                "statute_ref": rule["statute_ref"],
                "reason": "Not required for this offence class.",
            })
            continue

        if rule["notification_status"] != "in_force":
            # A rule awaiting State notification is shown, with its status, and
            # never counted as a gap. Asserting BNSS 176(3) is live when
            # Karnataka may not have notified it would be a factual error.
            pending_notification.append({
                "artefact_code": rule["artefact_code"],
                "label": rule["label"],
                "statute_ref": rule["statute_ref"],
                "notification_status": rule["notification_status"],
                "note": rule["note"],
            })
            continue

        found = held.get(rule["artefact_code"])
        if found:
            present.append(Present(
                artefact_code=rule["artefact_code"],
                label=rule["label"],
                statute_ref=rule["statute_ref"],
                collected_at=found["collected_at"],
                sha256=found["sha256"],
            ))
        else:
            missing.append(Gap(
                artefact_code=rule["artefact_code"],
                label=rule["label"],
                label_kn=rule["label_kn"],
                statute_ref=rule["statute_ref"],
                owner=rule["owner"],
                note=rule["note"],
                days_outstanding=age_days,
                notification_status=rule["notification_status"],
            ))

    required_count = len(missing) + len(present)

    return {
        "fir_id": fir_id,
        "fir_number": fir["fir_number"],
        "station": fir["station_name"],
        "station_kn": fir["station_name_kn"],
        "district": fir["district"],
        "offence_class": facts.get("offence_class"),
        "all_offence_classes": facts.get("all_classes", []),
        "registered_at": fir["registered_at"],
        "age_days": age_days,
        "required_count": required_count,
        "present_count": len(present),
        "missing_count": len(missing),
        "missing": [g.__dict__ for g in missing],
        "present": [p.__dict__ for p in present],
        "pending_notification": pending_notification,
        "not_applicable": not_applicable,
        # Surfaced in the same payload so the UI cannot show gaps without
        # showing the resourcing context. See RESEARCH.md 7.2.
        "station_context": {
            "sanctioned_strength": fir["sanctioned_strength"],
            "actual_strength": fir["actual_strength"],
            "vacancy_rate_pct": round(
                100.0 * (fir["sanctioned_strength"] - fir["actual_strength"])
                / max(fir["sanctioned_strength"], 1), 1
            ),
        },
        "disclaimer": (
            "A work list of artefacts a statute requires and this file does not "
            "contain. Not a prediction of case outcome. Cases are never ranked "
            "by completeness."
        ),
        "data_source": "synthetic",
    }


def gaps_by_artefact(conn, station_id: int | None = None, limit: int = 20) -> list[dict]:
    """Which mandated artefact is most often missing. Aggregate, never per-person."""
    sql = """
        WITH req AS (
            SELECT DISTINCT f.id AS fir_id, er.artefact_code, er.label, er.statute_ref
            FROM fir f
            JOIN fir_section fs ON fs.fir_id = f.id
            JOIN bns_section sec ON sec.code = fs.section_code
            JOIN evidence_rule er ON er.notification_status = 'in_force'
            WHERE (er.applies_when = 'always')
               OR (er.applies_when = 'max_punishment_years >= 7'
                   AND sec.max_punishment_years >= 7)
               OR (er.applies_when = 'offence_class == women'
                   AND sec.offence_class = 'women')
               OR (er.applies_when = 'offence_class == sc_st'
                   AND sec.offence_class = 'sc_st')
               OR (er.applies_when = 'offence_class == narcotics'
                   AND sec.offence_class = 'narcotics')
               OR (er.applies_when = 'offence_class == environment'
                   AND sec.offence_class = 'environment')
        )
        SELECT req.artefact_code, req.label, req.statute_ref,
               COUNT(*) AS required,
               SUM(CASE WHEN a.id IS NULL THEN 1 ELSE 0 END) AS missing
        FROM req
        JOIN fir ON fir.id = req.fir_id
        LEFT JOIN evidence_artefact a
               ON a.fir_id = req.fir_id AND a.artefact_code = req.artefact_code
    """
    params: list = []
    if station_id is not None:
        sql += " WHERE fir.station_id = ?"
        params.append(station_id)
    sql += " GROUP BY req.artefact_code, req.label, req.statute_ref ORDER BY missing DESC LIMIT ?"
    params.append(limit)

    out = []
    for r in conn.execute(sql, params).fetchall():
        d = dict(r)
        d["completeness_pct"] = round(100.0 * (d["required"] - d["missing"]) / max(d["required"], 1), 1)
        out.append(d)
    return out
