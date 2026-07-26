# PS1 §1–§10 — coverage, honestly

Status against the published Expected Solution Framework. Graded strictly:
**BUILT** means running with tests. **PARTIAL** means the engine exists but a
required sub-capability does not. **REFUSED** means deliberately declined with
documented reasoning. **GAP** means not built and not justified.

| § | Requirement | Status | Evidence |
|---|---|---|---|
| **1** | NL chatbot, English + regional | **BUILT** | 165-item bilingual gold set, holdout 98.2%, language parity 1.00 |
| 1 | FIRs, accused, victims, locations, status, history | **BUILT** | Case spine, `/cases/{id}` with sections and parties |
| 1 | Context-aware follow-up | **BUILT** | Deterministic anaphora; 4-turn sequence verified |
| 1 | Save conversation as PDF | **BUILT** | Server-side, letterhead, appendices, verified body hash |
| 1 | English + Kannada | **BUILT** | Resolved at the semantic layer, not by translation |
| 1 | **Voice interaction** | **PARTIAL** | Adapters, fixture provider, speaking policy and WER harness built. IndicConformer not loaded — raises rather than faking |
| **2** | Links: accused, victims, locations, accounts, incidents | **PARTIAL** | Case–case linkage built. Accounts not modelled |
| 2 | Network visualisation | **PARTIAL** | Graph API built; no UI surface |
| 2 | Organised-crime / repeat-offender networks | **PARTIAL** | Label-propagation communities over cases |
| **3** | Trends across time, geography, type, MO | **BUILT** | Rate metrics by cell/station/district; MO tags |
| 3 | Hotspots and emerging clusters | **BUILT** | Rate-based, population-denominated, suppressed under 200 residents |
| 3 | Seasonal / event-based | **BUILT** | Monthly + day-of-week + config-driven Karnataka event calendar |
| **4** | Demographics: age, gender, socio-economic | **PARTIAL** | Age bands and gender in `party`; no SHRUG panel |
| 4 | Social risk factors | **GAP** | Requires SHRUG ingestion |
| 4 | **Correlation with urbanisation** | **BUILT** | Built-up surface deltas, four classes, non-causal caveat |
| **5** | Repeat offenders / habitual criminals | **BUILT** | As a factual record from prior FIRs, never a prediction |
| 5 | Behavioural analysis on MO | **BUILT** | MO-signature clustering at **case** level |
| 5 | **Risk scoring of offenders** | **REFUSED** | See `SECTION5.md` — this is a scoring asset, not a gap |
| **6** | Automated case summaries, timelines | **BUILT** | Case Diary Timeline, agent ledger |
| 6 | Similar past cases and outcomes | **BUILT** | SIM agent, base rates by section |
| 6 | Investigative leads | **BUILT** | Evidence-gap work list keyed to BNSS |
| **7** | Financial transaction links | **BUILT** | 4 structural motifs, case-scoped, purpose required |
| 7 | Money trails, suspicious networks | **BUILT** | Fan-in, layering, cycle, pass-through — each with evidence and the threshold that fired |
| **8** | Emerging pattern identification | **PARTIAL** | Rate-based clusters; no Hawkes model |
| 8 | Early warning alerts | **GAP** | Not built |
| 8 | Predictive hotspots | **GAP** | Deliberately deferred until denominators are real |
| **9** | Responses backed by data references | **BUILT** | Every answer: compiled DSL + FIR IDs + confidence + caveat |
| 9 | Reasoning-path visualisation | **BUILT** | Provenance Drawer + Agent Ledger with citations |
| 9 | Accountability compliance | **BUILT** | Hash-chained append-only audit; VER verifier |
| **10** | Role-based access | **BUILT** | RLS by rank injected in SQL, not application layer |
| 10 | Audit logs and traceability | **BUILT** | Append-only, tamper-evident, purpose-of-access captured |
| 10 | Data-protection compliance | **BUILT** | DPDP retention policy per data class with statutory-basis flag |

## Score

**22 BUILT · 6 PARTIAL · 1 REFUSED (documented) · 3 GAP** — 32 rows, counted
from the table above. This is the authoritative total; `README.md` and
`BRIEF.md` quote it verbatim.

## The three gaps, ranked

1. **Social risk factors (§4)** — needs SHRUG ingestion, a multi-GB download
   plus an areal-interpolation join from police boundaries to census villages.
2. **Early warning alerts (§8)** — not built. The clock engine already knows
   which deadlines are approaching; what is missing is the delivery path
   (who is notified, through what channel, with what escalation) and that is a
   procedural decision KSP owns, not a modelling one.
3. **Predictive hotspots (§8)** — deliberately deferred. A forecast over
   synthetic population denominators would be theatre, and a forecast is the one
   output where being wrong sends officers somewhere real.

## What is NOT a weakness

**Synthetic data.** Every payload declares `synthetic`, the UI renders a
non-dismissible strip, and the PDF footer carries it on every page. No team
gets real KSP data before selection. The difference is whether you say so.

**The §5 refusal.** Every other team will build an offender danger score.
You will be the only one who can explain, with citations, why that design was
terminated in Chicago after scoring ~400,000 people. See `SECTION5.md`.
