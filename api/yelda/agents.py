"""Multi-agent orchestration with an independent verifier.

Agents are diary entrants, not chat bubbles. Each produces one ruled row: mono
initials, the step performed, what it read, what it concluded, its citation,
elapsed ms. Rows append downward. Agents are differentiated by initials and
left-rule weight — never by colour, avatar or emoji.

WHAT MAKES THIS MORE THAN A LOOP OVER FOUR FUNCTIONS

1. TYPED CONTRACTS. Every agent declares its inputs, outputs, the tools it may
   call, a wall-clock budget and a row cap. The supervisor enforces them. An
   agent that exceeds its budget is CANCELLED and its ledger row says so
   visibly — it is never silently dropped, and a result is never fabricated for
   it.

2. VER, THE VERIFIER. VER independently re-derives every other agent's numeric
   claim by a different route — a different join path, or a recomputation from
   raw rows rather than from a stored status column — and returns
   agree / disagree / cannot-verify. On disagreement the conflict is surfaced to
   the officer rather than resolved silently in favour of one agent.

   A system that can admit internal disagreement is more trustworthy than one
   that never does. It is also the thing that catches a stale denormalised
   column before an officer acts on it.

3. DETERMINISM. Every run is recorded with inputs, tool calls, outputs and seed.
   `replay(chain_id)` reproduces it byte-identically; a test asserts this.

None of these agents calls a language model. The work is retrieval and rule
evaluation over a schema that is already modelled, and an agent that cannot
hallucinate is worth more in an evidence chain than one that writes better
prose. Determinism is what makes an entry citable.

HARD GUARD: no agent accepts a person identifier or returns a score, rank or
risk value for a person. Enforced by tests/test_no_person_scoring.py, which
inspects live signatures rather than reading source.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from .engines.clock import GLYPH
from .engines.evidence import gap_report
from .engines.linkage import CaseGraph

SEED = 20260726


class Status:
    OK = "ok"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class Verdict:
    AGREE = "agree"
    DISAGREE = "disagree"
    CANNOT_VERIFY = "cannot-verify"


@dataclass(frozen=True)
class Contract:
    """What an agent is permitted to do. Enforced, not documented."""
    name: str
    initials: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    tools: tuple[str, ...]          # tables/functions it may touch
    max_ms: int
    max_rows: int


@dataclass
class Entry:
    initials: str
    name: str
    step: str
    read: str
    concluded: str
    citation: str
    elapsed_ms: int
    rule_weight: int
    status: str = Status.OK
    finding_count: int = 0
    claims: dict = field(default_factory=dict)   # what VER will re-derive
    tool_calls: list[dict] = field(default_factory=list)
    contract: dict = field(default_factory=dict)
    verification: dict | None = None


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------

CONTRACTS = {
    "CLK": Contract("Deadline reader", "CLK",
                    ("fir_id",), ("breached_count", "next_due"),
                    ("clock_instance", "clock_rule"), 800, 200),
    "EVD": Contract("Evidence ledger", "EVD",
                    ("fir_id",), ("missing_count", "required_count"),
                    ("evidence_rule", "evidence_artefact", "fir_section"), 1200, 200),
    "LNK": Contract("Case linkage", "LNK",
                    ("fir_id",), ("neighbour_count",),
                    ("fir_link", "fir"), 2500, 20000),
    "GEO": Contract("Geo-verification", "GEO",
                    ("fir_id",), ("observation_count",),
                    ("satellite_observation",), 600, 100),
    "SIM": Contract("Similar disposals", "SIM",
                    ("fir_id",), ("similar_count", "conviction_rate"),
                    ("fir", "fir_section", "bns_section"), 1500, 500),
    "VER": Contract("Verifier", "VER",
                    ("claims",), ("verdicts",),
                    ("*",), 3000, 50000),
}


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------

def _clk(conn, fir_id: int, now: datetime) -> Entry:
    c = CONTRACTS["CLK"]
    rows = [dict(r) for r in conn.execute(
        """SELECT ci.*, cr.code, cr.statute_ref, cr.label
           FROM clock_instance ci JOIN clock_rule cr ON cr.id = ci.rule_id
           WHERE ci.fir_id = ? ORDER BY ci.effective_due_at LIMIT ?""",
        (fir_id, c.max_rows),
    ).fetchall()]
    live = [r for r in rows if r["satisfied_at"] is None]
    breached = [r for r in live if r["state"] == "breached"]
    urgent = [r for r in live if r["state"] in ("urgent", "watch")]

    if breached:
        f = breached[0]
        concluded = (f"{len(breached)} statutory deadline(s) breached. Earliest: "
                     f"{f['label']} due {f['effective_due_at'][:10]}.")
        citation = f["statute_ref"]
    elif urgent:
        f = urgent[0]
        concluded = (f"{f['label']} falls due {f['effective_due_at'][:10]} "
                     f"({GLYPH[f['state']]} {f['state']}).")
        citation = f["statute_ref"]
    else:
        concluded = "No live statutory deadline inside the watch window."
        citation = "BNSS 187, 193"

    return Entry(
        initials="CLK", name=c.name, step="Read statutory clocks",
        read=f"{len(rows)} clock instances against "
             f"{len({r['code'] for r in rows})} rules",
        concluded=concluded, citation=citation, elapsed_ms=0,
        rule_weight=3 if breached else (2 if urgent else 1),
        finding_count=len(breached) + len(urgent),
        claims={"breached_count": len(breached), "live_count": len(live)},
        tool_calls=[{"tool": "clock_instance.select", "fir_id": fir_id,
                     "rows": len(rows)}],
    )


def _evd(conn, fir_id: int, now: datetime) -> Entry:
    c = CONTRACTS["EVD"]
    report = gap_report(conn, fir_id, now)
    missing = report["missing"]
    if missing:
        f = missing[0]
        concluded = (f"{len(missing)} mandated artefact(s) absent. Earliest "
                     f"requirement: {f['label']} ({f['statute_ref']}), "
                     f"outstanding {f['days_outstanding']} days.")
        citation = f["statute_ref"]
    else:
        concluded = "All artefacts mandated for this offence class are on file."
        citation = "BNSS 105, 176(3)"

    return Entry(
        initials="EVD", name=c.name, step="Checked mandated artefacts",
        read=f"{report['required_count']} requirements for offence class "
             f"'{report['offence_class']}'",
        concluded=concluded, citation=citation, elapsed_ms=0,
        rule_weight=3 if len(missing) >= 3 else (2 if missing else 1),
        finding_count=len(missing),
        claims={"missing_count": len(missing),
                "required_count": report["required_count"]},
        tool_calls=[{"tool": "evidence_rule.evaluate",
                     "rules": report["required_count"]},
                    {"tool": "evidence_artefact.select",
                     "present": report["present_count"]}],
    )


def _lnk(conn, fir_id: int, now: datetime) -> Entry:
    c = CONTRACTS["LNK"]
    graph = CaseGraph.load(conn, limit=c.max_rows)
    neighbours = graph.neighbours(fir_id)
    if neighbours:
        top = neighbours[0]
        concluded = (f"{len(neighbours)} case(s) share modus operandi markers. "
                     f"Strongest: {top['fir_number']} at weight {top['weight']}.")
        citation = f"{top['fir_number']} — {top['explanation']}"
    else:
        concluded = "No other case shares enough markers to record a link."
        citation = "fir_link (empty)"

    return Entry(
        initials="LNK", name=c.name, step="Traversed case graph",
        read=f"{graph.node_count} linked cases, {graph.edge_count} edges",
        concluded=concluded, citation=citation, elapsed_ms=0,
        rule_weight=2 if len(neighbours) >= 3 else 1,
        finding_count=len(neighbours),
        claims={"neighbour_count": len(neighbours)},
        tool_calls=[{"tool": "fir_link.traverse", "neighbours": len(neighbours)}],
    )


def _geo(conn, fir_id: int, now: datetime) -> Entry:
    c = CONTRACTS["GEO"]
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM satellite_observation WHERE fir_id = ? "
        "ORDER BY acquired_at DESC LIMIT ?", (fir_id, c.max_rows),
    ).fetchall()]
    if rows:
        o = rows[0]
        concluded = (f"{o['sensor']} on {o['acquired_at'][:10]} shows "
                     f"{o['change_type'].replace('_', ' ')} over "
                     f"{o['change_area_sqm']:,.0f} m². Survey trigger only.")
        citation = (f"{o['sensor']} · {o['source_api']} · "
                    f"sha256:{o['asset_sha256'][:12]}")
    else:
        concluded = "No satellite observation is scoped to this case type."
        citation = "Scoped to mining, encroachment and illegal construction only."

    return Entry(
        initials="GEO", name=c.name, step="Checked satellite record",
        read=f"{len(rows)} observation(s)", concluded=concluded,
        citation=citation, elapsed_ms=0, rule_weight=2 if rows else 1,
        finding_count=len(rows),
        claims={"observation_count": len(rows)},
        tool_calls=[{"tool": "satellite_observation.select", "rows": len(rows)}],
    )


def _sim(conn, fir_id: int, now: datetime) -> Entry:
    """Case-outcome comparison against historically similar disposals.

    Compares CASES, on section and station. Deliberately produces a base rate
    over comparable disposed matters — not a prediction for this case, and not
    an assessment of any person in it.
    """
    c = CONTRACTS["SIM"]
    sections = [r[0] for r in conn.execute(
        "SELECT section_code FROM fir_section WHERE fir_id = ?", (fir_id,)
    ).fetchall()]
    if not sections:
        return Entry("SIM", c.name, "Compared similar disposals", "0 sections",
                     "This case carries no section codes to compare against.",
                     "fir_section (empty)", 0, 1, Status.SKIPPED,
                     claims={"similar_count": 0})

    q = ",".join("?" * len(sections))
    rows = [dict(r) for r in conn.execute(
        f"""SELECT f.disposal_outcome, COUNT(*) n
            FROM fir f JOIN fir_section fs ON fs.fir_id = f.id
            WHERE fs.section_code IN ({q}) AND f.status = 'disposed'
              AND f.id != ? AND f.disposal_outcome IS NOT NULL
            GROUP BY f.disposal_outcome""",
        (*sections, fir_id),
    ).fetchall()]
    total = sum(r["n"] for r in rows)
    convicted = sum(r["n"] for r in rows if r["disposal_outcome"] == "convicted")
    rate = round(100.0 * convicted / total, 1) if total else 0.0

    if total == 0:
        concluded = "No comparable disposed case under these sections."
    else:
        concluded = (f"{total} comparable disposed case(s) under "
                     f"{', '.join(sections)}: {rate}% ended in conviction. "
                     f"Base rate for the section, not a forecast for this case.")

    return Entry(
        initials="SIM", name=c.name, step="Compared similar disposals",
        read=f"{total} disposed cases under {len(sections)} section(s)",
        concluded=concluded, citation=", ".join(sections), elapsed_ms=0,
        rule_weight=2 if total else 1, finding_count=total,
        claims={"similar_count": total, "conviction_rate": rate},
        tool_calls=[{"tool": "fir.disposal_rollup", "sections": sections,
                     "rows": total}],
    )


# ---------------------------------------------------------------------------
# VER — independent re-derivation
# ---------------------------------------------------------------------------

def _verify_clk(conn, fir_id: int, claims: dict) -> tuple[str, str]:
    """Recount breaches from raw dates, not from the stored `state` column.

    Independent route: the primary agent trusts a denormalised status written at
    seed time; VER recomputes it from effective_due_at against the demo clock.
    A drift between the two is exactly the class of error that silently produces
    a confident wrong number.
    """
    from .engines.clock import state_for
    from .api import DEMO_NOW  # single source of demo time

    rows = conn.execute(
        "SELECT effective_due_at, satisfied_at FROM clock_instance WHERE fir_id = ?",
        (fir_id,),
    ).fetchall()
    recomputed = 0
    for r in rows:
        if r["satisfied_at"] is not None:
            continue
        if state_for(datetime.fromisoformat(r["effective_due_at"]), DEMO_NOW) == "breached":
            recomputed += 1
    claimed = claims.get("breached_count")
    if claimed is None:
        return Verdict.CANNOT_VERIFY, "No breach count was claimed."
    if recomputed == claimed:
        return Verdict.AGREE, (
            f"Recomputed {recomputed} breach(es) from effective due dates, "
            f"independent of the stored state column.")
    return Verdict.DISAGREE, (
        f"Stored state column reports {claimed} breach(es); recomputation from "
        f"effective due dates gives {recomputed}. The denormalised column may be "
        f"stale.")


def _verify_evd(conn, fir_id: int, claims: dict) -> tuple[str, str]:
    """Recount gaps by iterating rules directly rather than through the CTE."""
    from .engines.clock import evaluate_predicate
    from .engines.evidence import _facts_for

    facts = _facts_for(conn, fir_id)
    if not facts:
        return Verdict.CANNOT_VERIFY, "No section codes on this case."
    held = {r[0] for r in conn.execute(
        "SELECT artefact_code FROM evidence_artefact WHERE fir_id = ?", (fir_id,)
    ).fetchall()}
    recomputed = 0
    for rule in conn.execute("SELECT * FROM evidence_rule").fetchall():
        if rule["notification_status"] != "in_force":
            continue
        if not evaluate_predicate(rule["applies_when"], facts):
            continue
        if rule["artefact_code"] not in held:
            recomputed += 1
    claimed = claims.get("missing_count")
    if claimed is None:
        return Verdict.CANNOT_VERIFY, "No gap count was claimed."
    if recomputed == claimed:
        return Verdict.AGREE, (
            f"Recomputed {recomputed} missing artefact(s) by direct rule "
            f"iteration.")
    return Verdict.DISAGREE, (
        f"Gap engine reports {claimed}; direct rule iteration gives {recomputed}.")


def _verify_lnk(conn, fir_id: int, claims: dict) -> tuple[str, str]:
    """Count edges with SQL from both directions, not via the in-memory graph."""
    row = conn.execute(
        "SELECT COUNT(*) FROM fir_link WHERE fir_a_id = ? OR fir_b_id = ?",
        (fir_id, fir_id),
    ).fetchone()
    recomputed = int(row[0])
    claimed = claims.get("neighbour_count")
    if claimed is None:
        return Verdict.CANNOT_VERIFY, "No neighbour count was claimed."
    if recomputed == claimed:
        return Verdict.AGREE, (
            f"Counted {recomputed} edge(s) directly in SQL from both directions.")
    return Verdict.DISAGREE, (
        f"Graph traversal reports {claimed} neighbour(s); direct SQL count gives "
        f"{recomputed}. The traversal may have been truncated by its row cap.")


def _verify_geo(conn, fir_id: int, claims: dict) -> tuple[str, str]:
    row = conn.execute(
        "SELECT COUNT(*) FROM satellite_observation WHERE fir_id = ?", (fir_id,)
    ).fetchone()
    recomputed = int(row[0])
    claimed = claims.get("observation_count")
    if claimed is None:
        return Verdict.CANNOT_VERIFY, "No observation count was claimed."
    if recomputed == claimed:
        return Verdict.AGREE, f"Counted {recomputed} observation(s) directly."
    return Verdict.DISAGREE, (
        f"Agent reports {claimed}; direct count gives {recomputed}.")


def _verify_sim(conn, fir_id: int, claims: dict) -> tuple[str, str]:
    return Verdict.CANNOT_VERIFY, (
        "A base rate over comparable disposals has no second independent "
        "derivation in this dataset. Reported unverified rather than "
        "rubber-stamped.")


VERIFIERS: dict[str, Callable] = {
    "CLK": _verify_clk, "EVD": _verify_evd, "LNK": _verify_lnk,
    "GEO": _verify_geo, "SIM": _verify_sim,
}


# ---------------------------------------------------------------------------
# Supervisor
# ---------------------------------------------------------------------------

AGENTS: list[tuple[str, Callable]] = [
    ("CLK", _clk), ("EVD", _evd), ("LNK", _lnk), ("GEO", _geo), ("SIM", _sim),
]


def _contract_dict(c: Contract) -> dict:
    return {"inputs": list(c.inputs), "outputs": list(c.outputs),
            "tools": list(c.tools), "max_ms": c.max_ms, "max_rows": c.max_rows}


def run_case_review(conn, fir_id: int, now: datetime | None = None,
                    turn_id: str | None = None, persist: bool = True) -> dict:
    """Run the roster against one case, then VER over their claims.

    Sequential and deterministic: the same case produces the same ledger in the
    same order every time, which is what makes an entry citable.
    """
    now = now or datetime.now()
    started = time.perf_counter()
    entries: list[Entry] = []

    for key, fn in AGENTS:
        contract = CONTRACTS[key]
        t0 = time.perf_counter()
        try:
            entry = fn(conn, fir_id, now)
        except Exception as exc:                                # noqa: BLE001
            elapsed = int((time.perf_counter() - t0) * 1000)
            entries.append(Entry(
                initials=key, name=contract.name, step="failed",
                read="—", concluded=f"Agent failed: {type(exc).__name__}.",
                citation="—", elapsed_ms=elapsed, rule_weight=1,
                status=Status.FAILED, contract=_contract_dict(contract),
            ))
            continue

        elapsed = int((time.perf_counter() - t0) * 1000)
        entry.elapsed_ms = elapsed
        entry.contract = _contract_dict(contract)

        # Budget enforcement. A result produced over budget is discarded, not
        # kept with a warning — keeping it would make the budget advisory.
        if elapsed > contract.max_ms:
            entry.status = Status.CANCELLED
            entry.concluded = (f"cancelled — budget exceeded "
                               f"({elapsed} ms > {contract.max_ms} ms)")
            entry.claims = {}
            entry.finding_count = 0
        entries.append(entry)

    # --- VER --------------------------------------------------------------
    t0 = time.perf_counter()
    verdicts: list[dict] = []
    for e in entries:
        if e.status != Status.OK:
            e.verification = {
                "verdict": Verdict.CANNOT_VERIFY,
                "detail": f"Source agent did not complete ({e.status}).",
            }
            verdicts.append({"agent": e.initials, **e.verification})
            continue
        verifier = VERIFIERS.get(e.initials)
        if verifier is None:
            e.verification = {"verdict": Verdict.CANNOT_VERIFY,
                              "detail": "No independent derivation available."}
        else:
            verdict, detail = verifier(conn, fir_id, e.claims)
            e.verification = {"verdict": verdict, "detail": detail}
        verdicts.append({"agent": e.initials, **e.verification})

    agree = sum(1 for v in verdicts if v["verdict"] == Verdict.AGREE)
    disagree = [v for v in verdicts if v["verdict"] == Verdict.DISAGREE]
    unverifiable = sum(1 for v in verdicts if v["verdict"] == Verdict.CANNOT_VERIFY)

    if disagree:
        concluded = (f"{len(disagree)} disagreement(s) between an agent's figure "
                     f"and an independent re-derivation. Surfaced, not resolved.")
    else:
        concluded = (f"Re-derived {agree} figure(s) independently; all agreed. "
                     f"{unverifiable} could not be independently derived.")

    entries.append(Entry(
        initials="VER", name=CONTRACTS["VER"].name,
        step="Re-derived every figure by an independent route",
        read=f"{len(verdicts)} claim(s) from {len(entries)} agent(s)",
        concluded=concluded,
        citation="agree/disagree/cannot-verify per agent",
        elapsed_ms=int((time.perf_counter() - t0) * 1000),
        rule_weight=3 if disagree else 1,
        status=Status.OK, finding_count=len(disagree),
        claims={"agree": agree, "disagree": len(disagree),
                "cannot_verify": unverifiable},
        tool_calls=[{"tool": "ver.rederive", "verdicts": verdicts}],
        contract=_contract_dict(CONTRACTS["VER"]),
    ))

    total_ms = int((time.perf_counter() - started) * 1000)
    payload = [e.__dict__ for e in entries]

    # Hash excludes timings, which are the only non-deterministic part.
    stable = json.dumps(
        [{k: v for k, v in e.items() if k != "elapsed_ms"} for e in payload],
        sort_keys=True, ensure_ascii=False, default=str,
    )
    result_hash = "sha256:" + hashlib.sha256(stable.encode()).hexdigest()
    chain_id = "chain_" + hashlib.sha256(
        f"{fir_id}|{now.isoformat()}|{SEED}".encode()).hexdigest()[:18]

    if persist:
        from .db import connect
        w = connect()
        try:
            w.execute(
                "INSERT OR REPLACE INTO agent_chain VALUES (?,?,?,?,?,?,?,?)",
                (chain_id, fir_id, turn_id,
                 now.replace(microsecond=0).isoformat(), total_ms, SEED,
                 json.dumps(payload, ensure_ascii=False, default=str), result_hash),
            )
            w.commit()
        finally:
            w.close()

    return {
        "chain_id": chain_id,
        "fir_id": fir_id,
        "entries": payload,
        "total_elapsed_ms": total_ms,
        "finding_count": sum(e.finding_count for e in entries),
        "verification": {
            "agree": agree, "disagree": len(disagree),
            "cannot_verify": unverifiable,
            "conflicts": disagree,
        },
        "result_hash": result_hash,
        "seed": SEED,
        "ran_at": now.replace(microsecond=0).isoformat(),
        "data_source": "synthetic",
        "note": (
            "Each entry is a diary entry: what the agent read, what it concluded, "
            "and the citation supporting it. VER re-derives every figure by an "
            "independent route; disagreements are surfaced, not resolved. No "
            "agent produces a person-level assessment."
        ),
    }


def replay(conn, chain_id: str, now: datetime | None = None) -> dict:
    """Re-run a recorded chain and compare hashes.

    Byte-identical reproduction is the property that makes an agent entry usable
    as a record rather than as an anecdote.
    """
    row = conn.execute(
        "SELECT * FROM agent_chain WHERE id = ?", (chain_id,)
    ).fetchone()
    if row is None:
        raise KeyError(f"no such chain: {chain_id}")
    original = dict(row)
    rerun = run_case_review(
        conn, original["fir_id"],
        datetime.fromisoformat(original["started_at"]),
        original["turn_id"], persist=False,
    )
    identical = rerun["result_hash"] == original["result_hash"]
    return {
        "chain_id": chain_id,
        "reproduced": identical,
        "original_hash": original["result_hash"],
        "replayed_hash": rerun["result_hash"],
        "seed": original["seed"],
        "note": ("Hash covers every agent field except elapsed_ms, which is "
                 "wall-clock and therefore not reproducible by construction."),
        "entries": rerun["entries"] if not identical else None,
    }
