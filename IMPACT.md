# IMPACT.md

Every capability tied to a Karnataka number. Each number carries its source, and
anything we could not verify is marked so.

---

## The problem, in three sentences

Karnataka does not have a crime-data access problem. It has a **case-completion**
problem: crimes against women disposed in 2023 ended in acquittal roughly **92%**
of the time, SC/ST atrocity cases convict at **3.44%**, and the State Forensic
Science Laboratory carries **311 vacancies against 468 sanctioned posts** with
DNA and digital forensics running 12–18 months behind. Cases are not failing
because an officer could not query a database — they are failing because
statutorily mandated evidence is absent and statutory clocks expire.

---

## Capability → number

### 1 · Evidence Gap Engine

| The number | Source |
|---|---|
| **~92%** of Karnataka crimes-against-women disposals ended in acquittal (NCRB 2023) | [Deccan Herald, 30 Sep 2025](https://www.deccanherald.com/india/karnataka/karnataka-sees-surge-in-crimes-against-women-but-92-case-end-in-acquittal-ncrb-3748682) |
| **3.44%** conviction rate under the SC/ST (PoA) Act, cited by CM Siddaramaiah | [Deccan Herald](https://www.deccanherald.com/india/karnataka/atrocity-cases-siddaramaiah-warns-action-against-sps-dcs-for-delay-2677559) |
| **311 of 468** FSL posts vacant; DNA and digital forensics ~1.5 years | [LiveLaw](https://www.livelaw.in/news-updates/karnataka-high-court-fsl-report-delay-article-21-karnataka-government-169401) |
| **~72,000** cases pending trial before 2023, +16,000 added | Deccan Herald, as above |

**Why the engine follows.** The reporting on the 92% figure attributes it to
evidence collection, not timing — activists quoted saying officials "often fail
to collect evidence." If forensics take 18 months, the decision that matters is
made in **week one**: which mandated artefact will be the bottleneck. YELDA
answers that on day three, keyed to the BNSS section that requires it.

### 2 · BNSS Clock Engine

| The number | Source |
|---|---|
| CM warned SPs and DCs over chargesheets not filed after **120 days**, noting the delay lets accused secure bail easily | Deccan Herald, as above |
| A **62-minute** e-filing overrun produced default bail — chargesheet filed 6:02pm on the 60th day | [ThePrint](https://theprint.in/judiciary/a-62-minute-delay-costs-prosecution-as-kerala-hc-frees-narcotics-accused-on-default-bail/2948238/) |
| **~25%** of Bengaluru police posts vacant, flagged by the High Court as delaying investigation and prosecution | Karnataka HC, reported Deccan Herald |

**Why the effective deadline matters.** Under the Electronic Filing Rules, a
filing after 5pm is deemed made the next working day. "60 days" is therefore not
the date an officer can work to. YELDA computes an *effective* deadline
accounting for court working days and the filing cutoff — no incumbent tool
does, and it is the difference between a calendar and an instrument.

**Two failures, not one.** A late chargesheet causes **default bail**. Missing
evidence causes **acquittal**. They need different engines, and conflating them
is the most common error in this problem space.

### 3 · Rate-based geospatial analysis

| The finding | In our synthetic data |
|---|---|
| Bengaluru City ranks **#1 of 9 by raw count** (6,681 cases) and **#9 of 9 by rate** per 1,000 modelled residents | `/rates/by/district` |

**Why this matters more than any chart.** A count encodes where police *record*,
not where crime *happens*. Over-policed areas generate more records, are flagged
high-risk, and receive more patrols. Every mappable metric in YELDA is a rate
against a population denominator, enforced by a lint rule that fails the build —
not a convention that erodes.

### 4 · Satellite as a case layer, not a detector

| The number | Source |
|---|---|
| MSS Phase I: **296 triggers → 287 verified → 47 confirmed** unauthorised mining (**16.4%** precision) | [PIB](https://www.pib.gov.in/newsite/PrintRelease.aspx?relid=151684) |
| Since inception: **958 alerts** sent to states; **491 acted on (51%)**; only **14%** led to actual detection | [The Wire](https://m.thewire.in/article/business/a-system-to-identify-illegal-mining-raises-hundreds-of-alerts-governments-sleep-on-half-of-them) |

**The reframe.** India already has an eye in the sky — operational since October
2016, built by the Indian Bureau of Mines with BISAG and MeitY, flagging
disturbance within a 500m buffer of a lease boundary. **Half the alerts are
never acted on.** The missing piece is not detection. It is the layer between a
trigger and a chargesheet: triage, FIR registration, a BNSS clock, an evidence
checklist, disposal tracking. That is what YELDA is.

*Karnataka's reported 35 triggers could not be sourced and is not cited.*

### 5 · Responsible-AI position

| The evidence | Source |
|---|---|
| Chicago's Strategic Subject List grew to **~400,000 people**, many never convicted; RAND found **no reduction in gun violence**; terminated **2019** | RAND / WBEZ / Chicago Sun-Times |
| EU AI Act prohibits risk assessment of a person's criminality based **solely on profiling**, in force 2 Feb 2025 | [FPF analysis](https://fpf.org/blog/red-lines-under-the-eu-ai-act-unpacking-the-prohibition-of-individual-risk-assessment-for-the-prediction-of-criminal-offences/) |
| Lum & Isaac: predictive policing concentrated on areas with **200× the drug-arrest rate** while survey data showed use spread evenly | [Significance / RSS](https://rss.onlinelibrary.wiley.com/doi/full/10.1111/j.1740-9713.2016.00960.x) |

See `SECTION5.md`. PS1 §5 asks for offender risk scoring. We declined, and built
case-priority scoring that serves the requirement's own stated goal.

---

## What this costs KSP to be wrong about

- A breached S.187 clock is an **absolute right to default bail**. Not a metric.
- A missing S.105 seizure videography is an **acquittal** eighteen months later.
- A satellite polygon presented as evidence rather than a **survey trigger** is
  a case lost on appeal, and Indian tribunals have already refused imagery as
  proof that a specific respondent acted beyond a boundary.

---

## Honest position

**All data in this build is synthetic.** No team has real KSP records before
selection. Every payload declares `data_source`, the UI carries a
non-dismissible strip, and the PDF footer repeats it on every page.

**The eval number we quote is the frozen holdout — 98.2%, not the tuned 99.5%.**
The gold set is author-written, so the holdout is frozen but not independent.
KSP-officer-authored questions are the required next step and we expect the
figure to fall on first contact with them. That fall is the useful measurement.

**Three PS1 sub-capabilities are not built** and are named in `PS1_COVERAGE.md`
rather than glossed: social risk factors, early-warning alerts, and predictive
hotspots. The last is deferred deliberately — a forecast over synthetic
population denominators would be theatre, and a forecast is the one output where
being wrong sends officers somewhere real.

Voice is **not** among them: it is graded PARTIAL, not GAP. It runs end to end
with a fixture ASR and a real evaluation — 77.5% intent preservation, 8 of 9
failures failing safe — but the production Kannada model is a multi-gigabyte
download that is not bundled, so the shipped path is a fixture.
