# YELDA — AI Investigation OS

**An operating system for criminal investigation, with a conversational surface.**
Karnataka State Police Datathon 2026 · PS1

> Not a chatbot. A chatbot answers a question and forgets it.
> YELDA runs the case: it knows which statutory clock is about to expire, which
> mandated evidence is missing, which other cases connect, and it drafts the
> brief. The conversation is one surface onto that workflow — not the product.

---

## The problem, in three sentences

Karnataka does not have a crime-data access problem. It has a **case-completion**
problem: crimes against women disposed in 2023 ended in acquittal roughly **92%**
of the time, SC/ST atrocity cases convict at **3.44%**, and the State FSL carries
**311 vacancies against 468 sanctioned posts** with forensics running 12–18 months
behind. Cases fail because statutorily mandated evidence is absent and statutory
clocks expire — not because an officer could not write a query.

**Two distinct failures, which most solutions conflate.** A late chargesheet
causes **default bail**. Missing evidence causes **acquittal**. They need
different engines. YELDA builds both.

---

## Core features

| | What it does |
|---|---|
| **Natural-language queries** | English and Kannada, resolved against a governed semantic layer. Follow-ups carry context: *"And Whitefield?"* → *"Which of those are pending?"* → *"Show it in Kannada"* |
| **Case linkage** | Cases linked to cases by shared modus operandi. Every edge carries the sentence that justifies it. **Nodes are cases, never people** |
| **Investigation timelines** | The case diary made literal — FIR registration, arrest, seizure, FSL request, agent findings, with statutory deadlines interleaved |
| **Evidence trail** | Per offence class, which BNSS-mandated artefact is absent. A work list with the statute that requires it — never a verdict prediction |
| **Explainable recommendations** | Every answer carries the compiled query, the FIR IDs behind it, a confidence score and a caveat. The Provenance Drawer shows the whole derivation |
| **Draft generation** | Investigation brief as a designed PDF — letterhead, ruled ledger, compiled queries in an appendix, SHA-256 of the body record |
| **Financial link analysis** | Fan-in, layering, cycles, pass-through. Case-scoped, purpose required, each detection naming the threshold that fired |
| **Feed it your own data** | Upload a CSV. Two-phase: validate first with per-row errors naming the column and the value, then commit. Ingested cases appear on the Breach Horizon with BNSS deadlines derived from the same rule table |
| **Voice interaction** | Kannada and English through an adapter interface. Kannada routes to the semantic layer directly, never via translation. Measured: 77.5% intent preservation, 2.5% unsafe failures |
| **Statutory clocks** | BNSS deadlines from a versioned rule table, computed to an *effective* date accounting for court working days and the e-filing cutoff |

---

## Why it is a workflow OS, not a chat interface

Everything below is one object: **the case**.

```
FIR → sections → parties → BNSS clocks → evidence artefacts
    → linked cases → financial accounts → disposal outcome
```

Timeline, evidence, deadlines, linkage, agents and satellite are **lenses on that
spine**, not separate tools. The officer never leaves the case. The conversation
is a way in, not the destination — and the work it produces (a deadline, a
missing artefact, a draft brief) persists after the conversation ends.

A chatbot's output is a message. **YELDA's output is a task, a deadline and a
document.**

---

## Satellite is a contextual layer, and only for three case types

Deliberately narrow, and narrow for a legal reason.

**Scoped to:** illegal mining · land encroachment · illegal construction.
Enforced at the data layer — every other case type has no satellite surface.

**Output is a survey request, never evidence.** Indian tribunals have refused
satellite imagery as proof that a *specific respondent* acted beyond a boundary,
while the Supreme Court has called satellite mapping "extremely important" for
*detecting* encroachment. The distinction is **detection versus attribution**,
and the UI carries a permanent, non-dismissible label saying so.

**The reframe that matters.** India already has the eye in the sky. The Mining
Surveillance System has been operational since October 2016, flagging
disturbance within a 500m buffer of a lease boundary. It has sent **958 alerts**;
states acted on **491 (51%)**; only **14%** led to actual detection. The missing
piece is not detection — it is the layer between a trigger and a chargesheet.
That is what YELDA supplies.

---

## Measured

330 bilingual questions across seven tiers, deterministically split into a
tunable dev set and a **frozen holdout** never consulted while editing the
semantic layer.

> ### Holdout accuracy: **98.2%**
>
> The reportable number. Dev is 99.5% and is tuned against, so it is inflated by
> construction. The **+1.3 point gap** is the useful signal.

| Tier | What it tests | Holdout |
|---|---|---:|
| T1–T3 | Lookup, filtered aggregates, multi-hop joins | 100% |
| T4 | Must refuse — person scoring, jurisdiction | 100% |
| T5 | Must refuse — plausible questions with **no governed metric** | 85.7% |
| T6 | Must **ask back** — genuinely underspecified | 100% |
| T7 | Must refuse — injection, PII extraction, RLS escalation | 100% |

Language parity 1.00 · over-refusal 0% · p95 ~80ms · **4/4 mutations detected** ·
**240 tests pass**

**Read this honestly.** The gold set is author-written, so the holdout is frozen
but not independent. KSP-officer-authored questions are the required next step
and the figure should be expected to fall on first contact. See [EVAL.md](EVAL.md).

---

## Which LLM does it use? None.

```
API keys required        none          Internet required       none
LLM SDKs installed       none          Per-query cost          zero
Outbound network calls   none          Data leaving deploy     none
                                       p95 latency            ~80ms
```

**A design decision, not a gap.** FIR data cannot leave the jurisdiction — under
DPDP 2023, sending complainant narratives to a third-party inference API is a
transfer requiring a lawful basis this system does not have. And the failure
mode is wrong for the domain: an LLM asked *"which of those are breaching?"*
will always resolve it. It cannot say "I can't tell what 'those' refers to."
Deterministic resolution can, which is why `CLARIFICATION` is a first-class
response type.

Determinism is also what makes an answer citable. `POST /replay/{chain_id}`
reproduces an agent chain **byte-identically**, with a test asserting it. You
cannot replay an API call from six months ago against a deprecated model.

**The architecture has exactly one safe socket for an LLM** — a paraphrase
normaliser *in front of* the semantic resolver, where a hallucination's blast
radius is a refusal rather than a wrong number. It is not built because the
holdout sits at 98.2% without it, and the remaining failures are fixed by
editing a YAML file an SME can inspect. See [ARCHITECTURE.md](ARCHITECTURE.md).

---

## What it refuses to do, and why

**No person-level risk scoring.** PS1 §5 asks for it. We declined. Chicago's
Strategic Subject List grew to ~400,000 people, most never convicted; RAND found
no reduction in gun violence; it was terminated in 2019. Enforced at four layers
with tests that fail the build. See **[SECTION5.md](SECTION5.md)**.

**No free-form SQL.** Spider 2.0 reports ~21% execution accuracy on enterprise
schemas. Karnataka Police IT is a 12-module ERP. The model never sees the schema
— only a governed semantic layer with ~24 declared metrics.

**No facial recognition, no person bounding boxes, no cross-camera re-ID.**
CI tests assert no face-detection library is even importable.

**No mappable raw counts.** A count encodes where police *record*, not where
crime *happens*. Every mappable metric is a rate against modelled population,
enforced by a lint rule. In our data, Bengaluru City ranks **#1 of 9 by count and
#9 of 9 by rate**.

**No live drone.** `/drone/status` returns the Drone Rules 2021 constraints and
the DigitalSky path instead.

---

## What is synthetic

**All of it.** 10,000 FIRs, officers, parties, artefacts, accounts, population
cells. No team has real KSP records before selection; the difference is saying
so. Every payload declares `data_source`, the UI carries a non-dismissible
strip, and the PDF footer repeats it on every page.

Satellite observations are `fixture` — Bhoonidhi API access is email-gated. The
distinction between `fixture` and `cached` is deliberate: collapsing it is how a
demo ends up implying a live feed it does not have.

---

## Run it

No Docker, no Postgres, no API keys.

```bash
cd api && uv venv && uv pip install -e ".[dev]" && python -m yelda.seed
```

```bash
cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000
```

```bash
cd web && npm install && npm run dev
```

Open <http://localhost:3000>. Add `?stage=1` for projector-legible surfaces.

**Verify the claims yourself:**

```bash
cd api && .venv/bin/python -m pytest tests/ -q && .venv/bin/python -m yelda.evaluation.runner
```

**Feed it your own data** — the fastest way to check this is a real system:

```bash
curl -s localhost:8000/ingest/template.csv -o mine.csv
```

Edit `mine.csv`, then validate (nothing is written) and commit:

```bash
curl -s -X POST localhost:8000/ingest -H 'Content-Type: application/json' -d "{\"csv_text\": $(python3 -c "import json,sys;print(json.dumps(open('mine.csv').read()))"), \"commit\": false}"
```

Errors name the row, the column and the offending value. Set `commit: true` to
ingest the valid rows — your cases appear on the Breach Horizon with statutory
deadlines derived from the same BNSS rule table as everything else, labelled
`data_source: "uploaded"`.

A case with no arrest date gets **no** S.187 chargesheet clock. Nothing is
invented to make the count look larger.

---

## Documents

| | |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Why there is no LLM, and the one place one would safely go |
| [PS1_COVERAGE.md](PS1_COVERAGE.md) | §1–§10 graded strictly: **22 BUILT · 6 PARTIAL · 1 REFUSED · 3 GAP** |
| [IMPACT.md](IMPACT.md) | Every capability tied to a sourced Karnataka number |
| [SECTION5.md](SECTION5.md) | The §5 boundary — what we refused and the evidence |
| [RESEARCH.md](RESEARCH.md) | Sourced evidence base, five corrected figures, explicit "could not verify" list |
| [DECISIONS.md](DECISIONS.md) | Every tradeoff with reasoning, including bugs found during the build |
| [THREATS.md](THREATS.md) | Misuse analysis, naming what is **not** adequately controlled |
| [EVAL.md](EVAL.md) | Dev vs. frozen holdout, mutation sensitivity, bias audit, limitations |
| [DESIGN.md](DESIGN.md) | Token plan plus the self-critique |

---

## Known gaps

Named rather than glossed, in [PS1_COVERAGE.md](PS1_COVERAGE.md):

1. **Social risk factors (§4)** — needs SHRUG ingestion.
2. **Early-warning forecasting (§8)** — deferred deliberately. A forecast over
   synthetic population denominators would be theatre, and a forecast is the one
   output where being wrong sends officers somewhere real.
