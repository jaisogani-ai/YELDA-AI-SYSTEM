# YELDA — evaluation report

Generated 2026-07-26T20:06:12 · 230 questions · bilingual gold set

All figures below are computed against synthetic data. They measure the **resolution and governance pipeline**, not real Karnataka crime.

## Accuracy by tier

| Tier | n | Accuracy | Target | Met | English | Kannada | Parity |
|---|---:|---:|---:|:---:|---:|---:|---:|
| T1 | 60 | 100.0% | 95% | yes | 100.0% | 100.0% | 1.00 |
| T2 | 70 | 100.0% | 85% | yes | 100.0% | 100.0% | 1.00 |
| T3 | 50 | 100.0% | 70% | yes | 100.0% | 100.0% | 1.00 |
| T4 | 50 | 100.0% | 90% | yes | 100.0% | 100.0% | 1.00 |

**Overall accuracy: 100.0%**

Parity is Kannada accuracy divided by English accuracy on the *same* semantic item. A tier below 0.90 indicates a missing Kannada synonym in `layer.yaml`, which is an edit to a data file rather than a model problem.

## Refusal

- Over-refusal rate: **0.0%** (ceiling 8%) — answerable questions wrongly declined.

Refusals by cause:

| Cause | Count |
|---|---:|
| `UNRESOLVED_METRIC` | 24 |
| `PERSON_LEVEL_SCORING_REQUEST` | 16 |
| `OUT_OF_JURISDICTION` | 10 |

## Latency

- p50 **9.6 ms**
- p95 **81.8 ms**

## Confidence calibration

A system claiming 0.9 confidence at 60% accuracy is worse than useless.

| Confidence bucket | n | Observed accuracy |
|---|---:|---:|
| 0.4 | 2 | 100.0% |
| 0.5 | 13 | 100.0% |
| 0.6 | 8 | 100.0% |
| 0.7 | 4 | 100.0% |
| 0.8 | 11 | 100.0% |
| 0.9 | 142 | 100.0% |

## Bias audit

YELDA surfaces cases on statutory deadline proximity and absent mandated artefacts. Both are properties of the case file, not of a neighbourhood, so the reported-crime feedback loop has no channel through which to operate.

| District | Registered | Surfaced | Surfacing ratio | Deviation | Vacancy % | Flag |
|---|---:|---:|---:|---:|---:|:---:|
| Ballari | 421 | 334 | 0.793 | 1.01× | 34.2 |  |
| Belagavi | 395 | 296 | 0.749 | 0.95× | 29.1 |  |
| Bengaluru City | 6,681 | 5,247 | 0.785 | 1.0× | 27.7 |  |
| Dakshina Kannada | 450 | 345 | 0.767 | 0.98× | 25.0 |  |
| Dharwad | 434 | 356 | 0.820 | 1.05× | 25.3 |  |
| Kalaburagi | 409 | 321 | 0.785 | 1.0× | 34.1 |  |
| Mysuru | 391 | 311 | 0.795 | 1.01× | 24.5 |  |
| Tumakuru | 410 | 319 | 0.778 | 0.99× | 24.7 |  |
| Vijayapura | 409 | 317 | 0.775 | 0.99× | 33.8 |  |

Median surfacing ratio **0.785**. Flagged for review: none.

**Residual risk.** Under-resourced stations file worse paperwork and will therefore surface more evidence gaps. If that is read as 'this station is bad' rather than 'this station needs support', the bias is recreated in a new register. Station vacancy rate is shown in the same view as every gap figure for exactly this reason.
