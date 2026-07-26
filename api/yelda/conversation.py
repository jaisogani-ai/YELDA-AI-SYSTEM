"""Context-aware multi-turn conversation (PS1 §1).

    "How many dacoity cases in Hubballi this quarter?"   -> 47
    "And Belagavi?"                                      -> same metric, new district
    "Which of those breach in the next week?"            -> carries both, adds a clock predicate
    "Show it in Kannada."                                -> re-renders, no re-query

HOW THIS RESOLVES, AND HOW IT DELIBERATELY DOES NOT

Anaphora is resolved *in the semantic layer* against an explicit
`ResolutionContext`, deterministically. Chat history is never concatenated into
a prompt and handed to a model to sort out. Two reasons:

  1. Auditability. Every inheritance decision is recorded in `resolution_trace`
     and rendered in the Provenance Drawer, so an officer can see exactly why
     "those" meant what it meant. "The model inferred it" is not an answer that
     survives cross-examination.

  2. Failure mode. A model asked to resolve a reference will always resolve it.
     A deterministic resolver can return "I cannot tell what 'those' refers to"
     and ask — which is the correct behaviour and the one that keeps a wrong
     number off an officer's screen.

Language is per-turn, not per-session. The canonical resolution is stored
language-independently, so "show it in Kannada" re-renders the stored result
rather than re-running the query.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from .semantic.resolver import Filter, normalise

# --- markers --------------------------------------------------------------
# Each is a deliberate, declared surface form. Adding a marker is a semantic
# decision, so they live here in one readable block rather than being inferred.

CONTINUATION = [
    "and ", "what about", "how about", "same for", "also for", "and for",
    "ಮತ್ತು ", "ಇನ್ನು", "ಅದೇ ರೀತಿ",
]

REFINEMENT = [
    "which of those", "of those", "among them", "from those", "of these",
    "which of them", "narrow", "only the ones",
    "ಅವುಗಳಲ್ಲಿ", "ಅದರಲ್ಲಿ",
]

RERENDER_KN = ["in kannada", "show it in kannada", "translate to kannada",
               "ಕನ್ನಡದಲ್ಲಿ", "ಕನ್ನಡದಲ್ಲಿ ತೋರಿಸಿ"]
RERENDER_EN = ["in english", "show it in english", "ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ"]

# Bare pronouns with no independent content.
PRONOUNS = ["those", "them", "these", "it", "that one", "ಅವು", "ಅವುಗಳು", "ಅದು"]


@dataclass
class ResolutionContext:
    """What the conversation currently 'means'.

    Deliberately small. A context that accumulates everything cannot be
    explained to an officer, and cannot be reasoned about when it goes wrong.
    """
    turn_id: str | None = None
    metric: str | None = None
    filters: list[dict] = field(default_factory=list)
    group_by: list[str] = field(default_factory=list)
    language: str = "en"
    result_summary: str | None = None
    fir_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TurnResolution:
    """The decision about how this turn relates to the previous one."""
    question: str                       # possibly rewritten to be self-contained
    directive: str                      # QUERY | RERENDER | ASK
    inherited_metric: str | None = None
    inherited_filters: list[dict] = field(default_factory=list)
    inherited_from_turn: str | None = None
    target_language: str | None = None
    trace: list[str] = field(default_factory=list)
    ambiguous_reference: str | None = None


def _word_match(haystack: str, needle: str) -> bool:
    """Whole-word containment, Unicode-aware.

    Substring matching is wrong here and was a real bug: "Belagavi City" contains
    "it", so a bare-pronoun check on substrings classified a perfectly clear
    follow-up as an unresolvable reference.
    """
    pattern = r"(?<![\w\u0c80-\u0cff])" + re.escape(needle.strip()) + \
              r"(?![\w\u0c80-\u0cff])"
    return re.search(pattern, haystack) is not None


def _has(question: str, markers: list[str]) -> str | None:
    q = normalise(question)
    for m in markers:
        n = normalise(m)
        if " " in n.strip():
            if n.strip() in q:            # multi-word phrases: plain containment
                return m
        elif _word_match(q, n):
            return m
    return None


def _is_bare_pronoun_reference(question: str) -> str | None:
    """True when the question is essentially a pronoun with no new content."""
    q = normalise(question)
    tokens = [t for t in re.findall(r"[\w\u0c80-\u0cff]+", q) if len(t) > 1]
    if len(tokens) > 6:
        return None
    # A pronoun alongside a proper noun is not a bare reference — "and Belagavi
    # City" carries new content and must be treated as a continuation.
    for p in PRONOUNS:
        if _word_match(q, normalise(p)):
            return p
    return None


def plan_turn(
    question: str,
    context: ResolutionContext | None,
    stations: list[dict] | None = None,
) -> TurnResolution:
    """Decide how this turn relates to the conversation so far.

    Returns a plan, not an answer. The plan is recorded whether or not it is
    acted on, so a wrong inheritance is visible after the fact.
    """
    question = unicodedata.normalize("NFC", question.strip())
    trace: list[str] = []

    # --- 1. re-render, no re-query ------------------------------------
    if context and context.metric:
        if _has(question, RERENDER_KN):
            trace.append("Detected a language re-render request (Kannada).")
            trace.append(f"Reusing stored result from turn {context.turn_id}; no query run.")
            return TurnResolution(question, "RERENDER", context.metric,
                                  context.filters, context.turn_id, "kn", trace)
        if _has(question, RERENDER_EN):
            trace.append("Detected a language re-render request (English).")
            trace.append(f"Reusing stored result from turn {context.turn_id}; no query run.")
            return TurnResolution(question, "RERENDER", context.metric,
                                  context.filters, context.turn_id, "en", trace)

    # --- 2. no context: nothing to inherit -----------------------------
    if context is None or context.metric is None:
        pronoun = _is_bare_pronoun_reference(question)
        if pronoun:
            trace.append(
                f"Question refers to '{pronoun}' but there is no previous turn "
                "to resolve it against."
            )
            return TurnResolution(question, "ASK", trace=trace,
                                  ambiguous_reference=pronoun)
        trace.append("First substantive turn; nothing inherited.")
        return TurnResolution(question, "QUERY", trace=trace)

    # --- 3. continuation: same measure, new slice ----------------------
    marker = _has(question, CONTINUATION)
    if marker:
        rewritten = _strip_markers(question, CONTINUATION)
        trace.insert(0, f"Detected continuation marker '{marker.strip()}'.")
        trace.append(f"Inherited measure '{context.metric}' from turn {context.turn_id}.")
        return TurnResolution(rewritten, "QUERY", context.metric,
                              context.filters, context.turn_id, trace=trace)

    # --- 4. refinement: same measure and slice, plus a new predicate ----
    marker = _has(question, REFINEMENT)
    if marker:
        rewritten = _strip_markers(question, REFINEMENT + PRONOUNS)
        trace.insert(0, f"Detected refinement marker '{marker.strip()}'.")
        trace.append(
            f"Carried measure '{context.metric}' and "
            f"{len(context.filters)} filter(s) from turn {context.turn_id}."
        )
        return TurnResolution(rewritten, "QUERY", context.metric,
                              context.filters, context.turn_id, trace=trace)

    # --- 5. bare pronoun with a context to resolve against -------------
    pronoun = _is_bare_pronoun_reference(question)
    if pronoun:
        trace.append(
            f"Resolved '{pronoun}' to the result of turn {context.turn_id} "
            f"(measure '{context.metric}')."
        )
        rewritten = _strip_markers(question, PRONOUNS)
        return TurnResolution(rewritten, "QUERY", context.metric,
                              context.filters, context.turn_id, trace=trace)

    # --- 6. self-contained question ------------------------------------
    trace.append("Question is self-contained; previous context not inherited.")
    return TurnResolution(question, "QUERY", trace=trace)


def _strip_markers(question: str, markers: list[str]) -> str:
    """Remove conversational glue, leaving only the new content of the turn.

    The measure and the carried filters are supplied to the resolver as objects,
    not pasted back into the text — so this only has to remove words, never
    invent them.
    """
    out = question
    for m in markers:
        out = re.sub(
            r"(?<![\w\u0c80-\u0cff])" + re.escape(m.strip()) + r"(?![\w\u0c80-\u0cff])",
            " ", out, flags=re.IGNORECASE,
        )
    return re.sub(r"\s+", " ", out).strip(" ?.,")


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def new_conversation_id(officer_code: str, now: datetime) -> str:
    """A conversation id must be unique. It is not a content hash.

    This previously hashed `officer|now`, and `now` is DEMO_NOW — a frozen
    constant — so every conversation an officer ever opened collapsed onto one
    id. Combined with INSERT OR IGNORE below, each new session silently attached
    to the first one: it inherited that thread's measure, so a bare follow-up
    like "and Belagavi?" resolved against a stranger's earlier turn and returned
    a confident statewide number with no Belagavi filter on it. The declared
    purpose-of-access was discarded too, while queries kept logging under the
    original purpose — an audit-integrity defect, not just a context bug.

    Determinism in this system is a property of ANSWERS — the compiled query,
    the rule table, the replayable agent chain. Identity is not an answer, and
    making it derivable was the mistake. 128 bits of entropy.
    """
    raw = f"{officer_code}|{now.isoformat()}|{secrets.token_hex(16)}".encode()
    return "conv_" + hashlib.sha256(raw).hexdigest()[:18]


def new_turn_id(conversation_id: str, seq: int) -> str:
    return f"{conversation_id}_t{seq:03d}"


def start_conversation(conn, officer_code: str, officer_rank: str,
                       station_code: str, purpose: str, now: datetime) -> str:
    cid = new_conversation_id(officer_code, now)
    # A plain INSERT, deliberately. `OR IGNORE` turned an id collision into a
    # silent attach to somebody else's thread; if identity generation ever
    # regresses, this must fail loudly instead of corrupting the audit record.
    conn.execute(
        "INSERT INTO conversation VALUES (?,?,?,?,?,?,?)",
        (cid, officer_code, officer_rank, station_code, purpose,
         now.replace(microsecond=0).isoformat(), None),
    )
    conn.commit()
    return cid


def record_turn(conn, conversation_id: str, seq: int, *, raw_input: str,
                input_mode: str, language: str, plan: TurnResolution,
                answer, agent_chain_id: str | None, now: datetime) -> str:
    tid = new_turn_id(conversation_id, seq)
    compiled = answer.compiled_query or {}
    # Store the filters ACTUALLY APPLIED, not the ones inherited. Storing the
    # inherited set meant a self-contained first turn recorded an empty filter
    # list, so every follow-up inherited nothing — the context was silently
    # always empty while the traces claimed otherwise.
    applied_filters = compiled.get("filters") or plan.inherited_filters
    conn.execute(
        """INSERT INTO turn
           (id, conversation_id, seq, supersedes_turn_id, raw_input, input_mode,
            detected_language, resolved_metric, resolved_filters, resolved_group_by,
            inherited_from_turn, resolution_trace, compiled_dsl, result_hash,
            response_type, refusal_reason, agent_chain_id, latency_ms, occurred_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (tid, conversation_id, seq, None, raw_input, input_mode, language,
         (compiled.get("metrics_used") or [None])[0],
         json.dumps(applied_filters, ensure_ascii=False),
         json.dumps(compiled.get("group_by", []), ensure_ascii=False),
         plan.inherited_from_turn,
         json.dumps(plan.trace, ensure_ascii=False),
         compiled.get("dsl"), answer.response_hash, answer.response_type,
         (answer.refusal or {}).get("reason_code"), agent_chain_id,
         answer.latency_ms, now.replace(microsecond=0).isoformat()),
    )
    conn.execute("UPDATE conversation SET last_turn_at = ? WHERE id = ?",
                 (now.replace(microsecond=0).isoformat(), conversation_id))
    conn.commit()
    return tid


def load_context(conn, conversation_id: str) -> ResolutionContext | None:
    """Rebuild context from the last turn that actually produced a value."""
    row = conn.execute(
        """SELECT * FROM turn
           WHERE conversation_id = ? AND response_type = 'VALUE'
           ORDER BY seq DESC LIMIT 1""",
        (conversation_id,),
    ).fetchone()
    if row is None:
        return None
    r = dict(row)
    return ResolutionContext(
        turn_id=r["id"],
        metric=r["resolved_metric"],
        filters=json.loads(r["resolved_filters"] or "[]"),
        group_by=json.loads(r["resolved_group_by"] or "[]"),
        language=r["detected_language"],
    )


def next_seq(conn, conversation_id: str) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) + 1 FROM turn WHERE conversation_id = ?",
        (conversation_id,),
    ).fetchone()
    return int(row[0])


def load_turns(conn, conversation_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM turn WHERE conversation_id = ? ORDER BY seq", (conversation_id,)
    ).fetchall()]


def context_from_answer(answer, plan: TurnResolution, turn_id: str,
                        language: str) -> ResolutionContext:
    compiled = answer.compiled_query or {}
    # Filters actually applied win over filters merely inherited: a turn that
    # replaced the district filter must not leave the old district in context.
    filters: list[dict] = compiled.get("filters") or list(plan.inherited_filters)
    return ResolutionContext(
        turn_id=turn_id,
        metric=(compiled.get("metrics_used") or [None])[0],
        filters=filters,
        group_by=compiled.get("group_by", []),
        language=language,
        result_summary=None,
        fir_ids=(answer.provenance or {}).get("fir_ids", [])[:5],
    )


def filters_to_dicts(filters: list[Filter]) -> list[dict]:
    return [
        {"dimension": f.dimension, "operator": f.operator,
         "value": f.value, "source_phrase": f.source_phrase}
        for f in filters
    ]
