-- YELDA case spine.
-- Portable SQL: runs on SQLite (demo, zero-config) and Postgres (production).
-- Postgres/PostGIS overlay lives in migrations/001_postgis.sql.
--
-- Design rule enforced structurally, not by convention:
-- there is NO column anywhere in this schema that stores a risk score,
-- threat level, or propensity value for a person. See tests/test_no_person_scoring.py.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Reference: geography and people (police, not public)
-- ---------------------------------------------------------------------------

CREATE TABLE station (
    id              INTEGER PRIMARY KEY,
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    name_kn         TEXT NOT NULL,
    district        TEXT NOT NULL,
    division        TEXT NOT NULL,
    sanctioned_strength INTEGER NOT NULL,
    actual_strength     INTEGER NOT NULL,   -- surfaced beside gap counts; see RESEARCH.md 7.2
    lat             REAL NOT NULL,
    lon             REAL NOT NULL
);

CREATE TABLE officer (
    id              INTEGER PRIMARY KEY,
    code            TEXT NOT NULL UNIQUE,   -- e.g. KSP-BNG-2291
    name            TEXT NOT NULL,
    name_kn         TEXT NOT NULL,
    rank            TEXT NOT NULL,          -- PC / HC / ASI / SI / PI / DySP / SP
    rank_order      INTEGER NOT NULL,       -- 1..7, drives row-level security
    station_id      INTEGER NOT NULL REFERENCES station(id)
);

-- ---------------------------------------------------------------------------
-- Statute reference
-- ---------------------------------------------------------------------------

CREATE TABLE bns_section (
    code            TEXT PRIMARY KEY,       -- 'BNS 103', 'SC/ST(PoA) 3(2)(v)'
    title           TEXT NOT NULL,
    title_kn        TEXT NOT NULL,
    max_punishment_years INTEGER NOT NULL,  -- 99 = life/death, drives 90-day clock
    is_cognizable   INTEGER NOT NULL,
    offence_class   TEXT NOT NULL,          -- body/property/women/sc_st/narcotics/economic/environment
    special_act     TEXT                    -- NULL for plain BNS
);

-- ---------------------------------------------------------------------------
-- Case spine: FIR -> sections -> parties -> clocks -> artefacts -> links
-- ---------------------------------------------------------------------------

CREATE TABLE fir (
    id              INTEGER PRIMARY KEY,
    fir_number      TEXT NOT NULL UNIQUE,   -- 0142/2026
    station_id      INTEGER NOT NULL REFERENCES station(id),
    registered_at   TEXT NOT NULL,          -- ISO8601
    occurrence_at   TEXT NOT NULL,
    complaint_text      TEXT NOT NULL,
    complaint_text_kn   TEXT NOT NULL,
    io_officer_id   INTEGER NOT NULL REFERENCES officer(id),
    status          TEXT NOT NULL,          -- under_investigation / chargesheeted / closed_b / closed_c / trial / disposed
    disposal_outcome TEXT,                  -- convicted / acquitted / compounded / NULL
    disposed_at     TEXT,
    mo_tags         TEXT NOT NULL,          -- comma-separated modus operandi tokens, drives linkage
    lat             REAL NOT NULL,
    lon             REAL NOT NULL,
    data_source     TEXT NOT NULL DEFAULT 'synthetic'
);

CREATE INDEX idx_fir_station ON fir(station_id);
CREATE INDEX idx_fir_registered ON fir(registered_at);
CREATE INDEX idx_fir_status ON fir(status);

CREATE TABLE fir_section (
    fir_id          INTEGER NOT NULL REFERENCES fir(id),
    section_code    TEXT NOT NULL REFERENCES bns_section(code),
    PRIMARY KEY (fir_id, section_code)
);

-- Parties. Deliberately thin: enough to run a case, not enough to profile a person.
CREATE TABLE party (
    id              INTEGER PRIMARY KEY,
    fir_id          INTEGER NOT NULL REFERENCES fir(id),
    role            TEXT NOT NULL,          -- accused / victim / complainant / witness
    display_ref     TEXT NOT NULL,          -- 'A-1', 'V-1' — pseudonymous handle used in all UI
    age_band        TEXT,                   -- '18-25' etc. Bands only, never exact DOB.
    gender          TEXT,
    arrested_at     TEXT,                   -- NULL if not arrested; starts the S.187 clock
    custody_status  TEXT                    -- judicial / police / bail / not_arrested
);

CREATE INDEX idx_party_fir ON party(fir_id);

-- ---------------------------------------------------------------------------
-- E1 Clock engine: rules live in data, never in code.
-- Versioned, owned by a legal SME, editable through the admin UI.
-- ---------------------------------------------------------------------------

CREATE TABLE clock_rule (
    id                  INTEGER PRIMARY KEY,
    code                TEXT NOT NULL,
    version             INTEGER NOT NULL,
    statute_ref         TEXT NOT NULL,      -- 'BNSS 187(3)'
    label               TEXT NOT NULL,
    label_kn            TEXT NOT NULL,
    trigger_event       TEXT NOT NULL,      -- arrest / fir_registration / medical_exam / chargesheet_filed
    offset_days         INTEGER NOT NULL,
    applies_when        TEXT NOT NULL,      -- DSL predicate, see engines/clock.py
    escalation_ladder   TEXT NOT NULL,      -- 'SHO@7,DySP@3,SP@1' — days remaining at each rung
    extension_provision TEXT,               -- statutory extension, if any
    in_force_from       TEXT,               -- NULL = not yet notified. See RESEARCH.md 2.2
    notification_status TEXT NOT NULL,      -- in_force / awaiting_state_notification / repealed
    owner               TEXT NOT NULL,      -- legal SME accountable for this row
    note                TEXT,
    UNIQUE (code, version)
);

CREATE TABLE clock_instance (
    id              INTEGER PRIMARY KEY,
    fir_id          INTEGER NOT NULL REFERENCES fir(id),
    rule_id         INTEGER NOT NULL REFERENCES clock_rule(id),
    trigger_at      TEXT NOT NULL,
    due_at          TEXT NOT NULL,          -- naive: trigger + offset_days
    effective_due_at TEXT NOT NULL,         -- filing-channel aware. See Kerala HC, RESEARCH.md 2.2
    satisfied_at    TEXT,
    state           TEXT NOT NULL,          -- clear / watch / urgent / breached / satisfied
    UNIQUE (fir_id, rule_id)
);

CREATE INDEX idx_clock_fir ON clock_instance(fir_id);
CREATE INDEX idx_clock_state ON clock_instance(state);
CREATE INDEX idx_clock_due ON clock_instance(effective_due_at);

-- ---------------------------------------------------------------------------
-- E2 Evidence gap engine: offence class -> statutorily mandated artefact
-- ---------------------------------------------------------------------------

CREATE TABLE evidence_rule (
    id                  INTEGER PRIMARY KEY,
    artefact_code       TEXT NOT NULL,
    label               TEXT NOT NULL,
    label_kn            TEXT NOT NULL,
    statute_ref         TEXT NOT NULL,
    applies_when        TEXT NOT NULL,      -- predicate over offence_class / max_punishment_years
    in_force_from       TEXT,
    notification_status TEXT NOT NULL,
    owner               TEXT NOT NULL,
    note                TEXT
);

CREATE TABLE evidence_artefact (
    id              INTEGER PRIMARY KEY,
    fir_id          INTEGER NOT NULL REFERENCES fir(id),
    artefact_code   TEXT NOT NULL,
    collected_at    TEXT,
    collected_by    INTEGER REFERENCES officer(id),
    sha256          TEXT,                   -- chain of custody anchor
    note            TEXT,
    UNIQUE (fir_id, artefact_code)
);

CREATE INDEX idx_artefact_fir ON evidence_artefact(fir_id);

-- Chain of custody: every hop on a media artefact, hash-linked.
CREATE TABLE custody_hop (
    id              INTEGER PRIMARY KEY,
    artefact_id     INTEGER NOT NULL REFERENCES evidence_artefact(id),
    seq             INTEGER NOT NULL,
    officer_id      INTEGER NOT NULL REFERENCES officer(id),
    device_id       TEXT NOT NULL,
    occurred_at     TEXT NOT NULL,
    sha256          TEXT NOT NULL,
    prev_sha256     TEXT,                   -- mismatch renders as a severed rule
    UNIQUE (artefact_id, seq)
);

-- ---------------------------------------------------------------------------
-- E3 Linkage: edges join CASES, never people.
-- ---------------------------------------------------------------------------

CREATE TABLE fir_link (
    id              INTEGER PRIMARY KEY,
    fir_a_id        INTEGER NOT NULL REFERENCES fir(id),
    fir_b_id        INTEGER NOT NULL REFERENCES fir(id),
    basis           TEXT NOT NULL,          -- mo_similarity / same_locality / vehicle_plate / seized_property
    weight          REAL NOT NULL,
    explanation     TEXT NOT NULL,          -- human-readable, shown on the edge
    CHECK (fir_a_id < fir_b_id)
);

CREATE INDEX idx_link_a ON fir_link(fir_a_id);
CREATE INDEX idx_link_b ON fir_link(fir_b_id);

-- ---------------------------------------------------------------------------
-- E4 Geo-verification: satellite is a survey trigger, never evidence.
-- ---------------------------------------------------------------------------

CREATE TABLE satellite_observation (
    id                  INTEGER PRIMARY KEY,
    fir_id              INTEGER REFERENCES fir(id),
    sensor              TEXT NOT NULL,      -- 'Sentinel-2 MSI', 'NISAR S-SAR'
    acquired_at         TEXT NOT NULL,
    source_api          TEXT NOT NULL,      -- 'bhoonidhi' / 'fixture'
    asset_sha256        TEXT NOT NULL,
    resolution_m        REAL NOT NULL,
    change_type         TEXT,               -- material_added / material_removed
    change_area_sqm     REAL,
    bbox                TEXT NOT NULL,      -- 'minlon,minlat,maxlon,maxlat'
    disclaimer          TEXT NOT NULL DEFAULT
        'Corroborative — survey trigger, not evidence.',
    data_source         TEXT NOT NULL DEFAULT 'synthetic'
);

-- ---------------------------------------------------------------------------
-- Audit: append-only. No UPDATE or DELETE path exists in application code.
-- ---------------------------------------------------------------------------

CREATE TABLE audit_log (
    id              INTEGER PRIMARY KEY,
    occurred_at     TEXT NOT NULL,
    officer_code    TEXT NOT NULL,
    officer_rank    TEXT NOT NULL,
    station_code    TEXT NOT NULL,
    query_text      TEXT NOT NULL,
    query_language  TEXT NOT NULL,
    compiled_dsl    TEXT,
    sql_shape       TEXT,
    response_type   TEXT NOT NULL,          -- VALUE / REFUSAL / CLARIFICATION
    refusal_reason  TEXT,
    rows_touched    INTEGER NOT NULL DEFAULT 0,
    fir_ids         TEXT NOT NULL DEFAULT '',
    confidence      REAL,
    response_hash   TEXT NOT NULL,
    prev_hash       TEXT NOT NULL           -- tamper-evident chain
);

CREATE INDEX idx_audit_occurred ON audit_log(occurred_at);
CREATE INDEX idx_audit_officer ON audit_log(officer_code);

CREATE TRIGGER audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

-- ---------------------------------------------------------------------------
-- Conversation state (PS1 §1: context-aware follow-up without repeating context)
--
-- Immutable. A correction appends a new turn referencing the prior one rather
-- than editing it, so the record of what was asked survives the record of what
-- was meant.
-- ---------------------------------------------------------------------------

CREATE TABLE conversation (
    id              TEXT PRIMARY KEY,       -- conv_<ulid-ish>
    officer_code    TEXT NOT NULL,
    officer_rank    TEXT NOT NULL,
    station_code    TEXT NOT NULL,
    purpose         TEXT NOT NULL,          -- purpose-of-access, DPDP purpose limitation
    started_at      TEXT NOT NULL,
    last_turn_at    TEXT
);

CREATE TABLE turn (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversation(id),
    seq             INTEGER NOT NULL,
    supersedes_turn_id TEXT REFERENCES turn(id),   -- corrections append, never edit

    raw_input       TEXT NOT NULL,
    input_mode      TEXT NOT NULL DEFAULT 'text', -- text / voice
    detected_language TEXT NOT NULL,

    -- what the resolver decided, and why
    resolved_metric TEXT,
    resolved_filters TEXT,                  -- JSON
    resolved_group_by TEXT,                 -- JSON
    inherited_from_turn TEXT,               -- which turn supplied elided context
    resolution_trace TEXT,                  -- JSON: every context decision, for the drawer

    compiled_dsl    TEXT,
    result_hash     TEXT,
    response_type   TEXT NOT NULL,          -- VALUE / REFUSAL / CLARIFICATION
    refusal_reason  TEXT,
    agent_chain_id  TEXT,
    latency_ms      INTEGER NOT NULL DEFAULT 0,
    occurred_at     TEXT NOT NULL,
    UNIQUE (conversation_id, seq)
);

CREATE INDEX idx_turn_conversation ON turn(conversation_id, seq);

CREATE TRIGGER turn_no_update
BEFORE UPDATE ON turn
BEGIN
    SELECT RAISE(ABORT, 'turn is append-only; corrections append a new turn');
END;

-- ---------------------------------------------------------------------------
-- Agent orchestration: every run recorded for byte-identical replay.
-- ---------------------------------------------------------------------------

CREATE TABLE agent_chain (
    id              TEXT PRIMARY KEY,
    fir_id          INTEGER REFERENCES fir(id),
    turn_id         TEXT,
    started_at      TEXT NOT NULL,
    total_ms        INTEGER NOT NULL,
    seed            INTEGER NOT NULL,
    entries_json    TEXT NOT NULL,
    result_hash     TEXT NOT NULL
);

CREATE TRIGGER agent_chain_no_update
BEFORE UPDATE ON agent_chain
BEGIN
    SELECT RAISE(ABORT, 'agent_chain is append-only');
END;

-- ---------------------------------------------------------------------------
-- Modelled residential population, per 500m analysis cell.
--
-- SATELLITES CANNOT COUNT PEOPLE. Every value here is a MODEL output — building
-- footprints, height, land use and night-lights regressed against census
-- totals — with typical accuracy of ±15-30% at sub-district level. The column
-- is named `pop_modelled` rather than `population` so that nothing downstream
-- can refer to it as an observation by accident.
--
-- Two independent estimates are stored rather than one. Where they disagree by
-- more than the divergence threshold the cell is marked low-confidence and the
-- UI says so. Disagreement between two models is information, not noise to be
-- averaged away.
-- ---------------------------------------------------------------------------

CREATE TABLE population_cell (
    id                  INTEGER PRIMARY KEY,
    cell_lat            REAL NOT NULL,      -- cell centroid
    cell_lon            REAL NOT NULL,
    cell_size_m         INTEGER NOT NULL DEFAULT 500,
    station_id          INTEGER REFERENCES station(id),

    pop_primary         REAL NOT NULL,      -- GHS-POP-shaped estimate
    pop_secondary       REAL NOT NULL,      -- WorldPop-shaped estimate
    pop_modelled        REAL NOT NULL,      -- the value used, mean of the two
    divergence_pct      REAL NOT NULL,      -- |a-b| / mean, as a percentage
    confidence          TEXT NOT NULL,      -- high / low
    error_band_pct      REAL NOT NULL,      -- ±, drives every rate interval

    built_up_sqm        REAL NOT NULL DEFAULT 0,
    built_up_prev_sqm   REAL NOT NULL DEFAULT 0,
    settlement_epoch    INTEGER,            -- first epoch above built-up threshold
    urbanisation_class  TEXT NOT NULL,      -- stable_rural/rapid_growth/stable_urban/densifying

    epoch               INTEGER NOT NULL DEFAULT 2025,
    source              TEXT NOT NULL DEFAULT 'synthetic',
    UNIQUE (cell_lat, cell_lon, epoch)
);

CREATE INDEX idx_popcell_station ON population_cell(station_id);
CREATE INDEX idx_popcell_conf ON population_cell(confidence);

-- ---------------------------------------------------------------------------
-- PS1 §7: financial link analysis. CASE-SCOPED, never a scan-all mode.
-- Accounts are pseudonymous handles (ACC-xxxx); no holder name, no real number.
-- ---------------------------------------------------------------------------

CREATE TABLE financial_account (
    id              INTEGER PRIMARY KEY,
    handle          TEXT NOT NULL UNIQUE,   -- 'ACC-0421' — pseudonymous
    fir_id          INTEGER NOT NULL REFERENCES fir(id),  -- the case that surfaced it
    account_kind    TEXT NOT NULL,          -- savings / current / wallet / mule_suspect
    flagged_reason  TEXT,
    data_source     TEXT NOT NULL DEFAULT 'synthetic'
);

CREATE TABLE financial_txn (
    id              INTEGER PRIMARY KEY,
    from_account    INTEGER NOT NULL REFERENCES financial_account(id),
    to_account      INTEGER NOT NULL REFERENCES financial_account(id),
    amount          REAL NOT NULL,
    occurred_at     TEXT NOT NULL,
    channel         TEXT NOT NULL,          -- upi / imps / neft / cash_deposit
    data_source     TEXT NOT NULL DEFAULT 'synthetic'
);

CREATE INDEX idx_txn_from ON financial_txn(from_account);
CREATE INDEX idx_txn_to ON financial_txn(to_account);

-- Motif thresholds are DATA, editable by an investigator, never hardcoded.
CREATE TABLE motif_threshold (
    motif           TEXT PRIMARY KEY,
    param           TEXT NOT NULL,
    value           REAL NOT NULL,
    note            TEXT,
    last_reviewed_by TEXT NOT NULL
);
