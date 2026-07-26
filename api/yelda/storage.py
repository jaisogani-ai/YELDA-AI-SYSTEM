"""Storage backend selection, and the honest problem with serverless SQLite.

THE PROBLEM, STATED PLAINLY

Catalyst Functions run on an ephemeral filesystem. A SQLite file bundled with
the function is present and readable on every cold start, but **any write is
lost when the container is recycled**, and two concurrent invocations do not
share a filesystem at all.

That is fine for the read paths — the semantic layer, the DSL compiler, the
clock and evidence engines, the Breach Horizon — because the seeded corpus is
immutable. It is NOT fine for the four write paths:

    audit_log          the tamper-evident chain would silently break
    conversation/turn  multi-turn context would reset between requests
    agent_chain        replay would fail to find its own chain
    fir (ingestion)    an uploaded CSV would vanish

WHAT THIS MODULE DOES ABOUT IT

`backend()` reports which mode is active and, in `serverless_ephemeral` mode,
the API surfaces a warning on every write path rather than pretending the write
succeeded. A write that silently disappears is worse than a write that is
refused, and far worse than one that is labelled.

WHAT IT DOES NOT DO

It does not fake a Data Store. Migrating the four write tables to Catalyst Data
Store is real work — the audit chain in particular needs its append-only
guarantee re-established in a system without SQL triggers — and shipping a
half-adapter that appears to work would be exactly the kind of thing this
project has refused to do everywhere else. `datastore_plan()` returns the
concrete migration, table by table, so the work is scoped rather than hidden.
"""

from __future__ import annotations

import os
from typing import Optional


class Mode:
    LOCAL = "local_sqlite"
    SERVERLESS_RO = "serverless_readonly"
    SERVERLESS_EPHEMERAL = "serverless_ephemeral"
    DATASTORE = "catalyst_datastore"


def is_catalyst() -> bool:
    """True when running inside a Catalyst Function."""
    return any(os.environ.get(k) for k in
               ("CATALYST_PROJECT_ID", "X_ZOHO_CATALYST_PROJECT_ID",
                "CATALYST_FUNCTION_NAME"))


def backend() -> str:
    explicit = os.environ.get("YELDA_STORAGE")
    if explicit in {Mode.LOCAL, Mode.SERVERLESS_RO,
                    Mode.SERVERLESS_EPHEMERAL, Mode.DATASTORE}:
        return explicit
    if is_catalyst():
        # Default to the honest mode: reads work, writes are labelled as
        # non-durable. Never default to something that implies persistence.
        return Mode.SERVERLESS_EPHEMERAL
    return Mode.LOCAL


def writes_are_durable() -> bool:
    return backend() in {Mode.LOCAL, Mode.DATASTORE}


def write_warning() -> Optional[dict]:
    """Attached to every write response when durability is not guaranteed."""
    if writes_are_durable():
        return None
    return {
        "durable": False,
        "backend": backend(),
        "warning": (
            "This write is NOT durable. Catalyst Functions run on an ephemeral "
            "filesystem, so it will be lost when the container recycles and is "
            "not visible to concurrent invocations."
        ),
        "affected": ["audit_log", "conversation", "turn", "agent_chain",
                     "fir (ingestion)"],
        "remedy": "Migrate the write tables to Catalyst Data Store. "
                  "See /governance/storage for the table-by-table plan.",
    }


def status() -> dict:
    return {
        "backend": backend(),
        "running_on_catalyst": is_catalyst(),
        "reads_durable": True,
        "writes_durable": writes_are_durable(),
        "read_note": (
            "The seeded corpus is bundled read-only with the function and is "
            "identical on every cold start. Every read path — semantic layer, "
            "DSL compiler, clock engine, evidence engine, linkage, rates — is "
            "fully functional in every mode."
        ),
        "write_warning": write_warning(),
    }


def datastore_plan() -> dict:
    """The concrete migration, so the remaining work is scoped, not hidden."""
    return {
        "summary": (
            "Four tables need Catalyst Data Store to make writes durable. The "
            "read corpus stays as a bundled SQLite file — it is immutable, and "
            "moving 10,000 immutable rows into Data Store would add latency and "
            "cost for no benefit."
        ),
        "tables": [
            {
                "table": "audit_log",
                "priority": "highest",
                "why": "The tamper-evident hash chain is the governance claim. "
                       "A chain that silently loses links is worse than no chain.",
                "difficulty": "hard",
                "detail": (
                    "SQLite enforces append-only with BEFORE UPDATE/DELETE "
                    "triggers. Data Store has no triggers, so the guarantee "
                    "must be re-established with Catalyst Security Rules "
                    "denying update and delete on the segment, plus the "
                    "existing prev_hash chain as the detection layer. Test "
                    "verify_chain() against Data Store before trusting it."
                ),
            },
            {
                "table": "conversation + turn",
                "priority": "high",
                "why": "Multi-turn context resets between invocations without it.",
                "difficulty": "moderate",
                "detail": "Straight row mapping. `turn` has a self-referencing "
                          "FK (supersedes_turn_id) that Data Store will not "
                          "enforce; validate in application code.",
            },
            {
                "table": "agent_chain",
                "priority": "moderate",
                "why": "POST /replay/{chain_id} cannot find a chain written to "
                       "a recycled container.",
                "difficulty": "easy",
                "detail": "Single JSON blob per row. Natural Data Store fit.",
            },
            {
                "table": "fir + fir_section + clock_instance (ingested rows only)",
                "priority": "moderate",
                "why": "An uploaded CSV vanishes on recycle.",
                "difficulty": "hard",
                "detail": (
                    "The hard part is that reads must span two stores: the "
                    "bundled immutable corpus and Data Store's uploaded rows. "
                    "Either the DSL compiler learns to union both, or ingested "
                    "rows are held in Data Store and merged at the answer layer. "
                    "The first is cleaner and larger."
                ),
            },
        ],
        "not_migrating": [
            {
                "table": "the seeded 10,000-FIR corpus",
                "why": "Immutable. Bundled read-only with the function; a cold "
                       "start reads it from local disk with no network hop.",
            },
        ],
        "object_storage": {
            "service": "Catalyst Stratus",
            "for": ["generated brief PDFs", "satellite tile fixtures",
                    "evidence media artefacts"],
            "note": (
                "Stratus, NOT File Store. File Store, Event Listeners and Cron "
                "reached end of life on 30 April 2026 and do not function. A "
                "new Catalyst project cannot see them at all, so there is "
                "nothing to migrate from — see DECISIONS.md D-14."
            ),
        },
    }
