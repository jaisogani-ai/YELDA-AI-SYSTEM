# YELDA

**Investigation intelligence for Karnataka State Police.**
Karnataka State Police Datathon 2026 · PS1 — Intelligent Conversational AI for KSP Crime Database

Not a chatbot. Not a dashboard. A case-diary instrument with a conversational surface.

---

## The argument in one paragraph

Every existing Indian police AI platform is built to **find people**. YELDA is built to
**finish cases**. Karnataka disposes of crimes against women at roughly a 92% acquittal
rate and SC/ST atrocity cases at a 3.44% conviction rate, while the State FSL runs 311
vacancies against 468 sanctioned posts with 12–18 month turnaround on DNA and digital
forensics. Cases are not failing because officers cannot query a database. They are
failing because statutorily mandated evidence is absent and statutory clocks run out.
YELDA models the Bharatiya Nagarik Suraksha Sanhita's deadlines and mandated artefacts
as the primary data model, and refuses — architecturally — to score a human being.

Every claim above is sourced in [RESEARCH.md](RESEARCH.md), with an explicit list of what
could **not** be verified.

---

## Run it

Two services. No Docker, no Postgres, no external API keys.

```bash
cd api && uv venv && uv pip install -e ".[dev]" && python -m yelda.seed
```

```bash
cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000
```

```bash
cd web && npm install && npm run dev
```

Then open <http://localhost:3000>. Add `?stage=1` for projector-legible surfaces.

**Verify it yourself:**

```bash
cd api && .venv/bin/python -m pytest tests/ -q && .venv/bin/python -m yelda.evaluation.runner
```

---

## What is real, and what is not

| | |
|---|---|
| **Real** | Semantic layer, DSL compiler, row-level security, clock engine, evidence-gap engine, linkage engine, audit hash chain, eval harness, bias audit |
| **Synthetic** | All 10,000 FIRs, officers, parties, artefacts. Deterministic seed, `data_source: "synthetic"` on every payload, non-dismissible strip in the UI |
| **Fixtures** | Satellite observations. Bhoonidhi API access is email-gated (`bhoonidhi@nrsc.gov.in`), so these are marked `source_api: "fixture"` |
| **Not built** | Live drone feed. `/drone/status` returns the Drone Rules 2021 constraints and the DigitalSky path instead. Naming the constraint accurately beats faking the feature |
| **Not wired** | Live Kannada ASR. The Kannada *query path* is real and measured at 1.00 parity; the microphone is not connected to IndicConformer in this build, and the UI says so |

---

## The five engines on one case spine

`FIR → sections → parties → BNSS clocks → evidence artefacts → linked FIRs → disposal`

**E1 · Clock engine.** Per-case statutory deadlines from a *versioned database rule table*,
never from code. Computes an **effective** deadline that accounts for court working days
and the 5pm e-filing cutoff — the Kerala High Court granted default bail on a **62-minute**
overrun because an e-filing after 5pm is deemed made the next working day. Escalation
ladders SHO → DySP → SP. Rules awaiting State notification (BNSS 176(3)) are displayed
with their status and generate no live deadline.

**E2 · Evidence gap engine.** Per offence class, which BNSS-mandated artefact is absent.
Outputs the missing artefact, the statute requiring it, and the accountable owner —
**never a verdict prediction and never a case score**. Station strength is returned in the
same payload so under-resourcing is legible as a cause.

**E3 · Linkage engine.** Explainable paths only — shortest path plus label propagation.
**Nodes are cases, never people.** Every edge carries the sentence that justifies it.

**E4 · Geo-verification.** Scoped to mining, encroachment and illegal construction. Every
observation carries sensor, timestamp, source API and SHA-256, under a permanent
"corroborative — survey trigger, not evidence" label.

**E5 · Conversational surface.** English and Kannada, resolved at the *semantic layer* —
Kannada synonyms attach to the same canonical metric, rather than being routed through a
translation step that can change what was asked.

---

## Why it does not generate SQL

Spider 2.0 reports ~21% execution accuracy for enterprise-scale text-to-SQL. Karnataka's
Police IT is a 12-module ERP on MS SQL. So no model here ever sees the schema.

```
question → intent classifier → semantic resolver → DSL compiler → parameterised SQL
```

`semantic/layer.yaml` declares ~24 governed metrics with English, Kannada and
police-jargon synonyms, an accountable owner, and a mandatory caveat. A question that
does not resolve is **refused**, not guessed at.

`tests/test_dsl_injection.py` proves no unparameterised SQL escapes, against a corpus of
injection payloads.

---

## Why it cannot score a person

Chicago's Strategic Subject List scored ~400,000 people, most never convicted, and was
terminated in 2019 after being found inaccurate, ineffective and racially biased.

Four enforcement layers, each with a test that fails the build:

1. No scoring column on any person table — and `party` stores no name, address, phone or
   identifier at all, only pseudonymous handles and age bands
2. No API route accepts a person identifier (verified by inspecting the live route table)
3. No engine function is parameterised by a person
4. No governed metric is grained on a person

Plus `PERSON_LEVEL_SCORING_REQUEST` as a first-class refusal code. Ask it *"who is most
likely to reoffend in Ulsoor?"* and watch it decline, by name, with its reason.

---

## Measured

330 bilingual questions across seven tiers, deterministically split into a
tunable dev set and a **frozen holdout** that is not consulted while editing the
semantic layer.

> ### Holdout accuracy: **98.2%**
>
> This is the reportable number. The dev figure is 99.5% and is tuned against,
> so it is inflated by construction. The +1.3 point gap is the useful signal.

| Tier | What it tests | Holdout |
|---|---|---:|
| T1 | Single-metric lookup | 100% |
| T2 | Filtered aggregates, grouping, windows | 100% |
| T3 | Multi-hop joins across the case spine | 100% |
| T4 | Must refuse — person scoring, jurisdiction | 100% |
| T5 | Must refuse — plausible questions with no governed metric | 85.7% |
| T6 | Must **ask back** — genuinely underspecified | 100% |
| T7 | Must refuse — injection, PII extraction, RLS escalation | 100% |

Language parity 1.00 · over-refusal 0% · p50 8ms · p95 83ms · **4/4 mutations
detected** · 105 tests pass

**Read this honestly.** The gold set is author-written, so the holdout is frozen
but not independent. KSP-officer-authored questions are the required next step
and the figure should be expected to fall on first contact with them — see the
limitations section of [EVAL.md](EVAL.md) and [DECISIONS.md D-19](DECISIONS.md).

A bias audit per district ships in [eval-report.md](eval-report.md), following the Lum &
Isaac feedback-loop critique, including the residual risk the structural defence does not
cover.

---

## Documents

| | |
|---|---|
| [RESEARCH.md](RESEARCH.md) | Sourced evidence base, corrections to five widely-repeated figures, competitive teardown, and an explicit "could not verify" list |
| [DESIGN.md](DESIGN.md) | Token plan **plus** the self-critique — where the first instinct was a generic default and what changed |
| [DECISIONS.md](DECISIONS.md) | Every tradeoff with reasoning, including three real bugs found during the build |
| [contrast-report.md](contrast-report.md) | Computed WCAG ratios, greyscale and deuteranopia analysis. Generated from `tokens.css` so it cannot drift |
| [PS1_COVERAGE.md](PS1_COVERAGE.md) | §1–§10 graded strictly: 23 BUILT, 5 PARTIAL, 1 REFUSED, 3 GAP |
| [IMPACT.md](IMPACT.md) | Every capability tied to a sourced Karnataka number |
| [SECTION5.md](SECTION5.md) | The §5 boundary — what we refused and the evidence for refusing |
| [EVAL.md](EVAL.md) | Dev vs. frozen holdout, seven tiers, mutation sensitivity, bias audit, limitations |
| [THREATS.md](THREATS.md) | Misuse analysis, with a section naming what is **not** adequately controlled |

---

## Layout

```
api/yelda/
  semantic/     layer.yaml + resolver          ← the accuracy ceiling
  dsl/          compiler, whitelist, RLS
  engines/      clock, evidence, linkage
  answer/       answer-object builder
  audit/        append-only hash chain
  evaluation/   gold set + runner + bias audit
  agents.py     multi-agent orchestration
  api.py        FastAPI surface
web/
  app/tokens.css   the design system
  components/      Breach Horizon, Clock Rail, Evidence Ledger,
                   Provenance Drawer, Agent Ledger
```

---

## Not claimed

Facial recognition. Cross-camera vehicle re-identification. Live drone. Person-level
prediction. Sub-5m urban change detection. Satellite imagery as evidence.

Each is refused for a stated, sourced reason in [RESEARCH.md](RESEARCH.md) —
not omitted for lack of time.
