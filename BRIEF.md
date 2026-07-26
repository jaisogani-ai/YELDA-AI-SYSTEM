# YELDA — Full Project Brief

**Karnataka State Police Datathon 2026 · Problem Statement 1**
*Source material for the pitch deck (PPT) and the submission document (PDF).*

This file has three parts:

- **Part A** — the one-page brief. Problem, solution, proof. Read this alone if
  you read nothing else.
- **Part B** — an 18-slide deck, slide by slide, with on-slide text and speaker
  notes. Convert straight to PPT.
- **Part C** — the reference appendix. Full feature inventory, architecture,
  numbers with sources, coverage table, and the do-not-cite list.

Every figure here was checked against the running system on 26 Jul 2026. Where a
document in this repo disagrees with the code, the code's number is used and the
disagreement is flagged in **Part C §9**.

---
---

# PART A — THE ONE-PAGE BRIEF

## What it is, in one line

> **YELDA is an operating system for criminal investigation, with a
> conversational surface — not a chatbot with a police theme.**

## The problem

Karnataka does not have a **crime-data access** problem. It has a
**case-completion** problem.

| The number | What it means |
|---|---|
| **~92%** of crimes-against-women disposals in 2023 ended in **acquittal** | The case reached court and failed there |
| **3.44%** conviction rate under the SC/ST (PoA) Act | Cited by CM Siddaramaiah |
| **311 of 468** State FSL posts vacant; DNA and digital forensics **12–18 months** behind | The evidence arrives after the case is decided |
| **~72,000** cases pending trial before 2023, **+16,000** added | The backlog compounds |

Cases are not failing because an officer could not write a query. They are
failing because **statutorily mandated evidence is absent** and **statutory
clocks expire**.

## The thesis — two failures, not one

This is the single most important idea in the submission, and it is the thing
most competing solutions get wrong by conflating them:

```
   LATE CHARGESHEET                    MISSING EVIDENCE
          ↓                                   ↓
     DEFAULT BAIL                        ACQUITTAL
   (BNSS S.187 clock)                (BNSS-mandated artefact)
          ↓                                   ↓
     CLOCK ENGINE                      EVIDENCE ENGINE
```

A late chargesheet produces an **absolute right to default bail** — a procedural
loss, in week nine. Missing evidence produces an **acquittal** — a substantive
loss, eighteen months later. They have different causes, different deadlines and
different remedies, so they need **two engines**. YELDA builds both.

## The solution

YELDA makes **the case** the single object. Everything else is a lens on it.

```
FIR → sections → parties → BNSS clocks → evidence artefacts
    → linked cases → financial accounts → disposal outcome
```

Nine capabilities sit on that spine:

1. **Natural-language query** — English and Kannada, resolved against a governed
   semantic layer; follow-ups carry context deterministically.
2. **Statutory clock engine** — BNSS deadlines from a versioned rule table,
   computed to an **effective** date that accounts for court working days and
   the 5 p.m. e-filing cutoff.
3. **Evidence gap engine** — per offence class, which BNSS-mandated artefact is
   absent, with the section that requires it. A work list, never a verdict.
4. **Case linkage** — cases linked to cases by shared modus operandi, with
   label-propagation communities. **Nodes are cases, never people.**
5. **Investigation timeline** — the case diary made literal, with statutory
   deadlines interleaved.
6. **Multi-agent case review** — five agents under a supervisor with typed
   contracts and enforced budgets, plus **VER**, which independently re-derives
   every figure by a second route and reports agree / disagree / cannot-verify.
7. **Financial link analysis** — fan-in, layering, cycles, pass-through.
   Case-scoped, purpose-of-access required, each detection naming the threshold
   that fired.
8. **Draft generation** — the investigation brief as a designed PDF, with
   compiled queries in an appendix and a SHA-256 over the body record.
9. **Satellite as a case layer** — scoped to three case types, producing a
   **survey request**, never evidence.

Plus: **feed it your own CSV** (two-phase validate-then-commit), **voice**
(Kannada routed to the semantic layer directly, never via translation), and a
**hash-chained append-only audit log** with role-based access enforced in SQL.

## What makes it different — the five defensible positions

**1 · There is no LLM anywhere in the query path.**
No API key, no internet, no SDK, no outbound call, zero marginal cost per query,
p95 **~80 ms**, runs air-gapped on a laptop. This is a design decision: FIR
narratives cannot leave the jurisdiction under DPDP 2023, and a model asked
*"which of those are breaching?"* will always resolve it — it cannot say it does
not know. Deterministic resolution can, which is why `CLARIFICATION` is a
first-class response type alongside `VALUE` and `REFUSAL`.

**2 · The answer is replayable.**
`POST /replay/{chain_id}` reproduces an agent chain **byte-identically**, and a
test asserts it. Every answer carries a `response_hash`. You cannot replay an
API call from six months ago against a deprecated model.

**3 · We refused PS1 §5's offender risk scoring, on evidence.**
Chicago's Strategic Subject List grew to ~400,000 people, most never convicted;
RAND found no reduction in gun violence; it was terminated in 2019. We built
**case-priority scoring** instead, which serves the requirement's own stated goal
— "to prioritize investigation" — with nothing scored about a person's future.
Enforced at four layers by tests that fail the build.

**4 · No mappable raw counts.**
A count encodes where police *record*, not where crime *happens*. Every mappable
metric is a rate against modelled population, enforced by a lint rule. In our
data, **Bengaluru City ranks #1 of 9 by count and #9 of 9 by rate.**

**5 · We report the frozen holdout, not the tuned number.**
98.2%, not the inflated 99.5%.

## The proof

| | |
|---|---:|
| Gold set | 165 items × 2 languages = **330 questions**, seven tiers |
| Split | 108 dev · **57 frozen holdout** (never read while editing the layer) |
| **Holdout accuracy** | **98.2%** |
| Dev accuracy (tuned against) | 99.5% — gap **+1.3 pts** |
| Language parity | **1.00** |
| Over-refusal | **0%** (ceiling 8%) |
| Mutation sensitivity | **4 of 4** detected |
| Tests passing | **240** |
| p95 latency | **~80 ms** |

## The honesty position

**All data is synthetic** — 10,000 FIRs across 9 districts. No team has real KSP
records before selection; the difference is saying so. Every payload declares
`data_source`, the UI carries a non-dismissible strip, and the PDF footer repeats
it on every page.

**The gold set is author-written**, so the holdout is frozen but *not
independent*. KSP-officer-authored questions are the required next step, and the
figure should be expected to fall on first contact. **That fall is the useful
measurement.**

## The closing line

> A chatbot's output is a message.
> **YELDA's output is a task, a deadline and a signed document.**

---
---

# PART B — THE DECK, SLIDE BY SLIDE

18 slides. Designed for a 10-minute presentation with 3 minutes of questions, or
cut to the 8 starred slides for a 5-minute pitch.

Design note: the visual language is a **ledger**, not a dashboard — warm
near-black surfaces, ruled lines, brass accent used only for interactive
elements, status colour used semantically only. Green is never "safe". See
`DESIGN.md`.

---

### ★ Slide 1 — Title

**On slide**

> **YELDA**
> An operating system for criminal investigation.
>
> Karnataka State Police Datathon 2026 · PS1
> *All data shown is synthetic.*

**Notes** — Do not open with a logo animation. The synthetic-data line goes on
the title slide, not buried in an appendix. Being caught hiding it costs more
than every other slide combined.

---

### ★ Slide 2 — The problem

**On slide** — four numbers, large, one per line, nothing else:

```
92%          of crimes-against-women disposals ended in acquittal (2023)
3.44%        conviction rate under the SC/ST (PoA) Act
311 of 468   State FSL posts vacant · forensics 12–18 months behind
~72,000      cases pending trial, +16,000 added
```

**Notes** — "Karnataka does not have a crime-data problem. None of this is
because an officer couldn't write a query." Hold the silence for a beat before
the next slide. Sources on the slide in 8pt, or on a backup slide.

---

### ★ Slide 3 — The thesis

**On slide**

```
LATE CHARGESHEET              MISSING EVIDENCE
       ↓                             ↓
  DEFAULT BAIL                   ACQUITTAL
  Clock Engine                Evidence Engine
```

**Notes** — This is the slide that wins the domain judges. "Two different
failures, and most systems conflate them. They need separate engines. We build
both." If you have 30 seconds total, this is the slide you show.

---

### Slide 4 — What YELDA is

**On slide** — the case spine diagram:

```
FIR → sections → parties → BNSS clocks → evidence artefacts
    → linked cases → financial accounts → disposal outcome
```

Underneath: *Timeline · Evidence · Deadlines · Linkage · Agents · Satellite —
lenses on one object, not separate tools.*

**Notes** — "The officer never leaves the case. The conversation is a way in, not
the destination. The work it produces — a deadline, a missing artefact, a draft
brief — persists after the conversation ends."

---

### ★ Slide 5 — Live: the conversational surface

**On slide** — screenshot or live demo of `/demo?stage=1`.

The scripted four-turn sequence:

1. **Kannada** — `ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು` *(pending cases by station)*
2. **"And Whitefield?"** — English, carrying the Kannada context
3. **"Which of those are breaching?"** — the measure changes, the filter holds
4. **"Show it as a rate per 1,000 residents"** — the rate correction

**Notes** — Officer asks in Kannada; the follow-up comes in English and carries
context without repeating it. Kannada resolves at the semantic layer — it is
never translated to English first. Every answer carries the compiled query, the
FIR IDs, a confidence score and a caveat. Click **Provenance** to show the whole
derivation.

---

### ★ Slide 6 — Live: it refuses

**On slide** — the refusal card for *"How many bail applications were granted?"*
— a plausible police question with **no governed metric** — showing the nearest
answerable alternative it offers instead.

**Notes** — Never speak over a refusal; let the card sit. "It refuses, and it
says what it *can* answer instead." This is the single hardest behaviour to fake
and a domain judge knows it. Tier T5 of the eval exists specifically to catch
bluffing.

---

### Slide 7 — The case is the object

**On slide** — the Breach Horizon, then a case open with the **Clock Rail**
visible.

**Notes** — BNSS deadlines from a **versioned rule table**, computed to an
*effective* date: court working days plus the 5 p.m. e-filing cutoff. A **62-
minute** overrun has already produced default bail in an Indian High Court —
chargesheet filed 6:02 p.m. on the 60th day. **Sixty days is not the date an
officer can work to.** No incumbent tool computes this; it is the difference
between a calendar and an instrument.

---

### Slide 8 — The evidence ledger

**On slide** — the Evidence Ledger for one offence class: which BNSS-mandated
artefact is absent, with the section that requires it.

**Notes** — "A work list, never a verdict prediction." Deliberate design
constraint: cases are **never ranked by evidence completeness** (see `DECISIONS.md`
D-06), because that creates an incentive to deprioritise weak cases — analysed
as threat **T-1** in `THREATS.md`.

---

### ★ Slide 9 — Agents, and a verifier that disagrees

**On slide** — the Agent Ledger, held on a row where **VER disagrees** with an
agent.

Five agents under a supervisor: **CLK** (clocks) · **EVD** (evidence) · **LNK**
(linkage) · **GEO** (geospatial) · **SIM** (similar cases). Plus **VER**, the
verifier.

**Notes** — Every claim is independently re-derived by VER against the database
by a second route: agree / disagree / **cannot-verify**. Give the disagreement
row three full seconds. Typed contracts with enforced time and row budgets — an
over-budget result is **discarded**, not returned late (D-21). The whole chain
replays byte-identically, and a test asserts it.

---

### Slide 10 — The output is a document

**On slide** — the generated PDF: letterhead, ruled ledger, compiled queries in
the appendix, SHA-256 of the body record, synthetic-data footer on every page.

**Notes** — "A chatbot's output is a message. This output is a task, a deadline
and a signed document." The hash covers the **record**, not the bytes (D-24), so
it survives a re-render — and `/conversations/{id}/brief/verify` checks it.

---

### ★ Slide 11 — What we refused, and why

**On slide**

> **PS1 §5 asks for risk scoring of offenders. We declined.**
>
> Chicago's Strategic Subject List — ~400,000 people scored, most never
> convicted. RAND: **no reduction in gun violence**. Terminated **2019**.
>
> We built **case-priority scoring** instead: statutory-clock proximity,
> evidence-gap severity, linkage strength.
> The requirement's own goal was *"to prioritize investigation."* We prioritise
> investigation — by ranking **cases**, not people.

**Notes** — Also cite the EU AI Act prohibition on assessing criminality risk
based solely on profiling (in force 2 Feb 2025) and Lum & Isaac (2016), where a
predictive tool concentrated on areas with **200× the drug-arrest rate** while
survey data showed drug use spread evenly. Enforced in code at four layers:
`tests/test_no_person_scoring.py` fails the build if a per-person score ever
becomes possible. Full argument in `SECTION5.md`.

**The one sentence:** *"Every competing team will show you a number next to a
person's name. We will show you why the last police force that did lost the
lawsuit, failed the evaluation, and shut the program down."*

---

### Slide 12 — Also refused

**On slide** — four short blocks:

| | |
|---|---|
| **No free-form SQL** | Spider 2.0: ~21% execution accuracy on enterprise schemas. Karnataka Police IT is a 12-module ERP. The model never sees the schema |
| **No facial recognition** | No person bounding boxes, no cross-camera re-ID. CI asserts no face-detection library is importable |
| **No mappable raw counts** | Every mappable metric is a rate. Lint rule fails the build |
| **No live drone** | `/drone/status` returns the Drone Rules 2021 constraints and the DigitalSky path |

**Notes** — The raw-count point lands hardest with a finding from our own data:
**Bengaluru City is #1 of 9 by count and #9 of 9 by rate.** A count encodes where
police record, not where crime happens.

---

### ★ Slide 13 — Which LLM? None.

**On slide**

```
API keys required        none        Internet required      none
LLM SDKs installed       none        Per-query cost         zero
Outbound network calls   none        Data leaving deploy    none
                                     p95 latency           ~80 ms
```

**Notes** — Four reasons, in order of force: (1) FIR data cannot leave the
jurisdiction under DPDP 2023; (2) the failure mode is wrong — an LLM cannot
decline to resolve an ambiguous reference; (3) determinism is what makes an
answer citable in court; (4) text-to-SQL scores ~21% at this schema scale
anyway.

**If asked "so where would an LLM go?"** — exactly one socket: a **paraphrase
normaliser in front of** the semantic resolver, where a hallucination's blast
radius is a *refusal*, not a wrong number. It is **built and off by default**
(`YELDA_NORMALISER=claude`), with five constraints each carrying a test: off by
default, second-chance only (runs after a refusal, so it cannot turn a right
answer wrong), policy refusals never retried, it never sees case data, and an
egress guard withholds the question itself if it carries an FIR number, phone
number, Aadhaar-shaped digit run or email.

---

### ★ Slide 14 — Measured

**On slide**

| Tier | What it tests | Holdout |
|---|---|---:|
| T1–T3 | Lookup · filtered aggregates · multi-hop joins | 100% |
| T4 | Must **refuse** — person scoring, jurisdiction | 100% |
| T5 | Must **refuse** — plausible, but no governed metric | 85.7% |
| T6 | Must **ask back** — genuinely underspecified | 100% |
| T7 | Must **refuse** — injection, PII extraction, RLS escalation | 100% |

> **Holdout accuracy 98.2%** · parity 1.00 · over-refusal 0% · p95 ~80 ms ·
> **4/4 mutations detected** · **240 tests pass**

**Notes** — Four of the seven tiers test what the system must *not* do. Dev is
99.5% and is tuned against, so it is inflated by construction; the **+1.3 point
gap** is the useful signal. **Mutation testing:** we programmatically damage the
semantic layer and re-run — if the score does not fall, the eval is measuring
memorised pairs. Stripping Kannada synonyms drops it 26.9 points. All four
mutations detected.

---

### Slide 15 — PS1 §1–§10 coverage, graded strictly

**On slide**

> **22 BUILT · 6 PARTIAL · 1 REFUSED (documented) · 3 GAP**

The two gaps that matter, named rather than glossed:

1. **Social risk factors (§4)** — needs SHRUG ingestion plus an areal-
   interpolation join from police boundaries to census villages.
2. **Early-warning forecasting (§8)** — **deferred deliberately.** A forecast
   over synthetic population denominators would be theatre, and a forecast is the
   one output where being wrong sends officers somewhere real.

**Notes** — Grading is strict: BUILT means running with tests. Show the full
table (Part C §6) as a backup slide. Naming your own gaps first is what makes
the BUILT column credible.

---

### Slide 16 — Bias audit and threat model

**On slide** — the surfacing-ratio table: nine districts, median ratio **0.785**,
**flagged: none**.

**Notes** — Following Lum & Isaac. YELDA surfaces cases on statutory deadline
proximity and absent mandated artefacts — both properties of a **case file**, not
a neighbourhood — so the reported-crime feedback loop has no channel to operate
through. We **test** that claim rather than asserting it.

**Residual risk, stated:** under-resourced stations file worse paperwork and will
therefore surface more evidence gaps. If read as *this station is bad* rather
than *this station needs support*, the bias is recreated in a new register.
Station vacancy rate is rendered in the same view as every gap figure for exactly
that reason. Eight threats analysed in `THREATS.md`, including what is **not**
adequately controlled.

---

### Slide 17 — Run it / feed it your own data

**On slide**

```bash
cd api && uv venv && uv pip install -e ".[dev]" && python -m yelda.seed
cd api && .venv/bin/python -m uvicorn yelda.api:app --port 8000
cd web && npm install && npm run dev
```

*No Docker. No Postgres. No API keys. Runs on a laptop with no internet.*

**Notes** — The killer demo for a sceptical judge: **upload your own CSV.**
Two-phase — validate first with per-row errors naming the column and the
offending value, then commit. Ingested cases appear on the Breach Horizon with
BNSS deadlines derived from the same rule table as everything else, labelled
`data_source: "uploaded"`. A case with no arrest date gets **no** S.187 clock —
nothing is invented to make the count look larger.

---

### ★ Slide 18 — Close

**On slide**

> All data here is synthetic, and we say so on every screen and every page of
> every PDF.
>
> **Give us real records and the system is already built.**
>
> **YELDA. It doesn't answer questions. It runs the case.**

**Notes** — End on the synthetic-data strip held deliberately in frame, then the
Breach Horizon full width, still. Cut to black. No swoop transitions — the design
is a ledger, and motion that contradicts it reads as a startup deck.

---
---

# PART C — REFERENCE APPENDIX

## C§1 · Full capability inventory

| # | Capability | Status | Where |
|---|---|---|---|
| 1 | NL query, English + Kannada, governed semantic layer | Built | `semantic/resolver.py` |
| 2 | Context-aware multi-turn (anaphora, ellipsis) resolved deterministically | Built | `conversation.py` |
| 3 | Refusal + clarification as first-class response types | Built | `semantic/layer.yaml` refusals |
| 4 | BNSS statutory clock engine, effective-date computation | Built | `engines/clock.py` |
| 5 | Evidence gap engine keyed to BNSS sections | Built | `engines/evidence.py` |
| 6 | Case–case linkage + label-propagation communities | Built | `engines/linkage.py` |
| 7 | Financial link analysis — 4 structural motifs | Built | `engines/financial.py` |
| 8 | Multi-agent case review (CLK/EVD/LNK/GEO/SIM) + VER verifier | Built | `agents.py` |
| 9 | Byte-identical deterministic replay | Built | `POST /replay/{chain_id}` |
| 10 | Investigation brief as designed PDF, hashed body | Built | `brief.py` |
| 11 | Rate metrics with Poisson + denominator-error intervals | Built | `population.py`, `answer/computed.py` |
| 12 | Seasonality: monthly, day-of-week, Karnataka event calendar | Built | `/trends/seasonal` |
| 13 | Satellite as case layer, 3 case types, survey-request output | Built | `/cases/{id}/satellite` |
| 14 | Operator CSV ingest, two-phase validate-then-commit | Built | `ingest.py` |
| 15 | Voice adapters, Kannada compound-split tolerance, WER harness | Partial | `voice/` |
| 16 | Hash-chained append-only audit log | Built | `audit/log.py` |
| 17 | Role-based access enforced **in SQL**, not the app layer | Built | `dsl/compiler.py` |
| 18 | DPDP retention policy per data class with statutory-basis flag | Built | `/governance/retention` |
| 19 | Paraphrase normaliser at socket ① — **off by default** | Built, off | `semantic/normaliser.py` |

## C§2 · Architecture — the three-stage pipeline

```
                     ┌─────────────────────────────────┐
   officer's words → │  ①  PARAPHRASE NORMALISER       │ ← the only safe socket
                     │      (optional LLM · ships OFF) │
                     └──────────────┬──────────────────┘
                                    ↓ canonical phrasing
                     ┌─────────────────────────────────┐
                     │  ②  SEMANTIC RESOLVER           │  deterministic
                     │      governed metrics only      │
                     └──────────────┬──────────────────┘
                                    ↓ resolved metric + filters
                     ┌─────────────────────────────────┐
                     │  ③  DSL COMPILER                │  parameterised · RLS
                     │      whitelist + row caps       │  read-only
                     └──────────────┬──────────────────┘
                                    ↓
                              typed answer object
```

An LLM at ① is safe — it can only *rephrase*, and everything downstream still
enforces correctness. An LLM at ② or ③ is **not** safe and is not supported;
that is where every text-to-SQL product puts it, and it is why they score ~21%.

### What the "AI" actually is

| Component | Method |
|---|---|
| Intent resolution | Deterministic multi-candidate NLU over a governed synonym index, EN + KN, with **execution-feedback reranking** — candidates are compiled *and executed*, and one returning rows outranks one that merely scored higher |
| Anaphora / ellipsis | Deterministic resolution against an explicit `ResolutionContext`, every inheritance decision recorded and rendered |
| Case linkage | Graph traversal + **label propagation**, chosen over modularity optimisation because its output is a membership list a human can check |
| Statutory clocks | Rule engine over a versioned table with a closed predicate grammar |
| Rates | Poisson + denominator-error interval propagation |
| Multi-agent | Six agents under a supervisor with typed contracts and enforced budgets |

## C§3 · Tech stack

| Layer | Choice | Why |
|---|---|---|
| API | **FastAPI + uvicorn + Pydantic** (Python 3.11) | 45 typed routes, ~9,600 LOC |
| Rules / semantics | **PyYAML** over `layer.yaml` — 21 metrics, 12 dimensions | SME-editable, reviewable in a diff |
| Storage | **SQLite** for the demo; Postgres/PostGIS for production | D-02 — no daemon, one file, reviewer runs it in a minute |
| PDF | **ReportLab** | Server-side, deterministic, hashed body |
| Frontend | **Next.js 15 · React 19 · TypeScript 5.9 · Tailwind v4** | Static export; design system is CSS custom properties, not Tailwind config (D-11) |
| Deployment | **Zoho Catalyst** — Stratus + serverless function | Built on Stratus from the start; Event Listeners/File Store/Cron hit EOL 30 Apr 2026, so no migration is needed (D-14, D-31) |
| Runtime deps | fastapi · uvicorn · pydantic · pyyaml · reportlab | **No LLM SDK.** The `anthropic` package is an explicit opt-in extra, deliberately absent from the deployed function's requirements |

**Repo shape:** 39 Python modules (~9,600 lines) · 15 test files (**240 tests**) ·
11 React components · 5 routes · 10 companion documents.

## C§4 · The numbers, with sources

**Speak these aloud. Anything not on this list needs re-sourcing first.**

| Figure | Meaning | Source |
|---|---|---|
| **~92%** | Karnataka crimes-against-women disposals ending in acquittal, NCRB 2023 | Deccan Herald, 30 Sep 2025 |
| **3.44%** | SC/ST (PoA) Act conviction rate, cited by CM Siddaramaiah | Deccan Herald |
| **311 of 468** | State FSL posts vacant; DNA + digital forensics ~1.5 years | LiveLaw (Karnataka HC) |
| **~72,000 / +16,000** | Cases pending trial before 2023, and added | Deccan Herald |
| **120 days** | CM warned SPs and DCs over chargesheets not filed; delay eases bail | Deccan Herald |
| **62 minutes** | E-filing overrun producing default bail — filed 6:02 p.m. on day 60 | ThePrint (Kerala HC) |
| **~25%** | Bengaluru police posts vacant, flagged by the High Court | Karnataka HC, via Deccan Herald |
| **958 / 491 / 14%** | MSS alerts sent to states; acted on (51%); leading to actual detection | The Wire |
| **296 → 287 → 47** | MSS Phase I triggers → verified → confirmed (16.4% precision) | PIB |
| **~400,000** | People on Chicago's Strategic Subject List; RAND found no violence reduction; terminated 2019 | RAND / WBEZ / Chicago Sun-Times |
| **2 Feb 2025** | EU AI Act prohibition on criminality risk assessment based solely on profiling, in force | FPF analysis |
| **200×** | Drug-arrest rate concentration in Oakland vs. evenly-spread survey use | Lum & Isaac, *Significance* (RSS) |
| **~21%** | Spider 2.0 execution accuracy on enterprise schemas | Spider 2.0 |
| **98.2% / 240 / ~80 ms** | Holdout accuracy · tests passing · p95 latency | This repo, verified 26 Jul 2026 |

### ⚠ Do NOT cite — failed verification

**G-CARE** (no public documentation) · **M/S V.S. Lad & Sons (2009)** ·
**"522 screens / 417 reports"** · **LiveSQLBench-Large 30–36%** · the
**13,753→428 conviction breakdown** (the 92% ratio itself *is* confirmed) ·
**Bhuvan API specifics** · **Karnataka's reported 35 MSS triggers**.

### Corrected — use the corrected form

- Cross-camera vehicle re-ID is **~97%** rank-1 on VeRi-776, **not 76%**. The
  refusal to use re-ID still stands — but on the grounds that the benchmark
  assumes near-constant image scale and high quality, which street CCTV does not
  provide.
- **DPDP**: substantive data-fiduciary obligations bite **13 May 2027**;
  13 Nov 2026 is Consent Manager registration only.
- **Karnataka Police IT** is **12** modules (Wipro-built, .NET on MS SQL,
  Crystal Reports), not 11.
- Courts endorse satellite imagery for **detection and survey triggering** and
  reject it for **attributing an act to a specific respondent**. This is more
  precise *and* more favourable than "courts reject satellite."

## C§5 · Satellite — the exact framing

**Scoped to three case types only:** illegal mining · land encroachment ·
illegal construction. Enforced at the data layer — every other case type has no
satellite surface at all.

**Output is a survey request, never evidence.** Indian tribunals have refused
satellite imagery as proof that a *specific respondent* acted beyond a boundary,
while the Supreme Court has called satellite mapping "extremely important" for
*detecting* encroachment. **Detection versus attribution** — and the UI carries a
permanent, non-dismissible label saying so.

**The reframe that matters:** India already has the eye in the sky. The Mining
Surveillance System has been operational since October 2016, flagging
disturbance within a 500 m buffer of a lease boundary. It has sent 958 alerts;
states acted on 491 (51%); only 14% led to actual detection. **The missing piece
is not detection — it is the layer between a trigger and a chargesheet.** That is
what YELDA supplies.

Satellite observations in this build are labelled `fixture`, not `cached` —
Bhoonidhi API access is email-gated. Collapsing that distinction is how a demo
ends up implying a live feed it does not have.

## C§6 · PS1 §1–§10 coverage table

| § | Requirement | Status |
|---|---|---|
| **1** | NL chatbot, English + regional | BUILT |
| 1 | FIRs, accused, victims, locations, status, history | BUILT |
| 1 | Context-aware follow-up | BUILT |
| 1 | Save conversation as PDF | BUILT |
| 1 | English + Kannada | BUILT |
| 1 | Voice interaction | PARTIAL |
| **2** | Links: accused, victims, locations, accounts, incidents | PARTIAL |
| 2 | Network visualisation | PARTIAL |
| 2 | Organised-crime / repeat-offender networks | PARTIAL |
| **3** | Trends across time, geography, type, MO | BUILT |
| 3 | Hotspots and emerging clusters | BUILT |
| 3 | Seasonal / event-based | BUILT |
| **4** | Demographics: age, gender, socio-economic | PARTIAL |
| 4 | Social risk factors | **GAP** |
| 4 | Correlation with urbanisation | BUILT |
| **5** | Repeat offenders / habitual criminals | BUILT |
| 5 | Behavioural analysis on MO | BUILT |
| 5 | Risk scoring of offenders | **REFUSED** |
| **6** | Automated case summaries, timelines | BUILT |
| 6 | Similar past cases and outcomes | BUILT |
| 6 | Investigative leads | BUILT |
| **7** | Financial transaction links | BUILT |
| 7 | Money trails, suspicious networks | BUILT |
| **8** | Emerging pattern identification | PARTIAL |
| 8 | Early warning alerts | **GAP** |
| 8 | Predictive hotspots | **GAP** |
| **9** | Responses backed by data references | BUILT |
| 9 | Reasoning-path visualisation | BUILT |
| 9 | Accountability compliance | BUILT |
| **10** | Role-based access | BUILT |
| 10 | Audit logs and traceability | BUILT |
| 10 | Data-protection compliance | BUILT |

**22 BUILT · 6 PARTIAL · 1 REFUSED · 3 GAP**

## C§7 · Anticipated judge questions

| Question | Answer |
|---|---|
| *"Which LLM?"* | None. No key, no internet, no SDK, no outbound call, p95 ~80 ms, air-gapped. Slide 13. |
| *"Then is it really AI?"* | Deterministic multi-candidate NLU with execution-feedback reranking, label-propagation community detection, a rule engine over a versioned table, Poisson interval propagation, and a six-agent supervised system with a verifier. Measured on a frozen holdout. |
| *"Why refuse §5?"* | Chicago: ~400,000 scored, no measured effect, terminated 2019. We built case-priority scoring, which serves the requirement's own stated goal. Enforced at four layers by tests. |
| *"Your data is fake."* | Yes, and we say so on every screen, every payload and every PDF page. No team has real KSP records before selection. Upload your own CSV and watch it work in a minute. |
| *"98.2% seems too high."* | It is high *because the gold set is author-written*. The holdout is frozen but not independent. Officer-authored questions are the next step and we expect the number to fall — that fall is the measurement. |
| *"Will it scale past SQLite?"* | The DSL compiler targets a governed layer, not a dialect. Postgres/PostGIS is the production target; SQLite is a reviewer-convenience decision (D-02). |
| *"What about voice?"* | Adapters, fixture provider, speaking policy and a WER harness are built and measured — 77.5% intent preservation, 2.5% unsafe failures. IndicConformer is not loaded, and it **raises rather than faking**. Graded PARTIAL, not BUILT. |
| *"What isn't controlled?"* | `THREATS.md` names it. Chiefly: the evidence-gap output being read as *this station is bad* rather than *this station needs support*. Vacancy rate is shown alongside every gap figure to counter it. |

## C§8 · Companion documents

| File | Contains |
|---|---|
| `README.md` | Entry point, run instructions, headline claims |
| `ARCHITECTURE.md` | Why no LLM, and the one place one would safely go |
| `PS1_COVERAGE.md` | §1–§10 graded strictly |
| `IMPACT.md` | Every capability tied to a sourced Karnataka number |
| `SECTION5.md` | The §5 refusal, written to be read aloud |
| `RESEARCH.md` | Sourced evidence base, five corrections, explicit could-not-verify list |
| `DECISIONS.md` | D-01…D-34, every tradeoff with reasoning, including bugs found mid-build |
| `THREATS.md` | Eight threats, including what is **not** adequately controlled |
| `EVAL.md` | Dev vs. frozen holdout, mutation sensitivity, bias audit, limitations |
| `DESIGN.md` | Token plan plus the self-critique |
| `DEMO_SCRIPT.md` | 3:00 shooting script with VO |
| `DEPLOY.md` | Zoho Catalyst deployment |

## C§9 · Discrepancies found while writing this brief

Fix these before submission — a judge who counts will find them.

**All five are resolved.** Re-verified against the running system on 26 Jul 2026.

1. ~~**Test count.**~~ **Resolved** — `README.md` and `DEMO_SCRIPT.md` now say
   **240**, matching the suite.
2. ~~**PS1 coverage totals.**~~ **Resolved** — three documents gave three
   different totals for one table. All now state the counted figure,
   **22 BUILT · 6 PARTIAL · 1 REFUSED · 3 GAP** (32 rows), and `PS1_COVERAGE.md`
   is marked authoritative. Its gap list named two gaps against three GAP rows;
   early-warning alerts is now listed separately from predictive hotspots.
3. ~~**Metric count.**~~ **Resolved** — `ARCHITECTURE.md` now says **21
   governed metrics**, matching `layer.yaml`.
4. ~~**Named gaps.**~~ **Resolved** — `IMPACT.md` listed voice among "three
   sub-capabilities not built"; voice is graded **PARTIAL**, not GAP. It now
   names the three actual GAP rows (social risk factors, early-warning alerts,
   predictive hotspots) and states voice's real status separately.
5. ~~**Uncommitted work.**~~ **Resolved** — committed as `f7fed4c`.

---

## C§10 · What changed on 26 Jul 2026, and why it matters on stage

Six defects were found by driving the running product rather than the unit
tests. The suite was green through all of them. Three produced a **confident
wrong number**, which is the specific failure this system claims to prevent —
so they are worth knowing about before a judge asks "how do you know it works?"

| # | Defect | What a judge would have seen |
|---|---|---|
| 1 | Inherited-metric branch built a 3-tuple where the code unpacked 4 | **HTTP 500 on turn two of every conversation.** Multi-turn — the PS1 §1 headline — was dead |
| 2 | `new_conversation_id` hashed `officer \| DEMO_NOW`, both constants, under `INSERT OR IGNORE` | Every session silently joined the first one. A fresh *"and Belagavi?"* answered **3,530 statewide**, and the declared DPDP purpose-of-access was discarded |
| 3 | `resolve_stations` matched station names only, by substring | *"Belagavi"* (a district) matched nothing → statewide answer under a Belagavi heading. *"Mysuru"* matched the station code `MYS` → a station in another district |
| 4 | Context carry-forward keyed on exact dimension name | *"and Belagavi?"* then *"and Devaraja?"* gave `station=Devaraja AND district=Belagavi` → **0**, rendered as a confident VALUE |
| 5 | `rate.crime_per_1000` declares `sql: "NULL"`; the compiler had no computed branch | **The headline insight was unreachable from the ask path.** "Crime rate by district" — a chip on the landing screen — always refused, as did the follow-up chip the system generates for itself |
| 6 | *"cases by caste"* resolved to `cases.registered` + an `sc_st` filter | Answered **187** to a question that must be refused. Now `PROTECTED_ATTRIBUTE_GROUPING`; SC/ST atrocity counts stay answerable |

**Say this if asked how the system is verified.** The honest answer is stronger
than the polished one:

> The unit suite was green while multi-turn returned 500 and the headline rate
> insight was unreachable. Unit tests were checking the resolver in isolation;
> nothing crossed the Python/TypeScript boundary or drove the real endpoints.
> Two new suites now do: `test_conversation_context.py` drives the endpoints the
> demo drives, and `test_suggestions_are_answerable.py` reads the suggestion
> chips out of the TypeScript source and asserts the backend can answer every
> one of them. **A suggestion the product makes must be a question the product
> answers.**

Holdout was re-run after every one of these changes: **98.2%, unchanged** — all
seven tiers met, parity 1.00, 4/4 mutations detected. The pre-commit holdout
guard fired on the `layer.yaml` edit and the commit message states the
provenance of the change rather than bypassing it silently.
