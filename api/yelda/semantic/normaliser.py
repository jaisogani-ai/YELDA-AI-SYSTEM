"""Socket ① — the optional paraphrase normaliser.

ARCHITECTURE.md names exactly one place an LLM may sit in this system, and this
is it. Everything here exists to keep the blast radius of a hallucination at
"the refusal stands" rather than "a wrong number reached a chargesheet".

FIVE CONSTRAINTS, each enforced below and each covered by a test.

  1. OFF BY DEFAULT.
     `YELDA_NORMALISER` unset -> NullNormaliser -> the system is byte-identical
     to the air-gapped build. No key, no import, no outbound call. The 98.2%
     holdout result is a result about the deterministic path and stays that way.

  2. SECOND CHANCE ONLY.
     The normaliser is never consulted for a question the deterministic resolver
     already answered. It runs only after an UNRESOLVED_METRIC refusal. So the
     worst case is a refusal that stays a refusal — it is arithmetically
     incapable of turning a correct answer into a wrong one.

  3. IT NEVER SEES CASE DATA.
     The only things sent are the officer's question and the governed metric
     vocabulary from layer.yaml. No FIR text, no party names, no rows, no
     schema, no results. `build_prompt` takes no connection and no rows, and a
     test asserts the signature stays that way.

  4. EGRESS GUARD.
     Even the question is withheld if it looks like it carries identifiers — FIR
     numbers, phone numbers, Aadhaar-shaped digit runs. Under DPDP Act 2023 a
     transfer needs a lawful basis; the defensible position is to transmit a
     governed vocabulary lookup, never a person.

  5. THE OUTPUT IS NOT TRUSTED.
     Whatever comes back is fed to the same `resolve()` as any typed question.
     It resolves to a governed metric or the refusal stands. The model cannot
     name a table, write a predicate, or reach the compiler.

Provenance records both the original and the rephrasing, so an answer that was
reached via this path says so on its face.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Protocol

from .resolver import load_layer

# Small, fast, and bounded. This is a vocabulary lookup, not a reasoning task:
# thinking is disabled and effort is low so a station terminal does not wait.
#
# Thinking must be disabled EXPLICITLY. On this model an omitted `thinking`
# field runs adaptive thinking, and `max_tokens` caps thinking plus output
# together — 256 tokens of reasoning would consume the whole budget and return
# a truncated response with no `rephrased` field, silently degrading socket ①
# to a no-op on every call.
MODEL = "claude-sonnet-5"
MAX_TOKENS = 256
# A hung inference call must never wedge a police query. One attempt, four
# seconds, then the deterministic refusal is returned unchanged.
TIMEOUT_SECONDS = 4.0
MAX_RETRIES = 0

# Beyond this the text is a narrative, not a question, and narratives are where
# complainant detail lives.
MAX_QUESTION_CHARS = 200


@dataclass(frozen=True)
class Paraphrase:
    """What happened at socket ①, recorded for provenance."""
    original: str
    rephrased: str | None
    applied: bool
    reason: str
    provider: str = "none"
    model: str | None = None

    def to_dict(self) -> dict:
        return {
            "applied": self.applied,
            "reason": self.reason,
            "provider": self.provider,
            "model": self.model,
            "original": self.original,
            "rephrased": self.rephrased,
        }


class Normaliser(Protocol):
    def rephrase(self, question: str) -> Paraphrase: ...


# ---------------------------------------------------------------------------
# Egress guard
# ---------------------------------------------------------------------------

# Deliberately over-broad. A false positive costs one refusal that would have
# been a refusal anyway; a false negative sends a person's identifier to a
# third-party processor.
_IDENTIFIER_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("fir number", re.compile(r"\b\d{1,4}\s*/\s*(19|20)\d{2}\b")),
    ("long digit run", re.compile(r"\b\d{6,}\b")),
    ("phone number", re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")),
    ("email address", re.compile(r"\S+@\S+\.\S+")),
    ("explicit identifier", re.compile(r"\b(aadhaar|aadhar|imei|passport)\b", re.I)),
]


def egress_block_reason(question: str) -> str | None:
    """Return why this text must not leave the deployment, or None if it may.

    Returning a reason is not a failure path — it is the designed behaviour for
    anything that looks like it carries a person.
    """
    if len(question) > MAX_QUESTION_CHARS:
        return f"question exceeds {MAX_QUESTION_CHARS} characters"
    for label, pattern in _IDENTIFIER_PATTERNS:
        if pattern.search(question):
            return f"question contains what looks like a {label}"
    return None


# ---------------------------------------------------------------------------
# The vocabulary the model is allowed to steer toward
# ---------------------------------------------------------------------------

def governed_vocabulary() -> list[str]:
    """Metric labels from layer.yaml — the entire target vocabulary.

    Labels, not names, not SQL, not dimensions. The model is being asked to say
    the same thing in the layer's words; it is not being shown how anything is
    computed.
    """
    return sorted({m["label"] for m in load_layer()["metrics"]})


def build_prompt(question: str, vocabulary: list[str]) -> str:
    """Assemble the entire model input.

    Takes a question and a word list. No connection parameter, no rows
    parameter, no principal — there is no argument through which case data
    could arrive, which is the point.
    """
    listed = "\n".join(f"- {label}" for label in vocabulary)
    return (
        "You restate a police officer's question using a fixed vocabulary of "
        "reporting measures. You are not answering it and you have no data.\n\n"
        "Available measures:\n"
        f"{listed}\n\n"
        "Restate the question below so it names one of these measures directly, "
        "preserving any place name and any time period exactly as written. "
        "If the question is not asking for one of these measures, return null — "
        "do not choose the closest one.\n\n"
        f"Question: {question}"
    )


_SCHEMA = {
    "type": "object",
    "properties": {
        "rephrased": {
            "type": ["string", "null"],
            "description": "The restated question, or null if no measure fits.",
        }
    },
    "required": ["rephrased"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------------------
# Implementations
# ---------------------------------------------------------------------------

class NullNormaliser:
    """The default. Does nothing, needs nothing, reaches nothing."""

    def rephrase(self, question: str) -> Paraphrase:
        return Paraphrase(
            original=question, rephrased=None, applied=False,
            reason="normaliser disabled; deterministic resolution only",
        )


class ClaudeNormaliser:
    """Socket ①, backed by Claude.

    The SDK is imported inside the constructor rather than at module scope so
    that an installation without it — the default deployment — cannot fail on
    import, and so a static scan can see that no module-level LLM dependency
    exists anywhere in the query path.
    """

    provider = "anthropic"

    def __init__(self) -> None:
        import anthropic  # noqa: PLC0415 — deliberate; see docstring

        self._client = anthropic.Anthropic(
            timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES,
        )
        self._vocabulary = governed_vocabulary()

    def rephrase(self, question: str) -> Paraphrase:
        blocked = egress_block_reason(question)
        if blocked:
            return Paraphrase(
                original=question, rephrased=None, applied=False,
                reason=f"withheld from egress: {blocked}",
                provider=self.provider,
            )

        try:
            response = self._client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                thinking={"type": "disabled"},
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": _SCHEMA},
                },
                messages=[{
                    "role": "user",
                    "content": build_prompt(question, self._vocabulary),
                }],
            )
        except Exception as exc:                                # noqa: BLE001
            # Any failure — no credential, rate limit, timeout, refusal — leaves
            # the deterministic refusal standing. Availability of the police
            # system does not depend on availability of an inference API.
            return Paraphrase(
                original=question, rephrased=None, applied=False,
                reason=f"normaliser unavailable: {type(exc).__name__}",
                provider=self.provider, model=MODEL,
            )

        rephrased = _extract(response)
        if not rephrased or rephrased.strip() == question.strip():
            return Paraphrase(
                original=question, rephrased=None, applied=False,
                reason="no governed rephrasing offered",
                provider=self.provider, model=MODEL,
            )

        return Paraphrase(
            original=question, rephrased=rephrased.strip(), applied=True,
            reason="rephrased into governed vocabulary; re-resolved deterministically",
            provider=self.provider, model=MODEL,
        )


def _extract(response) -> str | None:
    """Pull the one field out of a structured response. Never raises."""
    import json

    for block in getattr(response, "content", []):
        if getattr(block, "type", None) != "text":
            continue
        try:
            parsed = json.loads(block.text)
        except (ValueError, TypeError):
            continue
        value = parsed.get("rephrased") if isinstance(parsed, dict) else None
        if isinstance(value, str) and value.strip():
            return value
    return None


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------

def get_normaliser() -> Normaliser:
    """Resolve the configured normaliser.

    Absent or unrecognised configuration yields the null implementation, so the
    failure mode of a typo in deployment config is the air-gapped default rather
    than an unexpected outbound call.
    """
    configured = os.environ.get("YELDA_NORMALISER", "").strip().lower()
    if configured != "claude":
        return NullNormaliser()
    try:
        return ClaudeNormaliser()
    except Exception:                                           # noqa: BLE001
        return NullNormaliser()
