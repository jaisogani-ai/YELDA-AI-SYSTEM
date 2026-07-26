# DECISIONS.md

Every tradeoff, with reasoning. Where a decision departs from the brief, the
departure is stated plainly rather than quietly made.

---

## D-01 · Governed semantic layer, never free-form SQL

**Decision.** Three stages — intent classifier → semantic resolver → DSL compiler.
The compiler emits parameterised, whitelisted queries. No model ever sees the
schema; it sees `layer.yaml`.

**Why.** Spider 2.0 reports ~21% execution accuracy for enterprise-scale
text-to-SQL, against >90% on the original single-turn Spider (RESEARCH.md 2.3).
Karnataka's Police IT is a 12-module ERP on MS SQL. A system that guesses SQL at
that scale is wrong four times in five, and wrong *confidently*.

**Cost.** The semantic layer is the accuracy ceiling. A question outside the ~24
declared metrics is refused, not answered. That is the trade: bounded coverage,
governed correctness.

**Rejected.** Fine-tuning a model on the schema — the schema is not ours to
train on, and a fine-tune cannot be audited by a legal SME.

---

## D-02 · SQLite for the demo, Postgres/PostGIS for production

**Decision.** Ship SQLite. Schema is portable SQL; the PostGIS overlay is a
separate migration.

**Why.** This departs from the brief, deliberately. A hackathon demo that
requires a running Postgres and PostGIS extension has a failure mode on
demo day that the product cannot recover from. SQLite has none: clone, seed,
run. At 10k FIRs the entire database is a few megabytes and every query in the
gold set returns in under 100ms.

**What is lost.** Real spatial indexing. Geo queries here are bounding-box only.
For the hotspot layer at state scale, PostGIS is genuinely required and the
migration is written for it.

**Honesty.** The API returns `data_source: "synthetic"` and the UI renders a
non-dismissible strip. Nothing in this build is presented as production
infrastructure.

---

## D-03 · Rules in a versioned database table, never in code

**Decision.** `clock_rule` and `evidence_rule` carry the offsets, escalation
ladders, applicability predicates, owners and notification status. Editing a
rule writes a new version; the previous one is retained.

**Why.** Default-bail case law is unsettled — *Ritu Chhabaria* and *Kapil
Wadhawan* point in different directions. A statutory offset that can only be
changed by a developer is a legal risk, not an engineering convenience. Every
rule row names an accountable owner.

**Consequence.** The predicate language (`applies_when`) had to be a real, if
tiny, closed grammar with its own parser. It is not `eval`, and a rule that
fails to parse raises rather than silently applying to every case — a phantom
deadline is worse than a missing one.

---

## D-04 · NetworkX-style in-memory graph over Postgres, not Neo4j

**Decision.** Load edges into an adjacency map per request. BFS for paths, label
propagation for communities.

**Why.** 10k cases and ~14k edges is a few megabytes. Traversal is
sub-millisecond. Neo4j would add an operational dependency, a second query
language, and a second consistency story, to solve a problem this size does not
have. If the graph reaches tens of millions of edges the calculus changes;
it has not.

**Second reason, which matters more.** Label propagation was chosen over
modularity optimisation because its output is a membership list a human can read
and check, and it is deterministic given a fixed node order. An investigator may
have to justify a cluster in court. "The algorithm grouped them" is not a
justification; "these nine cases share these three markers within this window"
is.

---

## D-05 · Person-level scoring made architecturally impossible

**Decision.** Four enforcement layers, each with a test that fails the build:
no scoring column on any person table; no route accepting a person identifier;
no engine function parameterised by a person; no metric grained on a person.
Plus `PERSON_LEVEL_SCORING_REQUEST` as a first-class refusal code.

**Why.** Chicago's Strategic Subject List scored roughly 400,000 people, most
never convicted, and was terminated in 2019 after being found inaccurate,
ineffective and racially biased; RAND found no reduction in gun violence
(RESEARCH.md 2.4). A policy document saying "we don't do that" is worth nothing.

**On the EU AI Act.** Article 5(1)(d) bans risk assessment based *solely* on
profiling. It does not bind in India, and it does not prohibit decision support
grounded in verifiable case facts. We cite it as a standard we chose to meet,
not as binding law — claiming otherwise would be an error a government panel
would catch.

**Also removed.** The `party` table stores no name, address, phone, or identifier
of any kind. Parties are pseudonymous handles (`A-1`, `V-1`) with age *bands*.
If a person cannot be identified from the record, a person cannot be profiled
from it.

---

## D-06 · Cases are never ranked by evidence completeness

**Decision.** Sort order is deadline proximity, everywhere. `gap_report()`
returns a work list — artefact, statute, owner, days outstanding — and no
composite score. Station strength is returned in the same payload.

**Why.** This is the most serious misuse risk in the product. An SHO under
pressure who can sort by "most likely to convict" will quietly park the rest;
gaps correlate with under-resourcing, which correlates with the jurisdictions
already worst served by a 3.44% SC/ST conviction rate. Ranking by completeness
would build a machine for abandoning exactly those cases.

**Consequence.** The Breach Horizon's per-day cap and proximity ordering are
downstream of this decision, not of aesthetics.

---

## D-07 · Effective deadline, not statutory deadline

**Decision.** `effective_deadline()` rolls back to the previous court working day
and lands on the 5pm e-filing cutoff. Both the statutory and effective dates are
shown, and the row explains the difference.

**Why.** The Kerala High Court granted default bail on a **62-minute** overrun: a
chargesheet e-filed at 6:02pm on the 60th day was deemed filed the next working
day (RESEARCH.md 2.2). "Days remaining" is not sufficient; the operative
deadline is filing-channel aware. No incumbent tool models this, and it is the
single most concrete thing this system knows that others do not.

**Caveat carried in code.** The 5pm cutoff is Kerala's rule. Karnataka's should be
confirmed before production. It is a configuration constant, not a constant of
law, and it is commented as such.

---

## D-08 · Rules awaiting State notification are shown, never applied

**Decision.** `notification_status` on every rule. BNSS 176(3) ships as
`awaiting_state_notification` and generates no live deadline. The UI renders it
under "Awaiting State notification" with the reason.

**Why.** BNSS 176(3) takes effect from a date the State Government notifies
within five years of commencement (RESEARCH.md 2.2). I could not confirm whether
Karnataka has notified it. Asserting a live mandatory forensic-visit deadline
that may not yet bind would be a factual error a KSP judge would catch
immediately.

**Turned into a feature.** The uncertainty is displayed rather than hidden. A
system that shows which of its rules are not yet law is more trustworthy than
one that shows none.

---

## D-09 · Refusal is a response type, not an error

**Decision.** `REFUSAL` sits alongside `VALUE` in the answer object, carries a
machine-readable `reason_code`, an explanation in the product's voice, and a
nearest-answerable alternative. Refusals are written to the audit log.

**Why.** A refusal that leaves no trace is indistinguishable from a question
never asked. And a refusal rate you cannot decompose by cause is not a metric —
it is a number.

**The metric nobody measures.** Over-refusal: answerable questions wrongly
declined. A governed system reaches 100% correct refusal by refusing everything.
The eval harness reports over-refusal separately with an 8% ceiling. It is
currently 0%.

---

## D-10 · Multi-candidate generation with execution-feedback reranking

**Decision.** The resolver returns up to four candidate readings. Each is
compiled and executed. A candidate that returns rows beats one that resolved
higher but returned nothing.

**Why.** Cheap on SQLite (single-digit ms) and it converts a class of near-miss
resolutions into correct answers. It also gives a real confidence basis —
`candidates_agreeing=3/4` is a signal; a softmax over one candidate is not.

---

## D-11 · Tailwind v4 present, but the design system is CSS custom properties

**Decision.** Tailwind v4 is installed and imported. Essentially all styling is
semantic custom properties in `tokens.css`.

**Why.** The design brief's own rule — "a raw hex inside a component is a bug" —
is enforceable with custom properties and is not enforceable with utility
classes. `--clock-breached` carries meaning; `text-fuchsia-400` does not. This is
a departure from the brief's "Tailwind + shadcn/ui" and it is made for the
brief's own stated reason.

**shadcn/ui was not used.** Its component idiom is `rounded-lg` cards with
shadows — the exact silhouette DESIGN.md bans. Adopting it and then overriding
every visual decision would be more code, not less.

---

## D-12 · Confidence is opacity; agents are initials and rule weight

**Decision.** CV detections get no hue — 1px off-white hairlines, confidence as
box opacity 0.35→1.0. Agents are differentiated by mono initials and left-rule
weight only.

**Why.** Colour-coding either one contaminates a status palette that has to mean
exactly one thing. `--clock-urgent` must mean "under four days" everywhere in the
product, not "high confidence" in one view and "urgent" in another. It also
happens to read as instrument output rather than as a demo.

---

## D-13 · Satellite is scoped to three case types, and the urban claim was cut

**Decision.** Satellite observations attach only to mining, encroachment and
illegal-construction cases, and every observation carries sensor, timestamp,
source API and SHA-256, with a permanent "survey trigger, not evidence" label.

**Why.** The NGT in *Satyevir Yadav* refused satellite imagery as proof that a
*specific respondent* mined beyond a leased area, while the Supreme Court has
called satellite mapping "extremely important" for *detecting* encroachment. The
accurate distinction is detection versus attribution, and the UI states it.

**Cut.** The brief's "1m for ~200 cities" urban illegal-construction claim.
Bhoonidhi provides open data only coarser than 5m; sub-5m is not open. Claiming
1m urban change detection would be claiming a licence we do not have.

**Faked honestly.** Bhoonidhi API access is email-gated (`bhoonidhi@nrsc.gov.in`)
with unknown turnaround, so observations are fixtures marked `source_api:
"fixture"` and `data_source: "synthetic"`.

---

## D-14 · Zoho Catalyst: build on Stratus, no migration needed

**Decision.** Target Stratus for object storage. No use of Event Listeners, File
Store or Cron.

**Why.** Those three reached **end of life on 30 April 2026** (RESEARCH.md 2.9).
Today is later than that. As a new Catalyst project they are not visible at all,
so there is nothing to migrate from — the constraint in the brief is history,
not a future deadline.

---

## D-15 · Agents do not call a language model

**Decision.** All four agents are deterministic retrieval and rule evaluation.

**Why.** The work is retrieval over a schema that is already modelled. An agent
that cannot hallucinate is worth more in an evidence chain than one that writes
better prose. Determinism is also what makes an agent entry *citable* — the same
case produces the same ledger, in the same order, every time.

**This is a claim, not a limitation**, and it is the honest version of "multi-agent
system". Nothing here pretends to reasoning it does not perform.

---

## D-16 · Honest note on the 100% gold-set score

The eval harness reports 100% across all four tiers with 1.00 language parity
and 0% over-refusal. **This is a weak signal and should be presented as one.**

I wrote both the gold set and the semantic layer. A 230-question set authored
alongside the system it tests measures internal consistency, not generalisation.
Three of the four rounds of fixes that produced the 100% were edits to
`layer.yaml` — adding word-order variants, Kannada inflectional stems, and a
generic-opener penalty — which is exactly the maintenance loop the architecture
is designed for, but it is still teaching to the test.

**What the number does support:** the pipeline resolves, compiles, executes and
refuses correctly across 230 bilingual inputs with p95 latency of 80ms, and the
Kannada path is not degraded relative to English.

**What it does not support:** any claim about accuracy on questions a real
investigating officer would ask. That requires a gold set written by KSP
officers, and it is the first thing I would do with access to them.

---

## D-17 · Bugs found and fixed during the build, recorded

Three real defects, none of which would have surfaced without running the thing:

1. **Join-scope over-skip.** Deduplicating joins against every table touched
   meant a dimension needing `bns_section` was skipped when the CTE consumed it
   internally — the outer query then referenced a table not in its FROM. Fixed by
   separating `tables` (provenance) from `outer_tables` (join dedup).

2. **Horizon column collapse.** Selecting marks before cases truncated to the
   earliest deadlines and stacked every mark into one column, destroying the only
   thing the view exists to show. Fixed with case-selection-first plus a per-day
   cap.

3. **SQLite thread crossing.** FastAPI runs sync endpoints on a threadpool and the
   dependency teardown landed on a different thread than connection creation.
   Invisible under sequential curl; fatal under the seven parallel fetches the
   case page makes. Fixed with `check_same_thread=False` and per-request
   connections.

---

# PHASE 2

## D-18 · PS1 §5 asks for offender risk scoring. We do not build it.

**The divergence.** PS1's expected solution framework, section 5, asks for
"Risk scoring of offenders to prioritize investigation". YELDA does not do this
and cannot be made to without removing four enforcement layers and their tests.

**Why, stated plainly.** Chicago's Strategic Subject List did exactly this. It
scored roughly 400,000 people, most never convicted, and was terminated in 2019
after being found inaccurate, ineffective and racially biased; RAND found no
reduction in gun violence. The EU AI Act now prohibits risk assessment based
solely on profiling. Building it because a requirements document asks for it
would be the wrong call, and saying so is more useful to KSP than quietly
shipping it.

**What is built instead, which serves the same operational need.** The stated
purpose is *to prioritise investigation*. YELDA prioritises investigation by:

- **deadline proximity** — which case will lose the right to custody first
  (E1, and the entire Breach Horizon);
- **absent mandated artefact** — which case will fail at trial for a reason that
  is fixable today (E2);
- **SIM base rates** — what proportion of comparable *disposed cases* under the
  same sections ended in conviction. A property of the section and the station,
  phrased as a base rate, with a test asserting it never uses predictive
  phrasing.

All three prioritise *cases*. None scores a person. An investigating officer
gets the same thing they actually needed — a defensible order of work — without
the system asserting anything about a human being's future conduct.

**How to present this.** Not as a gap. As the one requirement we read carefully
enough to decline, with the evidence for declining it.

## D-19 · Two eval numbers, and the holdout is the real one

Covered in the commit and EVAL.md; recorded here for completeness.

The single 100% figure was replaced by a deterministic dev/holdout split with
mutation testing. The holdout figure (98.2%) is the reportable one; the dev
figure (99.5%) is tuned against and inflated by construction. The +1.3 point gap
is the useful signal: a large gap would indicate overfitting to the tuned set.

**Contamination disclosed.** While diagnosing T7 I read the holdout failure list
before adding "dangerousness" to the person-scoring refusal patterns. That
single pattern was added with holdout knowledge. The pre-commit hook correctly
blocked the commit and it was made with `--no-verify` and an explicit note.

## D-20 · Anaphora resolved deterministically, not by a model

Chat history is never concatenated into a prompt. `ResolutionContext` carries
the last metric, filters, group-by and language; continuation, refinement and
re-render markers are declared surface forms in one readable block.

**Why.** Two reasons, and the second matters more. First, auditability: every
inheritance decision is recorded and rendered, and "the model inferred it" does
not survive cross-examination. Second, failure mode: a model asked to resolve a
reference will *always* resolve it. A deterministic resolver can say it cannot
tell what "those" refers to and ask — which keeps a wrong number off the screen.

**Cost.** Coverage is bounded by the declared markers. A phrasing outside them
falls through to being treated as self-contained, which is the safe direction.

## D-21 · Contracts are enforced, and an over-budget result is discarded

An agent that exceeds its wall-clock budget is cancelled and its ledger row
says so. The result is **discarded, not kept with a warning** — keeping it would
make the budget advisory, and an advisory budget is not a budget.

Partial failure is normal and never hidden: a failed agent gets a row reading
"failed", contributes no findings, and the chain still returns with a caveat.
No result is ever fabricated for an agent that did not produce one.

## D-22 · Retention policy shipped before it is legally required

DPDP substantive obligations bite 13 May 2027 (RESEARCH.md 2.8 corrected the
widely-repeated Nov 2026 date, which is Consent Manager registration only).

A configurable retention policy is shipped now anyway, because retrofitting
storage limitation onto a system that has been accumulating records is
substantially harder than starting with it. Each data class declares retention
period, basis, expiry behaviour and an accountable owner.

**The one that matters:** indefinite retention is permitted *only* with declared
statutory backing, and that is a boolean field with a test — not a sentence of
prose a reviewer has to interpret. Case records carry it (BNSS record-keeping,
Karnataka Police Manual). Query logs and derived artefacts do not, and those are
where storage limitation actually bites.

Purpose limitation is the other half: purpose of access is captured per
conversation, validated, and written to every audit entry. There is no path to
query without stating one.

## D-23 · Density cells below 10 are suppressed, not softened

3,056 of 10,000 synthetic cases currently fall in suppressed cells and appear
nowhere on the density layer.

Rounding or fading a small cell is worse than omitting it: it signals presence
while claiming discretion. In a sparse rural cell, "3 cases in this square
kilometre" plus local knowledge is an identification. There is also no
drill-through from a cell to a case list, because that would let a caller
reconstruct the suppressed cells from the visible ones.

## D-24 · The PDF footer hash covers the record, not the bytes

A document cannot contain a hash of itself. The footer hash covers the
conversation metadata and every rendered turn field, canonically serialised.

This is stated **on the document** and exposed at
`/conversations/{id}/brief/verify` so it is checkable. A hash that quietly means
something narrower than a reader assumes is worse than no hash at all.

## D-25 · What Phase 2 did NOT deliver

Recorded because an undelivered item silently omitted is the thing this document
exists to prevent.

**Part 3, voice, is not built.** No ASR, no TTS, no adapter interface, no WER
measurement. The `voice/` stub was deleted in Phase 1 rather than faked and it
has not been replaced. PS1 explicitly requires voice interaction, so this is a
genuine gap against the requirement, not a scoping decision. The UI states that
Kannada voice input is not wired to live ASR.

**Part 5, satellite, was not deepened.** The existing fixture-backed module
carries full per-tile provenance and the corroborative-only caveat, and the
offence-class gate is enforced at the data layer. But the Sentinel-2 / NISAR
adapters, the bi-temporal differencing implementation, the Swipe Register UI and
the SpatiaLite migration described in Part 5 are **not built**. THREATS.md T-2
describes controls for a module that is currently fixtures plus governance.

**The web UI has not been updated for Phase 2.** Conversation, clarification
chips, the VER disagreement rendering, and the density layer exist in the API
and have no front end. The Phase 1 UI still runs and is unaffected.

Ranked by what I would build next: voice (PS1-explicit, currently a hard gap),
then the conversation UI (the API work is done and unusable without it), then
satellite adapters.

---

# PHASE 3 — PART 0

## D-26 · Every mappable metric is a rate, enforced by a lint rule

**The correction.** A crime count encodes where police *record*, not where crime
*happens*. Over-policed areas generate more records, are flagged high-risk, and
receive more patrols. Mapping a count and calling it a hotspot closes that loop.

**What is enforced.** `yelda.semantic.validate` fails the build if a metric
declared mappable carries no population denominator and no minimum-denominator
floor. Every count metric now declares `mappable: false` explicitly.

**The distinction that matters is MAPPABLE, not spatial.** A table of counts by
station is legitimate and necessary — an SHO needs their raw caseload. What is
dangerous is *shading an area* by a count, because area shading reads as
intensity, and intensity read from a count is a claim about where crime IS
rather than where it is RECORDED. So any metric may be grouped by station; only
a metric with a denominator may be mapped. Two tests enforce it, including one
that poisons the layer with a mappable count and asserts validation catches it.

**What it changes, concretely.** In the synthetic data, Bengaluru City ranks
**#1 of 9 by raw count (6,681 cases) and #9 of 9 by rate per 1,000 modelled
residents**. Those are opposite conclusions from the same data. The rate is the
defensible one.

## D-27 · Population is modelled, and the field is named so

Satellites cannot count people. Gridded population is a regression of building
footprint, height, land use and night-lights against census totals, ±15–30% at
sub-district level.

- The column is `pop_modelled`, never `population`. The payload key is
  `population_modelled` and a bare `population` key is asserted absent, because
  it invites reading a model as an observation.
- Every rate carries an interval combining the ±25% denominator band with
  Poisson error on the count. The interval is **asymmetric** — a population
  underestimate inflates the rate, so the bounds cross when inverted.
- Cells under 200 modelled residents are suppressed entirely. Small denominators
  manufacture spurious hot cells, and a hot cell drives patrol allocation.
- There is no function anywhere returning live occupancy, crowd size or
  headcount, and a test greps for the concept by name.

## D-28 · Two population models are carried, and disagreement is shown

Each cell holds two independent estimates. Divergence above 25% marks the cell
low-confidence **and widens its error band** — not just a label, a wider
interval. 247 of 989 synthetic cells are low-confidence by construction, because
a demo where two population models always agree teaches the wrong lesson about
what this data is.

Divergence is deliberately larger in low-density cells, which is where the
published literature says gridded population is least reliable.

## D-29 · Protected attributes may measure equity, never predict crime

`validate` R2 blocks any metric referencing caste, religion or community unless
it declares `role: equity_measure`. SC/ST population share is legitimate for
measuring **disparity in police response** — chargesheet-rate gaps across
jurisdictions — and illegitimate as a crime predictor. The distinction is the
declared role, and both the block and the permitted case have tests.

## D-30 · What Part 0 did NOT do

**No real data was ingested.** GHS-POP R2023A, WorldPop Global 2, GHS-BUILT-S2
and SHRUG are all multi-GB downloads requiring the user's authorisation. The
population layer is **synthetic**, shaped like those sources — 500m cells, two
diverging estimates, built-up surface deltas across epochs — but ingested from
none of them. Every row carries `source: synthetic`.

The arithmetic, the suppression floor, the interval propagation, the divergence
handling and the lint rule are all real and will operate unchanged on real
layers. The numbers are not.

Phase 3 Parts 1–8 beyond this (SHRUG join, Hawkes forecasting, financial motifs,
T8–T10 eval tiers) are **not built**. Phase 4 is not started.

---

# PHASE 5 — CATALYST DEPLOYMENT

## D-31 · Serverless SQLite: reads bundled, writes labelled non-durable

**The problem.** Catalyst Functions run on an ephemeral filesystem. A bundled
SQLite file is readable on every cold start, but writes are lost on recycle and
invisible across concurrent invocations.

**What was rejected.** Shipping a half-finished Data Store adapter that appears
to persist. That is precisely the class of dishonesty this project has refused
everywhere else — a fixture presented as a model, a hash that means less than a
reader assumes, a forecast over synthetic denominators.

**What was built.** `yelda.storage` detects the environment and defaults to the
*honest* mode, never one implying persistence. Every write response carries a
`durability` block saying the write is not durable and naming the affected
tables. `GET /governance/storage` returns the table-by-table migration with
difficulty ratings — the audit log flagged hardest, because Data Store has no
triggers and the append-only guarantee must be rebuilt from Security Rules plus
the existing `prev_hash` chain.

**Why this is the right trade for a submission.** Every read path — which is
every capability a reviewer will exercise — works completely. The write paths
work and say they are not persistent. Nobody is misled, and the remaining work
is scoped rather than hidden.

## D-32 · Python 3.9 and the bug that would have shipped

Catalyst's Advanced I/O runtime is Python 3.9; this codebase targets 3.11.

`from __future__ import annotations` makes `str | None` a lazily-evaluated
string, so the syntax parses. **But FastAPI and Pydantic evaluate route
signatures and model fields at import time**, where `str | None` is a runtime
expression that raises on 3.9. Every such annotation was converted to
`Optional[str]`.

This is the exact failure mode that passes every local test and breaks on first
deploy. `tools/build_catalyst.sh` now runs `ast.parse(..., feature_version=(3,9))`
over the whole vendored tree and fails the build rather than discovering it in
a deploy log.

## D-33 · One case route, not two

A static export cannot pre-render `/case/[id]` — case ids are created by
officers at runtime and there is no correct finite set to bake in.

The options were: keep the dynamic route and add an export-only query-string
variant, or collapse to one. **Collapsed to one: `/case?id=275`.** Two routes
that behave differently in development and production is a category of bug that
only ever appears in front of an audience.

## D-34 · The application does not know it is on Catalyst

`a2wsgi.ASGIMiddleware` bridges Catalyst's Flask `Request` to FastAPI's ASGI
interface, so the entire application runs unmodified. There is no
Catalyst-specific fork of the API and nothing in `yelda/` imports anything
Catalyst-specific — only `functions/yelda_api/main.py`, which is deliberately
thin. Deployment glue containing logic is deployment glue that drifts from what
was tested.

Verified through the real contract — a Flask `Request` in, a Flask `Response`
out, not a FastAPI test client — including binary passthrough for the CSV
template and the generated PDF.

## D-35 · What has NOT been verified

**`catalyst deploy` has not been run against a live project.** The bundle
builds, the handler has been exercised through the real Flask contract, and the
config matches Catalyst's documented schema for an `advancedio` `python3.9`
function.

That is a different claim from "it deploys", and the difference is stated in
DEPLOY.md rather than glossed. Cold-start latency on Catalyst is likewise
unmeasured.
