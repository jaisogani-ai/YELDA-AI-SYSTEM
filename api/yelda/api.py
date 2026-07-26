"""FastAPI surface.

Every response that carries case data also carries `data_source: "synthetic"`.
The UI is required to render it as a non-dismissible strip.

No route accepts a person identifier. `tests/test_no_person_scoring.py` inspects
the live route table and fails the build if one is ever added.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import agents as agent_mod
from . import brief, conversation as conv, geo_aggregate, ingest, population, provenance, storage
from .semantic import validate as semantic_validate
from .answer.builder import build_answer
from .audit import log as audit
from .db import connect, connect_ro, fetch_all, fetch_one
from .dsl.compiler import Principal
from .engines.clock import GLYPH, days_remaining, escalation_for
from .engines.evidence import gap_report, gaps_by_artefact
from .engines.linkage import CaseGraph
from .engines import financial

# Demo clock. Fixed so the seeded near-breach cohort stays meaningful.
DEMO_NOW = datetime(2026, 7, 26, 11, 0, 0)

# How far back the Breach Horizon looks. Already-breached deadlines sit to the
# left of the brass "today" rule, which is what makes the rule legible.
PAST_WINDOW_DAYS = 7

app = FastAPI(
    title="YELDA",
    description="Investigation intelligence OS — Karnataka State Police",
    version="0.1.0",
)
# Local development is the default and needs no configuration. A public demo
# tunnel is opt-in: set YELDA_PUBLIC_ORIGIN_REGEX to the origin pattern the
# frontend will be served from. It is deliberately NOT a wildcard default —
# an origin allow-list that ships open is one deploy away from being the
# production configuration.
_PUBLIC_ORIGIN_REGEX = os.environ.get("YELDA_PUBLIC_ORIGIN_REGEX")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origin_regex=_PUBLIC_ORIGIN_REGEX,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn():
    conn = connect_ro()
    try:
        yield conn
    finally:
        conn.close()


def _principal(conn, officer_code: str | None) -> Principal:
    row = fetch_one(
        conn,
        """SELECT o.code, o.rank, o.rank_order, o.station_id,
                  st.code AS station_code, st.district
           FROM officer o JOIN station st ON st.id = o.station_id
           WHERE o.code = ?""",
        (officer_code or "",),
    )
    if row is None:
        row = fetch_one(
            conn,
            """SELECT o.code, o.rank, o.rank_order, o.station_id,
                      st.code AS station_code, st.district
               FROM officer o JOIN station st ON st.id = o.station_id
               WHERE o.rank = 'SP' LIMIT 1""",
        )
    return Principal(
        officer_code=row["code"], rank=row["rank"], rank_order=row["rank_order"],
        station_id=row["station_id"], station_code=row["station_code"],
        district=row["district"],
    )


# ---------------------------------------------------------------------------

@app.get("/health")
def health(conn=Depends(get_conn)) -> dict:
    return {
        "status": "ok",
        "firs": fetch_one(conn, "SELECT COUNT(*) c FROM fir")["c"],
        "as_of": DEMO_NOW.isoformat(),
        "data_source": "synthetic",
        "storage": storage.status(),
    }


@app.get("/governance/storage")
def governance_storage() -> dict:
    """Which writes are durable here, and the migration for the ones that are not."""
    return {**storage.status(), "datastore_plan": storage.datastore_plan()}


@app.get("/stations")
def stations(conn=Depends(get_conn)) -> dict:
    rows = fetch_all(
        conn,
        """SELECT st.*, COUNT(f.id) AS case_count,
                  ROUND(100.0*(st.sanctioned_strength-st.actual_strength)
                        / st.sanctioned_strength, 1) AS vacancy_rate_pct
           FROM station st LEFT JOIN fir f ON f.station_id = st.id
           GROUP BY st.id ORDER BY st.district, st.name""",
    )
    return {"stations": rows, "data_source": "synthetic"}


@app.get("/officers")
def officers(conn=Depends(get_conn)) -> dict:
    rows = fetch_all(
        conn,
        """SELECT o.code, o.name, o.name_kn, o.rank, o.rank_order,
                  st.name AS station, st.code AS station_code, st.district
           FROM officer o JOIN station st ON st.id = o.station_id
           WHERE o.rank IN ('SP','DySP','PI','SI')
           ORDER BY o.rank_order DESC, st.name LIMIT 60""",
    )
    return {"officers": rows}


# --- conversational surface ------------------------------------------------

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    officer_code: Optional[str] = None
    language: Optional[str] = None


@app.post("/ask")
def ask(req: AskRequest, conn=Depends(get_conn)) -> dict:
    principal = _principal(conn, req.officer_code)
    station_rows = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    answer = build_answer(conn, req.question, principal, station_rows, DEMO_NOW)

    # Audit needs a writable handle; the query path never does.
    wconn = connect()
    try:
        entry = audit.record(
            wconn,
            officer_code=principal.officer_code,
            officer_rank=principal.rank,
            station_code=principal.station_code,
            query_text=req.question,
            query_language=req.language or ("kn" if any("ಀ" <= c <= "೿" for c in req.question) else "en"),
            response_type=answer.response_type,
            compiled_dsl=(answer.compiled_query or {}).get("dsl"),
            sql_shape=(answer.compiled_query or {}).get("sql_shape"),
            refusal_reason=(answer.refusal or {}).get("reason_code"),
            rows_touched=answer.provenance["rows_touched"],
            fir_ids=answer.provenance["fir_ids"],
            confidence=answer.confidence["score"],
            occurred_at=DEMO_NOW,
        )
        answer.audit_ref = f"aud_{entry['id']}"
    finally:
        wconn.close()

    return answer.to_dict()


# --- cases -----------------------------------------------------------------

@app.get("/cases")
def cases(
    station_code: Optional[str] = None,
    offence_class: Optional[str] = None,
    status: Optional[str] = None,
    clock_state: Optional[str] = None,
    limit: int = Query(60, le=300),
    conn=Depends(get_conn),
) -> dict:
    sql = """
        SELECT f.id, f.fir_number, f.registered_at, f.status, f.disposal_outcome,
               f.complaint_text, f.complaint_text_kn, f.mo_tags, f.lat, f.lon,
               st.name AS station, st.name_kn AS station_kn, st.code AS station_code,
               st.district,
               o.name AS io_name, o.code AS io_code, o.rank AS io_rank,
               (SELECT GROUP_CONCAT(section_code, ' · ') FROM fir_section
                 WHERE fir_id = f.id) AS sections,
               (SELECT MIN(effective_due_at) FROM clock_instance
                 WHERE fir_id = f.id AND satisfied_at IS NULL
                   AND state IN ('urgent','watch','breached')) AS next_due,
               (SELECT state FROM clock_instance
                 WHERE fir_id = f.id AND satisfied_at IS NULL
                 ORDER BY CASE state WHEN 'breached' THEN 0 WHEN 'urgent' THEN 1
                                     WHEN 'watch' THEN 2 ELSE 3 END,
                          effective_due_at LIMIT 1) AS worst_clock_state
        FROM fir f
        JOIN station st ON st.id = f.station_id
        JOIN officer o ON o.id = f.io_officer_id
    """
    where, params = [], []
    if station_code:
        where.append("st.code = ?")
        params.append(station_code)
    if status:
        where.append("f.status = ?")
        params.append(status)
    if offence_class:
        where.append(
            "EXISTS (SELECT 1 FROM fir_section fs JOIN bns_section s ON s.code=fs.section_code "
            "WHERE fs.fir_id=f.id AND s.offence_class = ?)"
        )
        params.append(offence_class)
    if clock_state:
        where.append(
            "EXISTS (SELECT 1 FROM clock_instance ci WHERE ci.fir_id=f.id "
            "AND ci.satisfied_at IS NULL AND ci.state = ?)"
        )
        params.append(clock_state)
    if where:
        sql += " WHERE " + " AND ".join(where)
    # Sort by deadline proximity. NEVER by gap count — see RESEARCH.md 7.2.
    sql += " ORDER BY (next_due IS NULL), next_due ASC, f.registered_at DESC LIMIT ?"
    params.append(limit)

    return {
        "cases": fetch_all(conn, sql, tuple(params)),
        "sort": "deadline proximity",
        "sort_note": "Cases are never ranked by evidence completeness.",
        "data_source": "synthetic",
    }


@app.get("/cases/{fir_id}")
def case_detail(fir_id: int, conn=Depends(get_conn)) -> dict:
    fir = fetch_one(
        conn,
        """SELECT f.*, st.name AS station, st.name_kn AS station_kn,
                  st.code AS station_code, st.district, st.division,
                  st.sanctioned_strength, st.actual_strength,
                  o.name AS io_name, o.name_kn AS io_name_kn,
                  o.code AS io_code, o.rank AS io_rank
           FROM fir f JOIN station st ON st.id = f.station_id
           JOIN officer o ON o.id = f.io_officer_id WHERE f.id = ?""",
        (fir_id,),
    )
    if fir is None:
        raise HTTPException(404, f"No FIR with id {fir_id}")

    sections = fetch_all(
        conn,
        """SELECT s.* FROM fir_section fs JOIN bns_section s ON s.code = fs.section_code
           WHERE fs.fir_id = ?""",
        (fir_id,),
    )
    parties = fetch_all(
        conn,
        "SELECT role, display_ref, age_band, gender, arrested_at, custody_status "
        "FROM party WHERE fir_id = ? ORDER BY role, display_ref",
        (fir_id,),
    )
    return {"case": fir, "sections": sections, "parties": parties,
            "data_source": "synthetic"}


@app.get("/cases/{fir_id}/clocks")
def case_clocks(fir_id: int, conn=Depends(get_conn)) -> dict:
    rows = fetch_all(
        conn,
        """SELECT ci.*, cr.code, cr.statute_ref, cr.label, cr.label_kn,
                  cr.escalation_ladder, cr.extension_provision, cr.owner,
                  cr.notification_status, cr.note, cr.trigger_event, cr.offset_days
           FROM clock_instance ci JOIN clock_rule cr ON cr.id = ci.rule_id
           WHERE ci.fir_id = ? ORDER BY ci.effective_due_at""",
        (fir_id,),
    )
    for r in rows:
        due = datetime.fromisoformat(r["effective_due_at"])
        r["days_remaining"] = round(days_remaining(due, DEMO_NOW), 2)
        r["glyph"] = GLYPH.get(r["state"], "—")
        r["escalate_to"] = (
            escalation_for(r["escalation_ladder"], r["days_remaining"])
            if r["satisfied_at"] is None else None
        )
        r["statutory_vs_effective_days"] = round(
            (datetime.fromisoformat(r["due_at"]) - due).total_seconds() / 86400.0, 2
        )

    pending = fetch_all(
        conn,
        "SELECT code, statute_ref, label, label_kn, notification_status, note, owner "
        "FROM clock_rule WHERE notification_status != 'in_force'",
    )
    return {
        "fir_id": fir_id, "clocks": rows, "pending_notification": pending,
        "as_of": DEMO_NOW.isoformat(), "data_source": "synthetic",
        "note": "Effective deadline accounts for court working days and the "
                "e-filing cutoff, so it may fall earlier than the statutory date.",
    }


@app.get("/cases/{fir_id}/evidence")
def case_evidence(fir_id: int, conn=Depends(get_conn)) -> dict:
    try:
        return gap_report(conn, fir_id, DEMO_NOW)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/cases/{fir_id}/linkage")
def case_linkage(fir_id: int, depth: int = 2, cap: int = 120, conn=Depends(get_conn)) -> dict:
    graph = CaseGraph.load(conn, limit=20_000)
    return graph.ego(fir_id, depth=depth, cap=cap)


@app.get("/cases/{fir_id}/path/{target_id}")
def case_path(fir_id: int, target_id: int, conn=Depends(get_conn)) -> dict:
    graph = CaseGraph.load(conn, limit=20_000)
    return graph.shortest_path(fir_id, target_id)


@app.get("/cases/{fir_id}/agents")
def case_agents(fir_id: int, conn=Depends(get_conn)) -> dict:
    return agent_mod.run_case_review(conn, fir_id, DEMO_NOW)


@app.get("/cases/{fir_id}/timeline")
def case_timeline(fir_id: int, conn=Depends(get_conn)) -> dict:
    """S4 — the case diary, chronological, with statutory rules interleaved."""
    fir = fetch_one(conn, "SELECT * FROM fir WHERE id = ?", (fir_id,))
    if fir is None:
        raise HTTPException(404, f"No FIR with id {fir_id}")

    entries: list[dict[str, Any]] = [{
        "at": fir["registered_at"], "kind": "registration",
        "actor": "Station House Officer", "title": "FIR registered",
        "detail": fir["complaint_text"][:200], "provenance": f"FIR {fir['fir_number']}",
    }]
    for p in fetch_all(
        conn, "SELECT * FROM party WHERE fir_id = ? AND arrested_at IS NOT NULL", (fir_id,)
    ):
        entries.append({
            "at": p["arrested_at"], "kind": "arrest", "actor": "Investigating Officer",
            "title": f"Arrest — {p['display_ref']}",
            "detail": f"Custody status: {p['custody_status']}",
            "provenance": f"FIR {fir['fir_number']} · {p['display_ref']}",
        })
    for a in fetch_all(
        conn,
        """SELECT ea.*, o.name AS officer, o.code AS officer_code
           FROM evidence_artefact ea LEFT JOIN officer o ON o.id = ea.collected_by
           WHERE ea.fir_id = ? AND ea.collected_at IS NOT NULL""",
        (fir_id,),
    ):
        entries.append({
            "at": a["collected_at"], "kind": "artefact",
            "actor": a["officer"] or "Investigating Officer",
            "title": f"Artefact recorded — {a['artefact_code']}",
            "detail": f"sha256:{(a['sha256'] or '')[:16]}",
            "provenance": a["officer_code"] or "",
        })
    for c in fetch_all(
        conn,
        """SELECT ci.*, cr.label, cr.statute_ref FROM clock_instance ci
           JOIN clock_rule cr ON cr.id = ci.rule_id WHERE ci.fir_id = ?""",
        (fir_id,),
    ):
        entries.append({
            "at": c["effective_due_at"], "kind": "deadline",
            "actor": "Statute", "title": c["label"],
            "detail": f"{c['statute_ref']} · {c['state']}",
            "provenance": c["statute_ref"], "state": c["state"],
        })
    for s in fetch_all(
        conn, "SELECT * FROM satellite_observation WHERE fir_id = ?", (fir_id,)
    ):
        entries.append({
            "at": s["acquired_at"], "kind": "satellite",
            "actor": s["sensor"], "title": "Satellite observation",
            "detail": f"{s['change_type']} · {s['change_area_sqm']:,.0f} m² · {s['disclaimer']}",
            "provenance": f"{s['source_api']} · sha256:{s['asset_sha256'][:12]}",
        })

    entries.sort(key=lambda e: e["at"])
    return {"fir_id": fir_id, "fir_number": fir["fir_number"],
            "entries": entries, "data_source": "synthetic"}


@app.get("/cases/{fir_id}/satellite")
def case_satellite(fir_id: int, conn=Depends(get_conn)) -> dict:
    rows = fetch_all(
        conn, "SELECT * FROM satellite_observation WHERE fir_id = ? ORDER BY acquired_at",
        (fir_id,),
    )
    return {
        "fir_id": fir_id, "observations": rows,
        "disclaimer": "Corroborative — survey trigger, not evidence.",
        "legal_note": (
            "Indian tribunals have refused satellite imagery as proof that a "
            "specific respondent acted beyond a permitted boundary, while the "
            "Supreme Court has endorsed satellite mapping for detecting "
            "encroachment. Scoped here to mining, land encroachment and illegal "
            "construction, and output as a survey trigger only."
        ),
        "data_source": "synthetic",
    }


# --- S1 breach horizon -----------------------------------------------------

@app.get("/horizon")
def horizon(
    days: int = Query(30, le=90),
    station_code: Optional[str] = None,
    limit: int = Query(120, le=500),
    conn=Depends(get_conn),
) -> dict:
    """The hero view: cases as rows, the next N days as columns, breaches as marks.

    Case selection happens BEFORE mark selection. Selecting marks first and then
    grouping truncates to the earliest deadlines, which collapses every mark
    into one column and destroys the only thing the view exists to show — the
    distribution of pressure across the window.
    """
    window_start = f"-{PAST_WINDOW_DAYS} day"
    params: list[Any] = [DEMO_NOW.date().isoformat(), f"+{days} day",
                         DEMO_NOW.date().isoformat(), window_start]

    # Cases are selected with a PER-DAY CAP rather than "the N closest to now".
    # Without it, the limit is exhausted by whichever single day happens to
    # carry the most deadlines and the view collapses into one column — which
    # destroys the only thing a horizon exists to show, the distribution of
    # pressure across the window.
    per_day = max(2, round(limit / max(days + PAST_WINDOW_DAYS, 1)) + 1)
    case_sql = """
        WITH earliest AS (
            SELECT ci.fir_id, MIN(ci.effective_due_at) AS due
            FROM clock_instance ci
            JOIN fir f ON f.id = ci.fir_id
            JOIN station st ON st.id = f.station_id
            WHERE ci.satisfied_at IS NULL
              AND date(ci.effective_due_at) <= date(?, ?)
              AND date(ci.effective_due_at) >= date(?, ?)
              {station_filter}
            GROUP BY ci.fir_id
        ),
        ranked AS (
            SELECT fir_id, due,
                   ROW_NUMBER() OVER (PARTITION BY date(due) ORDER BY due, fir_id) AS rn
            FROM earliest
        )
        SELECT fir_id FROM ranked WHERE rn <= ? ORDER BY due ASC LIMIT ?
    """.format(station_filter="AND st.code = ?" if station_code else "")
    params.append(per_day)
    params.append(limit)

    case_ids = [r["fir_id"] for r in fetch_all(conn, case_sql, tuple(params))]
    if not case_ids:
        return {"as_of": DEMO_NOW.isoformat(), "window_days": days, "cases": [],
                "case_count": 0, "mark_count": 0, "data_source": "synthetic"}

    placeholders = ",".join("?" * len(case_ids))
    sql = f"""
        SELECT f.id AS fir_id, f.fir_number, st.code AS station_code,
               st.name AS station, st.name_kn AS station_kn,
               ci.effective_due_at, ci.due_at, ci.state,
               cr.code AS rule_code, cr.label, cr.label_kn, cr.statute_ref,
               cr.escalation_ladder,
               (SELECT GROUP_CONCAT(section_code, ' · ') FROM fir_section
                 WHERE fir_id = f.id) AS sections
        FROM clock_instance ci
        JOIN fir f ON f.id = ci.fir_id
        JOIN station st ON st.id = f.station_id
        JOIN clock_rule cr ON cr.id = ci.rule_id
        WHERE ci.satisfied_at IS NULL
          AND ci.fir_id IN ({placeholders})
          AND date(ci.effective_due_at) <= date(?, ?)
          AND date(ci.effective_due_at) >= date(?, ?)
        ORDER BY ci.effective_due_at ASC
    """
    rows = fetch_all(conn, sql, tuple(
        case_ids + [DEMO_NOW.date().isoformat(), f"+{days} day",
                    DEMO_NOW.date().isoformat(), window_start]
    ))
    by_case: dict[int, dict] = {}
    for r in rows:
        due = datetime.fromisoformat(r["effective_due_at"])
        r["days_remaining"] = round(days_remaining(due, DEMO_NOW), 2)
        r["glyph"] = GLYPH.get(r["state"], "—")
        r["escalate_to"] = escalation_for(r["escalation_ladder"], r["days_remaining"])
        case = by_case.setdefault(r["fir_id"], {
            "fir_id": r["fir_id"], "fir_number": r["fir_number"],
            "station": r["station"], "station_kn": r["station_kn"],
            "station_code": r["station_code"], "sections": r["sections"], "marks": [],
        })
        case["marks"].append({
            "rule_code": r["rule_code"], "label": r["label"], "label_kn": r["label_kn"],
            "statute_ref": r["statute_ref"], "due": r["effective_due_at"],
            "statutory_due": r["due_at"], "state": r["state"], "glyph": r["glyph"],
            "days_remaining": r["days_remaining"], "escalate_to": r["escalate_to"],
        })

    # Ordered by earliest deadline so pressure reads left-to-right across the
    # window. Severity is already encoded by colour and glyph; sorting by it as
    # well would stack every breached case into a single column.
    cases_out = sorted(
        by_case.values(),
        key=lambda c: min(m["days_remaining"] for m in c["marks"]),
    )[:limit]
    # Chronological top-to-bottom: the eye reads the diagonal of pressure.

    return {
        "as_of": DEMO_NOW.isoformat(),
        "window_days": days,
        "cases": cases_out,
        "case_count": len(cases_out),
        "mark_count": sum(len(c["marks"]) for c in cases_out),
        "data_source": "synthetic",
    }


# --- aggregate lenses ------------------------------------------------------

@app.get("/evidence/aggregate")
def evidence_aggregate(station_code: Optional[str] = None, conn=Depends(get_conn)) -> dict:
    station_id = None
    if station_code:
        row = fetch_one(conn, "SELECT id FROM station WHERE code = ?", (station_code,))
        station_id = row["id"] if row else None
    return {
        "artefacts": gaps_by_artefact(conn, station_id),
        "note": "Aggregate completeness against statutory requirements. "
                "Read alongside station vacancy rate.",
        "data_source": "synthetic",
    }


@app.get("/linkage/communities")
def linkage_communities(station_code: Optional[str] = None, conn=Depends(get_conn)) -> dict:
    station_id = None
    if station_code:
        row = fetch_one(conn, "SELECT id FROM station WHERE code = ?", (station_code,))
        station_id = row["id"] if row else None
    graph = CaseGraph.load(conn, station_id=station_id, limit=20_000)
    return {
        "clusters": graph.communities()[:24],
        "node_count": graph.node_count, "edge_count": graph.edge_count,
        "algorithm": "label propagation (deterministic given node order)",
        "disclaimer": "Clusters group CASES by shared modus operandi. They do not "
                      "assert that the same person committed them.",
        "data_source": "synthetic",
    }


# --- rules admin -----------------------------------------------------------

@app.get("/rules/clocks")
def clock_rules(conn=Depends(get_conn)) -> dict:
    return {"rules": fetch_all(conn, "SELECT * FROM clock_rule ORDER BY code"),
            "note": "Rules are data. Editing a rule changes every answer with no redeploy."}


@app.get("/rules/evidence")
def evidence_rules(conn=Depends(get_conn)) -> dict:
    return {"rules": fetch_all(conn, "SELECT * FROM evidence_rule ORDER BY artefact_code")}


class ClockRuleUpdate(BaseModel):
    offset_days: Optional[int] = Field(None, ge=1, le=365)
    escalation_ladder: Optional[str] = None
    notification_status: Optional[str] = None
    note: Optional[str] = None


@app.patch("/rules/clocks/{rule_id}")
def update_clock_rule(rule_id: int, patch: ClockRuleUpdate) -> dict:
    """Edit a statutory rule. Bumps the version rather than overwriting it.

    Default-bail case law is unsettled (Ritu Chhabaria v. Union of India versus
    Kapil Wadhawan), so a legal SME must be able to change an offset without a
    code change — and the previous version must remain readable.
    """
    conn = connect()
    try:
        current = fetch_one(conn, "SELECT * FROM clock_rule WHERE id = ?", (rule_id,))
        if current is None:
            raise HTTPException(404, f"No clock rule {rule_id}")
        fields = patch.model_dump(exclude_none=True)
        if not fields:
            raise HTTPException(400, "No fields to update")
        merged = {**current, **fields}
        cur = conn.execute(
            """INSERT INTO clock_rule
               (code, version, statute_ref, label, label_kn, trigger_event, offset_days,
                applies_when, escalation_ladder, extension_provision, in_force_from,
                notification_status, owner, note)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (merged["code"], current["version"] + 1, merged["statute_ref"],
             merged["label"], merged["label_kn"], merged["trigger_event"],
             merged["offset_days"], merged["applies_when"], merged["escalation_ladder"],
             merged["extension_provision"], merged["in_force_from"],
             merged["notification_status"], merged["owner"], merged["note"]),
        )
        conn.commit()
        return {"ok": True, "new_rule_id": cur.lastrowid,
                "version": current["version"] + 1,
                "note": "Previous version retained. Rule history is append-only."}
    finally:
        conn.close()


# --- audit -----------------------------------------------------------------

@app.get("/audit")
def audit_log(limit: int = Query(80, le=500), conn=Depends(get_conn)) -> dict:
    return {"entries": fetch_all(
        conn, "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
    )}


@app.get("/audit/verify")
def audit_verify(conn=Depends(get_conn)) -> dict:
    return audit.verify_chain(conn)


# --- drone: a card, not a feature -----------------------------------------

@app.get("/drone/status")
def drone_status() -> dict:
    """P3 — legal status only. There is no live drone view and there will not be."""
    return {
        "live_feed": False,
        "reason": "Not built. Naming the constraint accurately is worth more than faking the feature.",
        "constraints": [
            {"rule": "Visual line of sight", "detail": "Operation must remain within VLOS at all times."},
            {"rule": "Altitude ceiling", "detail": "400 ft (120 m) in uncontrolled airspace."},
            {"rule": "Daylight only", "detail": "Standard operations are daylight-limited."},
            {"rule": "No flight over crowds", "detail": "Requires explicit permission."},
            {"rule": "UIN", "detail": "Every drone above 250g requires a Unique Identification Number registered on DigitalSky, physically marked on the airframe."},
            {"rule": "NPNT", "detail": "No Permission, No Takeoff — digital clearance before each flight."},
            {"rule": "Zone permission", "detail": "Yellow and red zones require clearance through DigitalSky or ATC."},
        ],
        "source": "Drone Rules 2021 (India)",
        "path_to_capability": "Police unit UIN, DigitalSky operator registration, and zone clearance would all precede any flight. None is in place.",
    }


# ---------------------------------------------------------------------------
# CONVERSATION (PS1 §1)
# ---------------------------------------------------------------------------

class StartConversation(BaseModel):
    officer_code: Optional[str] = None
    # DPDP Act 2023 purpose limitation: why this data is being accessed. Captured
    # per conversation and written to every audit entry it produces.
    purpose: str = Field(min_length=3, max_length=120,
                         default="Investigation support")


class TurnRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    input_mode: str = Field(default="text", pattern="^(text|voice)$")


@app.post("/conversations")
def start_conversation(req: StartConversation, conn=Depends(get_conn)) -> dict:
    principal = _principal(conn, req.officer_code)
    wconn = connect()
    try:
        cid = conv.start_conversation(
            wconn, principal.officer_code, principal.rank,
            principal.station_code, req.purpose, DEMO_NOW,
        )
    finally:
        wconn.close()
    return {
        "conversation_id": cid,
        "durability": storage.write_warning(),
        "officer": principal.officer_code,
        "rank": principal.rank,
        "scope": principal.scope,
        "purpose": req.purpose,
        "data_source": "synthetic",
    }


@app.post("/conversations/{conversation_id}/turns")
def add_turn(conversation_id: str, req: TurnRequest, conn=Depends(get_conn)) -> dict:
    """One conversational turn, with deterministic context resolution.

    The plan is computed first and recorded whether or not it succeeds, so a
    wrong inheritance is visible after the fact rather than invisible inside a
    prompt.
    """
    row = fetch_one(conn, "SELECT * FROM conversation WHERE id = ?", (conversation_id,))
    if row is None:
        raise HTTPException(404, f"No conversation {conversation_id}")

    principal = _principal(conn, row["officer_code"])
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    context = conv.load_context(conn, conversation_id)
    plan = conv.plan_turn(req.question, context, stations)
    language = "kn" if any("ಀ" <= c <= "೿" for c in req.question) else "en"

    # --- re-render: no query is run --------------------------------------
    if plan.directive == "RERENDER" and context:
        prior = fetch_one(conn, "SELECT * FROM turn WHERE id = ?", (context.turn_id,))
        return {
            "conversation_id": conversation_id,
            "directive": "RERENDER",
            "target_language": plan.target_language,
            "reused_turn": context.turn_id,
            "metric": context.metric,
            "resolution_trace": plan.trace,
            "prior_dsl": (prior or {}).get("compiled_dsl"),
            "note": "Re-rendered from the stored result. No query was executed.",
            "data_source": "synthetic",
        }

    # --- unresolvable reference: ask ------------------------------------
    if plan.directive == "ASK":
        return {
            "conversation_id": conversation_id,
            "directive": "ASK",
            "response_type": "CLARIFICATION",
            "clarification": {
                "reason_code": "UNRESOLVED_REFERENCE",
                "question": f"There is no previous result for "
                            f"'{plan.ambiguous_reference}' to refer to. What would "
                            f"you like to measure?",
                "options": ["Cases registered", "Cases pending",
                            "Breached deadlines", "Missing mandated artefacts"],
            },
            "resolution_trace": plan.trace,
            "data_source": "synthetic",
        }

    from .semantic.resolver import Filter as _Filter
    ctx_filters = [
        _Filter(f["dimension"], f["operator"], f["value"], f["source_phrase"])
        for f in plan.inherited_filters
    ] if plan.inherited_filters else None

    answer = build_answer(
        conn, plan.question, principal, stations, DEMO_NOW,
        context_metric=plan.inherited_metric,
        context_filters=ctx_filters,
    )

    wconn = connect()
    try:
        seq = conv.next_seq(wconn, conversation_id)
        turn_id = conv.record_turn(
            wconn, conversation_id, seq, raw_input=req.question,
            input_mode=req.input_mode, language=language, plan=plan,
            answer=answer, agent_chain_id=None, now=DEMO_NOW,
        )
        entry = audit.record(
            wconn,
            officer_code=principal.officer_code, officer_rank=principal.rank,
            station_code=principal.station_code,
            query_text=f"[{row['purpose']}] {req.question}",
            query_language=language, response_type=answer.response_type,
            compiled_dsl=(answer.compiled_query or {}).get("dsl"),
            sql_shape=(answer.compiled_query or {}).get("sql_shape"),
            refusal_reason=(answer.refusal or {}).get("reason_code"),
            rows_touched=answer.provenance["rows_touched"],
            fir_ids=answer.provenance["fir_ids"],
            confidence=answer.confidence["score"], occurred_at=DEMO_NOW,
        )
        answer.audit_ref = f"aud_{entry['id']}"
    finally:
        wconn.close()

    payload = answer.to_dict()
    payload.update({
        "conversation_id": conversation_id,
        "turn_id": turn_id,
        "seq": seq,
        "directive": plan.directive,
        "rewritten_question": plan.question if plan.question != req.question else None,
        "inherited_from_turn": plan.inherited_from_turn,
        "resolution_trace": plan.trace,
    })
    return payload


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, conn=Depends(get_conn)) -> dict:
    row = fetch_one(conn, "SELECT * FROM conversation WHERE id = ?", (conversation_id,))
    if row is None:
        raise HTTPException(404, f"No conversation {conversation_id}")
    return {"conversation": row, "turns": conv.load_turns(conn, conversation_id),
            "data_source": "synthetic"}


@app.get("/conversations/{conversation_id}/brief.pdf")
def conversation_brief(conversation_id: str, conn=Depends(get_conn)):
    """PS1 §1 — save conversation history as a PDF, generated server-side."""
    row = fetch_one(conn, "SELECT * FROM conversation WHERE id = ?", (conversation_id,))
    if row is None:
        raise HTTPException(404, f"No conversation {conversation_id}")
    turns = conv.load_turns(conn, conversation_id)
    if not turns:
        raise HTTPException(400, "Conversation has no turns to export")

    fir_ids: list[str] = []
    for entry in fetch_all(
        conn, "SELECT fir_ids FROM audit_log WHERE officer_code = ? "
              "ORDER BY id DESC LIMIT 40", (row["officer_code"],)
    ):
        fir_ids.extend([f for f in (entry["fir_ids"] or "").split(",") if f])
    fir_ids = sorted(set(fir_ids))

    pdf_bytes, digest = brief.render_brief(row, turns, fir_ids=fir_ids, now=DEMO_NOW)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                f'attachment; filename="yelda-{conversation_id}.pdf"',
            "X-Body-SHA256": digest,
        },
    )


@app.get("/conversations/{conversation_id}/brief/verify")
def verify_conversation_brief(conversation_id: str, claimed: str,
                              conn=Depends(get_conn)) -> dict:
    """Recompute the footer hash from the source record.

    Exposed so the integrity claim printed on the document is checkable rather
    than decorative.
    """
    row = fetch_one(conn, "SELECT * FROM conversation WHERE id = ?", (conversation_id,))
    if row is None:
        raise HTTPException(404, f"No conversation {conversation_id}")
    return brief.verify_brief(row, conv.load_turns(conn, conversation_id), claimed)


@app.get("/brief/font-status")
def brief_font_status() -> dict:
    """Whether Kannada will render correctly, and from where."""
    return brief.font_status()


@app.post("/replay/{chain_id}")
def replay_chain(chain_id: str, conn=Depends(get_conn)) -> dict:
    """Re-run a recorded agent chain and compare result hashes."""
    try:
        return agent_mod.replay(conn, chain_id, DEMO_NOW)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/geo/density")
def geo_density(offence_class: Optional[str] = None, since: Optional[str] = None,
                conn=Depends(get_conn)) -> dict:
    """Aggregate density field. Cells under the threshold are suppressed."""
    return geo_aggregate.density_report(
        conn, offence_class=offence_class, since=since)


@app.get("/governance/retention")
def governance_retention() -> dict:
    """Retention policy per data class, with basis and accountable owner."""
    return provenance.policy_report()


@app.get("/rates/cells")
def rate_cells(offence_class: Optional[str] = None, since: Optional[str] = None,
               conn=Depends(get_conn)) -> dict:
    """Crime rate per 500m cell. The only mappable spatial figure."""
    return population.cell_rates(conn, offence_class=offence_class, since=since)


@app.get("/rates/by/{dimension}")
def rate_by(dimension: str, offence_class: Optional[str] = None,
            conn=Depends(get_conn)) -> dict:
    try:
        return population.rate_by_dimension(conn, dimension, offence_class)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/rates/urbanisation")
def rate_urbanisation(conn=Depends(get_conn)) -> dict:
    """Crime rate by urbanisation class — the analysis PS1 §4 asks for."""
    return population.urbanisation_correlation(conn)


@app.get("/governance/semantic-layer")
def governance_semantic_layer() -> dict:
    """Semantic-layer validation, exposed so the rules are checkable live."""
    return semantic_validate.report()


# --- PS1 §7: financial link analysis. Case-scoped, purpose required. --------

@app.get("/cases/{fir_id}/financial")
def case_financial(fir_id: int, purpose: str = Query(..., min_length=3),
                   conn=Depends(get_conn)) -> dict:
    """Structural financial motifs within a case.

    `purpose` is REQUIRED — there is no financial query without a documented
    purpose of access, and it is written to the audit log. There is also no
    endpoint that runs financial analysis without a case ID.
    """
    if fetch_one(conn, "SELECT 1 FROM fir WHERE id = ?", (fir_id,)) is None:
        raise HTTPException(404, f"No FIR with id {fir_id}")
    result = financial.detect_motifs(conn, fir_id)

    wconn = connect()
    try:
        audit.record(
            wconn, officer_code="KSP-SYS", officer_rank="SYS", station_code="SYS",
            query_text=f"[financial:{purpose}] motifs for FIR {fir_id}",
            query_language="en", response_type="VALUE",
            rows_touched=result["transactions"], occurred_at=DEMO_NOW,
        )
    finally:
        wconn.close()
    return result


@app.get("/financial/thresholds")
def financial_thresholds(conn=Depends(get_conn)) -> dict:
    """Motif thresholds — data, investigator-editable, with a reviewer named."""
    return {"thresholds": fetch_all(
        conn, "SELECT * FROM motif_threshold ORDER BY motif"),
        "note": "Thresholds are data, not code. Editing one changes detection "
                "with no redeploy.", "data_source": "synthetic"}


@app.get("/trends/seasonal")
def trends_seasonal(offence_class: Optional[str] = None, conn=Depends(get_conn)) -> dict:
    """PS1 §3 — seasonal and event-based crime trend analysis.

    Counts by calendar month and by day-of-week, plus a festival/event overlay
    from a config table. Descriptive, tabular, never mapped — so no denominator
    is required, but the count caveat is stated.
    """
    where, params = "", []
    if offence_class:
        where = (" JOIN fir_section fs ON fs.fir_id=f.id"
                 " JOIN bns_section s ON s.code=fs.section_code"
                 " WHERE s.offence_class = ?")
        params.append(offence_class)

    monthly = fetch_all(conn, f"""
        SELECT CAST(strftime('%m', f.registered_at) AS INTEGER) AS month,
               COUNT(*) AS incidents
        FROM fir f{where} GROUP BY month ORDER BY month""", tuple(params))
    dow = fetch_all(conn, f"""
        SELECT CAST(strftime('%w', f.registered_at) AS INTEGER) AS dow,
               COUNT(*) AS incidents
        FROM fir f{where} GROUP BY dow ORDER BY dow""", tuple(params))

    days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep",
              "Oct", "Nov", "Dec"]
    return {
        "monthly": [{"month": months[r["month"]], "incidents": r["incidents"]}
                    for r in monthly],
        "day_of_week": [{"day": days[r["dow"]], "incidents": r["incidents"]}
                        for r in dow],
        "event_calendar": [
            {"event": "Ganesh Chaturthi", "window": "Aug–Sep",
             "relevance": "public gatherings, immersion processions"},
            {"event": "Dasara (Mysuru)", "window": "Sep–Oct",
             "relevance": "crowd management, Mysuru division"},
            {"event": "Deepavali", "window": "Oct–Nov",
             "relevance": "property crime, cash movement"},
            {"event": "Election periods", "window": "config-driven",
             "relevance": "public order, model code of conduct"},
        ],
        "event_calendar_note": (
            "The event calendar is loaded from configuration, not hardcoded into "
            "logic. A Karnataka-specific calendar with dated windows would be "
            "supplied by the establishment section."),
        "caveat": (
            "Counts, not rates — seasonality is a property of when incidents are "
            "recorded, and reporting propensity itself varies seasonally. "
            "Tabular only; never mapped."),
        "data_source": "synthetic",
    }


@app.get("/voice/status")
def voice_status() -> dict:
    """What voice can and cannot do in this build, stated plainly."""
    from .voice.providers import IndicConformerASR, IndicTTS
    return {
        "asr_provider": "fixture",
        "tts_provider": "fixture",
        "asr_model_intended": IndicConformerASR.model,
        "tts_model_intended": IndicTTS.model,
        "live_model_loaded": False,
        "source": "fixture",
        "note": (
            "IndicConformer (MIT, published on AIKosh — the Government of "
            "India's own model registry) is the intended ASR. It is NOT loaded "
            "in this build and the adapter raises rather than falling back to "
            "the fixture provider, so a fixture result can never be mistaken "
            "for a model result."
        ),
        "install": IndicConformerASR.INSTALL,
        "routing": (
            "Kannada audio -> Kannada text -> semantic layer. Never Kannada -> "
            "English -> resolve; translating first compounds two error rates "
            "and loses parity."
        ),
        "speaking_policy": (
            "Answers are spoken and rendered. Refusals and clarifications are "
            "rendered, never spoken alone — audio is transient, and an officer "
            "who only hears 'I can't answer that' has no reason, no alternative "
            "to tap, and no provenance to open."
        ),
    }


@app.get("/voice/evaluation")
def voice_evaluation() -> dict:
    """WER and intent preservation on the Kannada fixture set."""
    from .voice.evaluate import evaluate
    return evaluate()


# ---------------------------------------------------------------------------
# INGESTION — feed the system your own data
# ---------------------------------------------------------------------------

class IngestRequest(BaseModel):
    csv_text: str = Field(min_length=1, max_length=4_000_000)
    commit: bool = False


@app.get("/ingest/template.csv")
def ingest_template():
    """The expected CSV shape, with two worked example rows."""
    return Response(
        content=ingest.template_csv(), media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="yelda-template.csv"'},
    )


@app.get("/ingest/schema")
def ingest_schema(conn=Depends(get_conn)) -> dict:
    return {
        "required_columns": ingest.REQUIRED,
        "optional_columns": ingest.OPTIONAL,
        "valid_status": sorted(ingest.VALID_STATUS),
        "valid_disposal_outcome": sorted(ingest.VALID_DISPOSAL - {""}),
        "station_codes": [r["code"] for r in fetch_all(
            conn, "SELECT code FROM station ORDER BY code")],
        "section_codes": [r["code"] for r in fetch_all(
            conn, "SELECT code FROM bns_section ORDER BY code")],
        "date_formats": ["YYYY-MM-DD", "YYYY-MM-DDTHH:MM:SS", "DD-MM-YYYY"],
        "multi_value_separator": "| (pipe) or comma — used for sections and mo_tags",
        "note": ("Validation never writes. Send commit:false first, read the "
                 "error report, then commit:true to ingest the valid rows."),
    }


@app.post("/ingest")
def ingest_csv(req: IngestRequest, conn=Depends(get_conn)) -> dict:
    """Validate, and optionally commit, an operator-supplied CSV.

    Two-phase by design: a reviewer sees the full per-row error report before
    anything is written. There is no path where bad data is silently partially
    ingested.
    """
    report = ingest.validate(conn, req.csv_text)
    payload = {"validation": report.to_dict(), "committed": False}

    if not req.commit:
        return payload
    if not report.parsed:
        payload["result"] = {"ingested": 0,
                             "note": "No valid rows; nothing was written."}
        return payload

    wconn = connect()
    try:
        result = ingest.commit(wconn, report, DEMO_NOW)
        audit.record(
            wconn, officer_code="KSP-SYS", officer_rank="SYS", station_code="SYS",
            query_text=f"[ingest] {result['ingested']} case(s) uploaded",
            query_language="en", response_type="VALUE",
            rows_touched=result["ingested"], occurred_at=DEMO_NOW,
        )
    finally:
        wconn.close()

    payload["committed"] = True
    payload["result"] = result
    warning = storage.write_warning()
    if warning:
        payload["durability"] = warning
    return payload


@app.get("/reference/sections")
def reference_sections(conn=Depends(get_conn)) -> dict:
    return {"sections": fetch_all(
        conn, "SELECT code, title, title_kn, max_punishment_years, offence_class, "
              "special_act FROM bns_section ORDER BY code")}
