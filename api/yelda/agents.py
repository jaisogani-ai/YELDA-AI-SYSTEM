"""S9 — Multi-agent orchestration.

Agents are diary entrants, not chat bubbles.

Each agent produces one ruled row: its initials, the step it performed, what it
read, what it concluded, the citation supporting the conclusion, and elapsed ms.
Rows append downward as work completes. There is no streaming, no "thinking"
state, and no agent-specific colour — agents are differentiated by initials and
left-rule weight alone.

Every agent is deterministic and reads only the governed layer. None of them
calls a language model, because none of them needs to: the work is retrieval and
rule evaluation over a schema that is already modelled. That is a design claim,
not a limitation — an agent that cannot hallucinate is worth more in an evidence
chain than one that writes better prose.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from .engines.clock import GLYPH
from .engines.evidence import gap_report
from .engines.linkage import CaseGraph


@dataclass
class AgentEntry:
    initials: str
    name: str
    step: str
    read: str
    concluded: str
    citation: str
    elapsed_ms: int
    rule_weight: int                       # 1..3, drives the left-rule weight in the UI
    tool_calls: list[dict] = field(default_factory=list)
    finding_count: int = 0


def _clock_agent(conn, fir_id: int, now: datetime) -> AgentEntry:
    started = time.perf_counter()
    rows = [dict(r) for r in conn.execute(
        """SELECT ci.*, cr.code, cr.statute_ref, cr.label, cr.escalation_ladder
           FROM clock_instance ci JOIN clock_rule cr ON cr.id = ci.rule_id
           WHERE ci.fir_id = ? ORDER BY ci.effective_due_at""",
        (fir_id,),
    ).fetchall()]
    live = [r for r in rows if r["satisfied_at"] is None]
    breached = [r for r in live if r["state"] == "breached"]
    urgent = [r for r in live if r["state"] in ("urgent", "watch")]

    if breached:
        first = breached[0]
        concluded = (
            f"{len(breached)} statutory deadline(s) breached. Earliest: "
            f"{first['label']} due {first['effective_due_at'][:10]}."
        )
        citation = first["statute_ref"]
    elif urgent:
        first = urgent[0]
        concluded = (
            f"{first['label']} falls due {first['effective_due_at'][:10]} "
            f"({GLYPH[first['state']]} {first['state']})."
        )
        citation = first["statute_ref"]
    else:
        concluded = "No live statutory deadline inside the watch window."
        citation = "BNSS 187, 193"

    return AgentEntry(
        initials="CLK", name="Deadline reader", step="Read statutory clocks",
        read=f"{len(rows)} clock instances against {len({r['code'] for r in rows})} rules",
        concluded=concluded, citation=citation,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        rule_weight=3 if breached else (2 if urgent else 1),
        finding_count=len(breached) + len(urgent),
        tool_calls=[{"tool": "clock_instance.select", "fir_id": fir_id, "rows": len(rows)}],
    )


def _evidence_agent(conn, fir_id: int, now: datetime) -> AgentEntry:
    started = time.perf_counter()
    report = gap_report(conn, fir_id, now)
    missing = report["missing"]
    if missing:
        first = missing[0]
        concluded = (
            f"{len(missing)} mandated artefact(s) absent. Earliest requirement: "
            f"{first['label']} ({first['statute_ref']}), outstanding "
            f"{first['days_outstanding']} days."
        )
        citation = first["statute_ref"]
    else:
        concluded = "All artefacts mandated for this offence class are on file."
        citation = "BNSS 105, 176(3)"

    return AgentEntry(
        initials="EVD", name="Evidence ledger", step="Checked mandated artefacts",
        read=f"{report['required_count']} requirements for offence class "
             f"'{report['offence_class']}'",
        concluded=concluded, citation=citation,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        rule_weight=3 if len(missing) >= 3 else (2 if missing else 1),
        finding_count=len(missing),
        tool_calls=[
            {"tool": "evidence_rule.evaluate", "rules": report["required_count"]},
            {"tool": "evidence_artefact.select", "present": report["present_count"]},
        ],
    )


def _linkage_agent(conn, fir_id: int, now: datetime) -> AgentEntry:
    started = time.perf_counter()
    graph = CaseGraph.load(conn, limit=8000)
    neighbours = graph.neighbours(fir_id)
    if neighbours:
        top = neighbours[0]
        concluded = (
            f"{len(neighbours)} case(s) share modus operandi markers. Strongest: "
            f"{top['fir_number']} at weight {top['weight']}."
        )
        citation = f"{top['fir_number']} — {top['explanation']}"
    else:
        concluded = "No other case shares enough markers to record a link."
        citation = "fir_link (empty)"

    return AgentEntry(
        initials="LNK", name="Case linkage", step="Traversed case graph",
        read=f"{graph.node_count} linked cases, {graph.edge_count} edges",
        concluded=concluded, citation=citation,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        rule_weight=2 if len(neighbours) >= 3 else 1,
        finding_count=len(neighbours),
        tool_calls=[{"tool": "fir_link.traverse", "neighbours": len(neighbours)}],
    )


def _geo_agent(conn, fir_id: int, now: datetime) -> AgentEntry:
    started = time.perf_counter()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM satellite_observation WHERE fir_id = ? ORDER BY acquired_at DESC",
        (fir_id,),
    ).fetchall()]
    if rows:
        obs = rows[0]
        concluded = (
            f"{obs['sensor']} on {obs['acquired_at'][:10]} shows "
            f"{obs['change_type'].replace('_', ' ')} over "
            f"{obs['change_area_sqm']:,.0f} m². Survey trigger only."
        )
        citation = f"{obs['sensor']} · {obs['source_api']} · sha256:{obs['asset_sha256'][:12]}"
    else:
        concluded = "No satellite observation is scoped to this case type."
        citation = "Scoped to mining, encroachment and illegal construction only."

    return AgentEntry(
        initials="GEO", name="Geo-verification", step="Checked satellite record",
        read=f"{len(rows)} observation(s)",
        concluded=concluded, citation=citation,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        rule_weight=2 if rows else 1,
        finding_count=len(rows),
        tool_calls=[{"tool": "satellite_observation.select", "rows": len(rows)}],
    )


AGENTS: list[Callable] = [_clock_agent, _evidence_agent, _linkage_agent, _geo_agent]


def run_case_review(conn, fir_id: int, now: datetime | None = None) -> dict:
    """Run every agent against one case and return the ledger.

    Sequential and deterministic: the same case produces the same ledger in the
    same order, which is what makes an entry citable.
    """
    now = now or datetime.now()
    started = time.perf_counter()
    entries = [agent(conn, fir_id, now) for agent in AGENTS]
    findings = sum(e.finding_count for e in entries)
    return {
        "fir_id": fir_id,
        "entries": [e.__dict__ for e in entries],
        "total_elapsed_ms": int((time.perf_counter() - started) * 1000),
        "finding_count": findings,
        "ran_at": now.replace(microsecond=0).isoformat(),
        "data_source": "synthetic",
        "note": (
            "Each entry is a diary entry: what the agent read, what it concluded, "
            "and the citation supporting it. No agent produces a person-level "
            "assessment."
        ),
    }
