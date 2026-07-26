"""Answer-object builder.

Assembles the only shape the API is allowed to return:

    value + compiled query + row provenance + confidence + refusal path + caveat

Multi-candidate generation with execution-feedback reranking happens here. The
resolver returns up to four candidate readings of a question; each is compiled
and executed, and a candidate that returns rows outranks one that resolves more
confidently but returns nothing. That is cheap on SQLite and it converts a
whole class of near-miss resolutions into correct answers.

Refusal is a response type, not an exception.
"""

from __future__ import annotations

import hashlib
import json
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from ..dsl.compiler import CompiledQuery, Principal, compile_query
from ..semantic.normaliser import Normaliser, Paraphrase, get_normaliser
from . import computed
from ..semantic.resolver import (
    CONFIDENCE_FLOOR,
    ClarificationSignal,
    RefusalSignal,
    Resolution,
    refusal_by_code,
    resolve,
)

SEMANTIC_VERSION = "2026.07.26-r3"

# Provenance FIR sampling. Showing every FIR id behind a 4,000-row aggregate is
# noise; showing none is unaccountable. Twenty is enough to spot-check.
PROVENANCE_SAMPLE = 20

# The provenance stamp on the overwhelming majority of answers: resolved from
# the officer's own words, first pass, nothing sent anywhere.
NOT_NORMALISED = Paraphrase(
    original="", rephrased=None, applied=False,
    reason="resolved deterministically on the first pass",
)


@dataclass
class AnswerObject:
    answer_id: str
    response_type: str
    value: dict | None
    compiled_query: dict | None
    provenance: dict
    confidence: dict
    refusal: dict | None
    clarification: dict | None
    caveat: str
    audit_ref: str | None
    response_hash: str
    latency_ms: int
    alternatives: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _detect_language(text: str) -> str:
    for ch in text:
        if "ಀ" <= ch <= "೿":
            return "kn"
    return "en"


def _answer_id(question: str, now: datetime) -> str:
    raw = f"{question}|{now.isoformat()}".encode()
    return "ans_" + hashlib.sha256(raw).hexdigest()[:20]


def _hash_response(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def _confidence_tier(score: float) -> str:
    if score >= 0.72:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

def _execute(conn, compiled: CompiledQuery) -> tuple[list[dict], str | None]:
    try:
        rows = [dict(r) for r in conn.execute(compiled.sql, compiled.params).fetchall()]
        return rows, None
    except Exception as exc:                              # noqa: BLE001
        return [], f"{type(exc).__name__}: {exc}"


def _provenance_firs(conn, compiled: CompiledQuery, principal: Principal) -> list[str]:
    """FIR numbers behind the answer. Sampled, scoped, and never unbounded."""
    if "fir" not in compiled.tables:
        return []
    scope_sql, scope_params = ("fir.station_id = ?", [principal.station_id])
    if principal.scope == "district":
        scope_sql, scope_params = (
            "fir.station_id IN (SELECT id FROM station WHERE district = ?)",
            [principal.district],
        )
    elif principal.scope == "division":
        scope_sql, scope_params = (
            "fir.station_id IN (SELECT id FROM station WHERE division = "
            "(SELECT division FROM station WHERE id = ?))",
            [principal.station_id],
        )
    sql = (
        f"SELECT fir_number FROM fir WHERE {scope_sql} "
        f"ORDER BY registered_at DESC LIMIT {PROVENANCE_SAMPLE}"
    )
    try:
        return [r[0] for r in conn.execute(sql, scope_params).fetchall()]
    except Exception:                                      # noqa: BLE001
        return []


def _rerank(results: list[tuple[Resolution, CompiledQuery, list[dict], str | None]]):
    """Execution-feedback reranking.

    A candidate that executed and returned rows beats one that resolved higher
    but returned nothing. An error demotes a candidate below every clean one.
    """
    def key(item):
        resolution, _compiled, rows, error = item
        has_rows = 1 if rows and any(r.get("value") is not None for r in rows) else 0
        clean = 0 if error else 1
        return (clean, has_rows, resolution.score)

    return sorted(results, key=key, reverse=True)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_answer(
    conn,
    question: str,
    principal: Principal,
    stations: list[dict] | None = None,
    now: datetime | None = None,
    context_metric: str | None = None,
    context_filters: list | None = None,
    normaliser: Normaliser | None = None,
) -> AnswerObject:
    """Resolve a question, with one optional second chance on refusal.

    The deterministic path runs first and unconditionally. Socket ① — the
    optional paraphrase normaliser — is consulted ONLY when that path refuses
    for UNRESOLVED_METRIC, and its output is re-resolved by the same
    deterministic machinery. A question the system already answers is never sent
    anywhere, so enabling the normaliser cannot perturb a correct answer; the
    worst case is that a refusal remains a refusal.

    With `YELDA_NORMALISER` unset — the default — this is exactly the air-gapped
    single-pass build.
    """
    started = time.perf_counter()
    now = now or datetime.now()
    question = unicodedata.normalize("NFC", question.strip())

    first = _build_once(
        conn, question, principal, stations, now, context_metric, context_filters,
        started, NOT_NORMALISED,
    )
    if not _is_retryable_refusal(first):
        return first

    paraphrase = (normaliser or get_normaliser()).rephrase(question)
    if not paraphrase.applied or not paraphrase.rephrased:
        # Record that the socket was consulted and declined, so a reviewer can
        # tell "no normaliser configured" from "normaliser found nothing".
        first.provenance["paraphrase"] = paraphrase.to_dict()
        return first

    second = _build_once(
        conn, paraphrase.rephrased, principal, stations, now,
        context_metric, context_filters, started, paraphrase,
    )
    # A rephrasing that also fails to resolve buys nothing; return the original
    # refusal so the officer sees their own words, not the model's.
    if second.response_type == "REFUSAL":
        first.provenance["paraphrase"] = paraphrase.to_dict()
        return first
    return second


def _is_retryable_refusal(answer: AnswerObject) -> bool:
    """Only an unresolved measure is worth a second pass.

    A policy refusal (person-level scoring, protected attributes) must NEVER be
    retried — rephrasing a banned question until it resolves is precisely the
    attack the refusal layer exists to stop.
    """
    return (
        answer.response_type == "REFUSAL"
        and (answer.refusal or {}).get("reason_code") == "UNRESOLVED_METRIC"
    )


def _build_once(
    conn,
    question: str,
    principal: Principal,
    stations: list[dict] | None,
    now: datetime,
    context_metric: str | None,
    context_filters: list | None,
    started: float,
    paraphrase: Paraphrase,
) -> AnswerObject:
    language = _detect_language(question)
    aid = _answer_id(question, now)

    candidates, signal = resolve(
        question, stations=stations, now=now,
        context_metric=context_metric, context_filters=context_filters,
    )

    if isinstance(signal, ClarificationSignal):
        return _clarification_answer(aid, signal, now, started, language)
    if signal is not None:
        return _refusal_answer(aid, signal, now, started, language, paraphrase)

    # Metrics whose value is computed in Python rather than compiled to SQL —
    # rates, whose interval combines denominator error with Poisson uncertainty.
    # Checked before the SQL path because these declare sql: "NULL" and would
    # otherwise raise UnsafeSemanticLayer and surface as UNRESOLVED_METRIC.
    for cand in candidates:
        if computed.is_computed(cand.metric):
            return _computed_answer(
                conn, aid, cand, principal, now, started, language, paraphrase
            )

    executed = []
    for cand in candidates:
        try:
            compiled = compile_query(cand, principal)
        except Exception as exc:                           # noqa: BLE001
            executed.append((cand, None, [], f"compile: {exc}"))
            continue
        rows, error = _execute(conn, compiled)
        executed.append((cand, compiled, rows, error))

    executed = [e for e in executed if e[1] is not None]
    if not executed:
        return _refusal_answer(
            aid, refusal_by_code("UNRESOLVED_METRIC"), now, started, language,
            paraphrase,
        )

    ranked = _rerank(executed)
    resolution, compiled, rows, error = ranked[0]

    if error:
        return _refusal_answer(
            aid,
            refusal_by_code("UNRESOLVED_METRIC", "The measure resolved but the query failed."),
            now, started, language, paraphrase,
        )

    agreeing = sum(
        1 for r, _c, rw, e in ranked
        if not e and rw and rw[0].get("value") == (rows[0].get("value") if rows else None)
    )
    margin = resolution.score - (ranked[1][0].score if len(ranked) > 1 else 0.0)
    score = min(0.97, resolution.score + 0.06 * (agreeing - 1) + (0.05 if rows else -0.22))
    score = round(max(score, 0.05), 3)

    if score < CONFIDENCE_FLOOR:
        return _refusal_answer(
            aid, refusal_by_code("BELOW_CONFIDENCE_THRESHOLD"), now, started, language,
            paraphrase,
        )

    metric = resolution.metric
    is_scalar = not compiled.group_by
    value_payload: dict[str, Any]
    if is_scalar:
        raw = rows[0].get("value") if rows else None
        value_payload = {
            "kind": "scalar",
            "unit": metric.get("unit", "count"),
            "label": metric["label"],
            "label_kn": metric["label_kn"],
            "data": raw,
            "row_count": 1 if rows else 0,
            "row_cap_applied": False,
        }
    else:
        value_payload = {
            "kind": "table",
            "unit": metric.get("unit", "count"),
            "label": metric["label"],
            "label_kn": metric["label_kn"],
            "columns": compiled.group_by + ["value"],
            "data": rows,
            "row_count": len(rows),
            "row_cap_applied": len(rows) >= compiled.row_cap,
        }

    fir_ids = _provenance_firs(conn, compiled, principal)
    provenance = {
        "fir_ids": fir_ids,
        "fir_ids_truncated": len(fir_ids) >= PROVENANCE_SAMPLE,
        "tables_touched": compiled.tables,
        "rows_touched": len(rows),
        "as_of": now.replace(microsecond=0).isoformat(),
        "data_source": "synthetic",
        "semantic_version": SEMANTIC_VERSION,
        "metric_owner": metric["owner"],
        # Inside the hashed body, so an answer cannot later be said to have been
        # reached deterministically when it was not.
        "paraphrase": paraphrase.to_dict(),
    }

    compiled_payload = {
        "dsl": compiled.dsl,
        "sql_shape": compiled.sql_shape.strip(),
        "param_count": len(compiled.params),
        "metrics_used": [compiled.metric_name],
        "group_by": compiled.group_by,
        # Filters are surfaced so a conversation can carry them into the next
        # turn. "And Belagavi?" needs to know what the previous turn filtered on.
        "filters": [
            {"dimension": f.dimension, "operator": f.operator,
             "value": f.value, "source_phrase": f.source_phrase}
            for f in resolution.filters
        ],
        "row_cap": compiled.row_cap,
        "rls_applied": compiled.rls_applied,
        "semantic_version": SEMANTIC_VERSION,
    }

    body = {
        "value": value_payload,
        "compiled_query": compiled_payload,
        "provenance": provenance,
    }

    return AnswerObject(
        answer_id=aid,
        response_type="VALUE",
        value=value_payload,
        compiled_query=compiled_payload,
        provenance=provenance,
        confidence={
            "score": score,
            "tier": _confidence_tier(score),
            "basis": (
                f"intent_margin={margin:.2f}; candidates_agreeing={agreeing}/{len(ranked)}; "
                f"execution_ok=true; rows={len(rows)}"
            ),
        },
        refusal=None,
        clarification=None,
        caveat=metric.get("caveat", f"As of {now.date().isoformat()}."),
        audit_ref=None,
        response_hash=_hash_response(body),
        latency_ms=int((time.perf_counter() - started) * 1000),
        alternatives=[
            {"metric": r.metric_name, "label": r.metric["label"], "score": r.score}
            for r, _c, _rw, e in ranked[1:4] if not e
        ],
    )


def _computed_answer(
    conn, aid: str, resolution: Resolution, principal: Principal,
    now: datetime, started: float, language: str, paraphrase: Paraphrase,
) -> AnswerObject:
    """Answer a computed metric with the same object shape as a compiled one.

    Same provenance, same caveat, same hash discipline. The one honest
    difference is that `sql_shape` says the number came out of a named function
    rather than pretending to show a query that was never run.
    """
    metric = resolution.metric
    try:
        value_payload, rows = computed.compute(conn, resolution, principal)
    except Exception as exc:                                   # noqa: BLE001
        return _refusal_answer(
            aid,
            refusal_by_code("UNRESOLVED_METRIC", f"The measure could not be computed: {exc}"),
            now, started, language, paraphrase,
        )

    if not rows:
        # No rows is not an error, but it must not read as a zero either: a
        # suppressed or out-of-scope result is a different statement from "none
        # happened", and the caveat says which.
        return _refusal_answer(
            aid,
            refusal_by_code(
                "UNRESOLVED_METRIC",
                "No population cell in scope clears the suppression floor, so no "
                "rate can be published for this question.",
            ),
            now, started, language, paraphrase,
        )

    dimension = next((d for d in resolution.group_by if d in computed.GROUPABLE), None)
    compiled_payload = computed.describe(resolution, dimension)
    compiled_payload["semantic_version"] = SEMANTIC_VERSION

    provenance = {
        "fir_ids": [],
        "fir_ids_truncated": False,
        "tables_touched": ["population_cell", "station", "fir"],
        "rows_touched": len(rows),
        "as_of": now.replace(microsecond=0).isoformat(),
        "data_source": "synthetic",
        "semantic_version": SEMANTIC_VERSION,
        "metric_owner": metric["owner"],
        "paraphrase": paraphrase.to_dict(),
    }
    body = {"value": value_payload, "compiled_query": compiled_payload,
            "provenance": provenance}

    return AnswerObject(
        answer_id=aid,
        response_type="VALUE",
        value=value_payload,
        compiled_query=compiled_payload,
        provenance=provenance,
        confidence={
            "score": round(min(0.9, resolution.score), 3),
            "tier": _confidence_tier(min(0.9, resolution.score)),
            "basis": (
                f"computed_metric={metric['name']}; cells_after_suppression={len(rows)}; "
                f"interval=denominator_error+poisson"
            ),
        },
        refusal=None,
        clarification=None,
        caveat=metric.get("caveat", f"As of {now.date().isoformat()}."),
        audit_ref=None,
        response_hash=_hash_response(body),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


def _refusal_answer(
    aid: str, signal: RefusalSignal, now: datetime, started: float, language: str,
    paraphrase: Paraphrase = NOT_NORMALISED,
) -> AnswerObject:
    payload = {"refusal": signal.code, "answer_id": aid}
    return AnswerObject(
        answer_id=aid,
        response_type="REFUSAL",
        value=None,
        compiled_query=None,
        provenance={
            "fir_ids": [],
            "fir_ids_truncated": False,
            "tables_touched": [],
            "rows_touched": 0,
            "as_of": now.replace(microsecond=0).isoformat(),
            "data_source": "synthetic",
            "semantic_version": SEMANTIC_VERSION,
            "metric_owner": None,
            "paraphrase": paraphrase.to_dict(),
        },
        confidence={"score": 0.0, "tier": "low", "basis": f"refused: {signal.code}"},
        clarification=None,
        refusal={
            "reason_code": signal.code,
            "explanation": signal.message,
            "matched_phrase": signal.matched_phrase,
            "nearest_answerable": signal.nearest,
        },
        caveat="No data was read. This question was declined before any query ran.",
        audit_ref=None,
        response_hash=_hash_response(payload),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


def _clarification_answer(
    aid: str, signal: ClarificationSignal, now: datetime, started: float, language: str
) -> AnswerObject:
    """A question asked back. Not an error, and not a refusal.

    The system can answer; it does not yet know which question was asked. Each
    option is a complete, valid next turn, so the officer never has to rephrase
    from scratch.
    """
    payload = {"clarification": signal.code, "answer_id": aid}
    return AnswerObject(
        answer_id=aid,
        response_type="CLARIFICATION",
        value=None,
        compiled_query=None,
        provenance={
            "fir_ids": [], "fir_ids_truncated": False, "tables_touched": [],
            "rows_touched": 0, "as_of": now.replace(microsecond=0).isoformat(),
            "data_source": "synthetic", "semantic_version": SEMANTIC_VERSION,
            "metric_owner": None,
        },
        confidence={"score": 0.0, "tier": "low", "basis": f"ambiguous: {signal.code}"},
        refusal=None,
        clarification={
            "reason_code": signal.code,
            "question": signal.question if language == "en" else signal.question_kn,
            "question_en": signal.question,
            "question_kn": signal.question_kn,
            "options": signal.options,
            "matched_phrase": signal.matched_phrase,
        },
        caveat="No data was read. This question needs one more detail before it can be answered.",
        audit_ref=None,
        response_hash=_hash_response(payload),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
