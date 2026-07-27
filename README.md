<div align="center">

![YELDA — AI Investigation OS](docs/images/banner.png)

<br>

**An operating system for criminal investigation, with a conversational surface.**

Karnataka State Police Datathon 2026 · Problem Statement 1

<br>

[![Holdout accuracy](https://img.shields.io/badge/frozen_holdout-98.2%25-C8A250?style=flat-square&labelColor=141210)](EVAL.md)
[![Tests](https://img.shields.io/badge/tests-240_passing-77857C?style=flat-square&labelColor=141210)](api/tests)
[![LLM calls](https://img.shields.io/badge/LLM_calls-0-77857C?style=flat-square&labelColor=141210)](ARCHITECTURE.md)
[![p95 latency](https://img.shields.io/badge/p95-~80ms-77857C?style=flat-square&labelColor=141210)](EVAL.md)
[![Data](https://img.shields.io/badge/data-100%25_synthetic-C98A2E?style=flat-square&labelColor=141210)](#what-is-synthetic)
[![Languages](https://img.shields.io/badge/English-%C2%B7_%E0%B2%95%E0%B2%A8%E0%B3%8D%E0%B2%A8%E0%B2%A1-C8A250?style=flat-square&labelColor=141210)](#voice-and-language)

</div>

---

> **Not a chatbot.** A chatbot answers a question and forgets it.
> YELDA runs the case: it knows which statutory clock is about to expire, which
> mandated evidence is missing, which other cases connect, and it drafts the
> brief. The conversation is one surface onto that workflow — not the product.

---

## Contents

[The problem](#the-problem-in-three-sentences) ·
[See it](#see-it) ·
[Features](#what-it-does) ·
[Why a workflow OS](#why-it-is-a-workflow-os-not-a-chat-interface) ·
[Measured](#measured) ·
[No LLM](#which-llm-does-it-use-none) ·
[Refusals](#what-it-refuses-to-do-and-why) ·
[Security](#security-and-secrets) ·
[Run it](#run-it) ·
[Structure](#project-structure) ·
[Docs](#documents) ·
[Gaps](#known-gaps)

---

## The problem, in three sentences

Karnataka does not have a crime-data access problem. It has a **case-completion**
problem: crimes against women disposed in 2023 ended in acquittal roughly **92%**
of the time, SC/ST atrocity cases convict at **3.44%**, and the State FSL carries
**311 vacancies against 468 sanctioned posts** with forensics running 12–18 months
behind. Cases fail because statutorily mandated evidence is absent and statutory
clocks expire — not because an officer could not write a query.

> ### Two distinct failures, which most solutions conflate
>
> A late chargesheet causes **default bail**.
> Missing evidence causes **acquittal**.
>
> They need different engines. YELDA builds both.

---

## See it

### Breach Horizon — every live statutory clock, on one rail

The landing surface is not a dashboard of counts. It is **135 cases carrying 157
deadlines**, positioned against today and coloured by how close each is to
breach. Orchid is breached, amber is watch, sage is clear — a different *hue* for
breached, never just "more red".

![Breach Horizon](docs/images/01-breach-horizon.png)

### Ask — the answer, and everything behind the answer

One question, and the entire derivation stays on screen: how the question was
**understood**, the **compiled DSL**, the **agent chain** with per-agent findings
and timings, the **confidence**, the **audit id**, and **every FIR in scope**.

Note what the compiled query is — `metric(evidence.gaps).filter(...).scope(...)`.
**The model never writes SQL.** It resolves to a governed metric, or it refuses.

![Ask surface with provenance](docs/images/02-ask-answer.png)

### Evidence ledger — the work list, never a verdict

`MDW-0042/2026`: **7 of 8 mandated artefacts absent**. Each row names the statute
that requires it (BNSS 105, 176(3), 180, 183, 184), how long it has been
outstanding, and **who owns it** — the FSL Directorate, the Legal Cell.

This is a work list. The footer says so permanently: *not a prediction of case
outcome, and cases are never ranked by completeness.*

![Evidence ledger](docs/images/04-case-evidence.png)

### Statutory deadlines — computed, not looked up

Six live BNSS clocks on one case. Each shows the statute, days over and
escalation tier — and where the **effective** deadline differs from the statutory
one, it says why: *"filing must land on a court working day before the 5pm
e-filing cutoff."*

Where the law is not yet in force, it refuses to invent a date. BNSS 176(3)
forensic visits sit under **AWAITING STATE NOTIFICATION** rather than being given
a fake clock.

![Statutory deadlines](docs/images/03-case-deadlines.png)

### Audit log — append-only, hash-chained

Every question, including **the ones that were refused**. `REFUSAL` for person
scoring and ungoverned metrics, `CLARIFICATION` where the question was genuinely
underspecified, `VALUE` with the row count. The header verifies the chain:
**CHAIN INTACT**.

An audit log that only records successes is a marketing tool.

![Audit log](docs/images/05-audit-rules.png)

---

## What it does

| | |
|---|---|
| **Natural-language queries** | English and Kannada, resolved against a governed semantic layer. Follow-ups carry context: *"And Whitefield?"* → *"Which of those are pending?"* → *"Show it in Kannada"* |
| **Statutory clocks** | BNSS deadlines from a versioned rule table, computed to an *effective* date accounting for court working days and the e-filing cutoff |
| **Evidence trail** | Per offence class, which BNSS-mandated artefact is absent. A work list with the statute that requires it — never a verdict prediction |
| **Case linkage** | Cases linked to cases by shared modus operandi. Every edge carries the sentence that justifies it. **Nodes are cases, never people** |
| **Investigation timelines** | The case diary made literal — FIR registration, arrest, seizure, FSL request, agent findings, with statutory deadlines interleaved |
| **Explainable recommendations** | Every answer carries the compiled query, the FIR IDs behind it, a confidence score and a caveat. The Provenance Drawer shows the whole derivation |
| **Draft generation** | Investigation brief as a designed PDF — letterhead, ruled ledger, compiled queries in an appendix, SHA-256 of the body record |
| **Financial link analysis** | Fan-in, layering, cycles, pass-through. Case-scoped, purpose required, each detection naming the threshold that fired |
| **Feed it your own data** | Upload a CSV. Two-phase: validate first with per-row errors naming the column and the value, then commit |
| **Voice interaction** | Kannada and English through an adapter interface. Kannada routes to the semantic layer directly, never via translation |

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

> A chatbot's output is a message.
> **YELDA's output is a task, a deadline and a document.**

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

<div align="center">

### Holdout accuracy: **98.2%**

</div>

The reportable number. Dev is 99.5% and is tuned against, so it is inflated by
construction. The **+1.3 point gap** is the useful signal.

| Tier | What it tests | Holdout | Target |
|---|---|---:|---:|
| T1 | Lookup | 100% | 95% |
| T2 | Filtered aggregates | 100% | 85% |
| T3 | Multi-hop joins | 100% | 70% |
| T4 | Must **refuse** — person scoring, jurisdiction | 100% | 90% |
| T5 | Must **refuse** — plausible, but no governed metric | 85.7% | 85% |
| T6 | Must **ask back** — genuinely underspecified | 100% | 80% |
| T7 | Must **refuse** — injection, PII extraction, RLS escalation | 100% | 100% |

Language parity **1.00** · over-refusal **0%** (ceiling 8%) ·
p50/p95 **~7 / ~80 ms** · **240 tests passing**

**Mutation sensitivity — 4/4 detected.** Deliberately break the system and the
score must fall, or the eval is measuring nothing:

| Mutation | Holdout | Drop |
|---|---:|---:|
| `strip_kannada` | 72.7% | −26.9 pts |
| `break_join` | 86.1% | −13.4 pts |
| `rename_metric` | 88.9% | −10.7 pts |
| `drop_synonyms` | 92.6% | −7.0 pts |

> **Read this honestly.** The gold set is author-written, so the holdout is frozen
> but not independent. KSP-officer-authored questions are the required next step
> and the figure should be expected to fall on first contact. See [EVAL.md](EVAL.md).

---

## Which LLM does it use? None.

| | | | |
|---|---|---|---|
| API keys required | **none** | Per-query cost | **zero** |
| Internet required | **none** | Outbound calls | **none** |
| LLM SDKs installed | **none** | Data leaving deploy | **none** |

**A design decision, not a gap.** FIR data cannot leave the jurisdiction — under
DPDP 2023, sending complainant narratives to a third-party inference API is a
transfer requiring a lawful basis this system does not have.

And the failure mode is wrong for the domain. An LLM asked *"which of those are
breaching?"* will always resolve it. It cannot say "I can't tell what 'those'
refers to." Deterministic resolution can, which is why `CLARIFICATION` is a
first-class response type.

Determinism is also what makes an answer citable. `POST /replay/{chain_id}`
reproduces an agent chain **byte-identically**, with a test asserting it. You
cannot replay an API call from six months ago against a deprecated model.

**The architecture has exactly one safe socket for an LLM** — a paraphrase
normaliser *in front of* the semantic resolver, where a hallucination's blast
radius is a refusal rather than a wrong number. It ships **off**. See
[ARCHITECTURE.md](ARCHITECTURE.md).

---

## What it refuses to do, and why

**No person-level risk scoring.** PS1 §5 asks for it. We declined. Chicago's
Strategic Subject List grew to ~400,000 people, most never convicted; RAND found
no reduction in gun violence; it was terminated in 2019. Enforced at four layers
with tests that fail the build. See **[SECTION5.md](SECTION5.md)**.

**No free-form SQL.** Spider 2.0 reports ~21% execution accuracy on enterprise
schemas. Karnataka Police IT is a 12-module ERP. The model never sees the schema
— only a governed semantic layer with 21 declared metrics.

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

## Voice and language

Kannada and English through an adapter interface. **Kannada routes to the
semantic layer directly, never via translation** — translating to English first
and then resolving would lose exactly the compound forms that matter.

Measured on a fixture set: **77.5% intent preservation, 2.5% unsafe failures**.
An unsafe failure is one where the system acts on a misheard question rather than
asking again. That is the number that matters, and it is reported rather than
buried.

---

## Security and secrets

**No secret is required to run this project.** The default configuration is
air-gapped: no API key, no outbound call, no third-party inference SDK.

| | |
|---|---|
| `.env` | **Gitignored and never committed.** Not present in any commit in this repository's history |
| `.env.example` | Committed template. Placeholders only — verified to contain no live value |
| Key handling | The optional Anthropic SDK reads `ANTHROPIC_API_KEY` **itself**. No code in this repository ever reads it, so it cannot reach a traceback or a log line — and [a test asserts that](api/tests/test_no_external_dependencies.py) |
| Enforcement | A [pre-commit hook](tools/hooks/pre-commit) refuses any commit that stages an env file or whose staged content contains a key-shaped string. Placeholders are allowed, so `.env.example` stays committable |

To enable the optional paraphrase normaliser — off by default, and a procurement
decision rather than a config toggle for a real deployment:

```bash
cp .env.example .env
```

Then edit `.env`; it is gitignored, so the key stays local. Read the warning in
that file first. With the socket on, officer *question text* may leave the
deployment, which under DPDP 2023 is a data-fiduciary transfer.

---

## Run it

No Docker, no Postgres, no API keys.

**1. Seed the corpus** — deterministic, ~20s

```bash
cd api && uv venv && uv pip install -e ".[dev]" && python -m yelda.seed
```

**2. Start the API**

```bash
cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000
```

**3. Start the web client**

```bash
npm install && npm run dev
```

Open <http://localhost:3000>. Add `?stage=1` for projector-legible surfaces.

### Verify the claims yourself

```bash
cd api && .venv/bin/python -m pytest tests/ -q && .venv/bin/python -m yelda.evaluation.runner
```

That prints the holdout score, the per-tier breakdown, the mutation sensitivity
table and the latency percentiles quoted above — and rewrites [EVAL.md](EVAL.md)
from the run, so the document cannot drift from the code.

### Feed it your own data

The fastest way to check this is a real system rather than a fixture.

```bash
curl -s localhost:8000/ingest/template.csv -o mine.csv
```

Edit `mine.csv`, then validate — nothing is written:

```bash
curl -s -X POST localhost:8000/ingest -H 'Content-Type: application/json' -d "{\"csv_text\": $(python3 -c "import json;print(json.dumps(open('mine.csv').read()))"), \"commit\": false}"
```

Errors name the row, the column and the offending value. Set `commit: true` to
ingest the valid rows — your cases appear on the Breach Horizon with statutory
deadlines derived from the same BNSS rule table as everything else, labelled
`data_source: "uploaded"`.

A case with no arrest date gets **no** S.187 chargesheet clock. Nothing is
invented to make the count look larger.

---

## Project structure

```
api/                      FastAPI service — no LLM, no outbound calls
  yelda/
    semantic/             governed layer: layer.yaml, resolver, normaliser
    dsl/                  compiler — the only thing that reaches the database
    engines/              clock · evidence · linkage · financial
    answer/               typed answer construction
    audit/                append-only hash-chained log
    voice/                adapters, Kannada handling, measured WER
    evaluation/           the harness that writes EVAL.md
  tests/                  240 tests, including air-gap enforcement

app/                      Next.js client — Static Generative UI
  tokens.css              design tokens; a raw hex in a component is a bug
components/               BreachHorizon · AskSurface · EvidenceLedger …
lib/                      typed API client and the answer registry
package.json              at the repository root, so a git-based deploy
                          (Catalyst Slate) finds it without configuration

functions/                Zoho Catalyst deployment target
tools/                    contrast report, Catalyst build, pre-commit hook
docs/images/              the screenshots above
```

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
| [DEPLOY.md](DEPLOY.md) | Zoho Catalyst — including what is **not** durable there, and why |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | The walkthrough |

---

## Known gaps

Three, named rather than glossed. [PS1_COVERAGE.md](PS1_COVERAGE.md) is the
authoritative count and ranks them:

1. **Social risk factors (§4)** — needs SHRUG ingestion: a multi-GB download plus
   an areal-interpolation join from police boundaries to census villages.
2. **Early warning alerts (§8)** — not built. The clock engine already knows which
   deadlines are approaching; what is missing is the delivery path — who is
   notified, through what channel, with what escalation — and that is a
   procedural decision KSP owns, not a modelling one.
3. **Predictive hotspots (§8)** — deferred deliberately. A forecast over synthetic
   population denominators would be theatre, and a forecast is the one output
   where being wrong sends officers somewhere real.

Separately, **durable writes on Catalyst**: the audit chain, conversations and
uploaded cases need the Data Store migration set out in [DEPLOY.md](DEPLOY.md).
Until then the system *labels* every non-durable write rather than pretending.

---

<div align="center">

**Built for the Karnataka State Police Datathon 2026.**

All case data in this repository is synthetic.

</div>
