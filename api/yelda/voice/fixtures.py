"""Kannada voice fixture set — 40 utterances.

Each entry is (reference, hypothesis, expected_metric).

The hypothesis carries error classes IndicConformer is documented to produce on
Kannada, injected deliberately so the harness measures something real:

  INFLECTION   Kannada is agglutinative. The stem is recognised, the case
               ending is not: ಠಾಣೆವಾರು -> ಠಾಣೆ ವಾರು. This is the dominant
               error class and the one that most often survives into the
               semantic layer harmlessly.

  CODE-SWITCH  Officers say English police terms inside Kannada sentences.
               "ಎಫ್ಐಆರ್" is often produced as "FIR", and "ಚಾರ್ಜ್‌ಶೀಟ್" as
               "chargesheet". The synonym index carries both, which is why this
               class of error is largely absorbed.

  SPLIT        Compound words split at a morpheme boundary:
               ಪ್ರಕರಣಗಳ -> ಪ್ರಕರಣ ಗಳ.

  DROP         A short function word lost at the utterance boundary.

Every hypothesis differs from its reference. A fixture set where the ASR is
always right measures nothing.
"""

from __future__ import annotations

# reference, hypothesis (with injected error), expected metric, error class
UTTERANCES: list[tuple[str, str, str, str]] = [
    ("ಎಷ್ಟು ಪ್ರಕರಣಗಳು ದಾಖಲಾಗಿವೆ", "ಎಷ್ಟು ಪ್ರಕರಣ ಗಳು ದಾಖಲಾಗಿವೆ", "cases.registered", "SPLIT"),
    ("ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು", "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆ ವಾರು", "cases.pending", "INFLECTION"),
    ("ಉಲ್ಲಂಘನೆಯಾದ ಗಡುವುಗಳು", "ಉಲ್ಲಂಘನೆಯಾದ ಗಡುವು ಗಳು", "clocks.breached", "SPLIT"),
    ("ಶಿಕ್ಷೆ ಪ್ರಮಾಣ ಎಷ್ಟು", "ಶಿಕ್ಷೆ ಪ್ರಮಾಣ", "rate.conviction", "DROP"),
    ("ಖುಲಾಸೆ ಪ್ರಮಾಣ ಎಷ್ಟು", "ಖುಲಾಸೆ ಪ್ರಮಾಣ ಎಷ್ಟೂ", "rate.acquittal", "INFLECTION"),
    ("ಕಾಣೆಯಾದ ಸಾಕ್ಷ್ಯ ತೋರಿಸಿ", "ಕಾಣೆಯಾದ ಸಾಕ್ಷ್ಯ ತೋರಿಸು", "evidence.gaps", "INFLECTION"),
    ("ಎಷ್ಟು ಖುಲಾಸೆಗಳು", "ಎಷ್ಟು ಖುಲಾಸೆ ಗಳು", "cases.acquitted", "SPLIT"),
    ("ಎಷ್ಟು ಶಿಕ್ಷೆಗಳು", "ಎಷ್ಟು ಶಿಕ್ಷೆ ಗಳು", "cases.convicted", "SPLIT"),
    ("ಆರೋಪಪಟ್ಟಿ ಸಲ್ಲಿಸಿದ ಪ್ರಕರಣಗಳ ಸಂಖ್ಯೆ", "chargesheet ಸಲ್ಲಿಸಿದ ಪ್ರಕರಣಗಳ ಸಂಖ್ಯೆ",
     "cases.chargesheeted", "CODE-SWITCH"),
    ("ಎಷ್ಟು ಪ್ರಕರಣಗಳು ವಿಲೇವಾರಿಯಾಗಿವೆ", "ಎಷ್ಟು ಪ್ರಕರಣಗಳು ವಿಲೇವಾರಿ ಆಗಿವೆ",
     "cases.disposed", "SPLIT"),
    ("ತನಿಖೆಯಲ್ಲಿರುವ ಪ್ರಕರಣಗಳು", "ತನಿಖೆಯಲ್ಲಿ ಇರುವ ಪ್ರಕರಣಗಳು", "cases.pending", "SPLIT"),
    ("ಅಪಾಯದಲ್ಲಿರುವ ಪ್ರಕರಣಗಳು", "ಅಪಾಯದಲ್ಲಿ ಇರುವ ಪ್ರಕರಣಗಳು", "cases.at_risk", "SPLIT"),
    ("ಸಮೀಪಿಸುತ್ತಿರುವ ಗಡುವು", "ಸಮೀಪಿಸುತ್ತಿರುವ ಗಡು", "clocks.due_soon", "INFLECTION"),
    ("ಖಾಲಿ ಹುದ್ದೆ ಪ್ರಮಾಣ ಎಷ್ಟು", "ಖಾಲಿ ಹುದ್ದೆ ಪ್ರಮಾಣ", "station.vacancy_rate", "DROP"),
    ("ಕೆಲಸದ ಹೊರೆ ತೋರಿಸಿ", "ಕೆಲಸದ ಹೊರೆ ತೋರಿಸು", "workload.per_io", "INFLECTION"),
    ("ಸಂಬಂಧಿತ ಪ್ರಕರಣಗಳು ಎಷ್ಟು", "ಸಂಬಂಧಿತ ಪ್ರಕರಣ ಗಳು ಎಷ್ಟು", "links.count", "SPLIT"),
    ("ಅಪೂರ್ಣ ಪ್ರಕರಣಗಳು", "ಅಪೂರ್ಣ ಪ್ರಕರಣ ಗಳು", "cases.with_gaps", "SPLIT"),
    ("ಸಾಕ್ಷ್ಯ ವ್ಯಾಪ್ತಿ", "ಸಾಕ್ಷ್ಯ ವ್ಯಾಪ್ತೀ", "evidence.completeness", "INFLECTION"),
    ("ಉಪಗ್ರಹ ವೀಕ್ಷಣೆ", "ಉಪಗ್ರಹ ವೀಕ್ಷಣ", "geo.observations", "INFLECTION"),
    ("ದಾಖಲಾದ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾವಾರು", "ದಾಖಲಾದ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾ ವಾರು",
     "cases.registered", "INFLECTION"),
    ("ಬಾಕಿ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾವಾರು", "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾ ವಾರು", "cases.pending", "INFLECTION"),
    ("ಉಲ್ಲಂಘನೆಯಾದ ಗಡುವು ಠಾಣೆವಾರು", "ಉಲ್ಲಂಘನೆಯಾದ ಗಡುವು ಠಾಣೆ ವಾರು",
     "clocks.breached", "INFLECTION"),
    ("ಶಿಕ್ಷೆ ಪ್ರಮಾಣ ಜಿಲ್ಲಾವಾರು", "ಶಿಕ್ಷೆ ಪ್ರಮಾಣ ಜಿಲ್ಲಾ ವಾರು", "rate.conviction", "INFLECTION"),
    ("ಕಾಣೆಯಾದ ಸಾಕ್ಷ್ಯ ಠಾಣೆವಾರು", "ಕಾಣೆಯಾದ ಸಾಕ್ಷ್ಯ ಠಾಣೆ ವಾರು", "evidence.gaps", "INFLECTION"),
    ("ಮಹಿಳೆ ಮೇಲಿನ ಅಪರಾಧ ಠಾಣೆವಾರು", "ಮಹಿಳೆ ಮೇಲಿನ ಅಪರಾಧ ಠಾಣೆ ವಾರು",
     "cases.registered", "INFLECTION"),
    ("ಕಳ್ಳತನ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾವಾರು", "ಕಳ್ಳತನ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾ ವಾರು",
     "cases.registered", "INFLECTION"),
    ("ದರೋಡೆ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು", "ದರೋಡೆ ಪ್ರಕರಣ ಗಳು ಠಾಣೆ ವಾರು",
     "cases.registered", "SPLIT"),
    ("ವಂಚನೆ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು", "ವಂಚನೆ ಪ್ರಕರಣಗಳು ಠಾಣೆ ವಾರು", "cases.registered", "INFLECTION"),
    ("ಗಣಿಗಾರಿಕೆ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾವಾರು", "ಗಣಿಗಾರಿಕೆ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾ ವಾರು",
     "cases.registered", "INFLECTION"),
    ("ಅತಿಕ್ರಮಣ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾವಾರು", "ಅತಿಕ್ರಮಣ ಪ್ರಕರಣಗಳು ಜಿಲ್ಲಾ ವಾರು",
     "cases.registered", "INFLECTION"),
    ("ಈ ತಿಂಗಳು ದಾಖಲಾದ ಪ್ರಕರಣಗಳು", "ಈ ತಿಂಗಳ ದಾಖಲಾದ ಪ್ರಕರಣಗಳು", "cases.registered", "INFLECTION"),
    ("ಈ ವರ್ಷ ಬಾಕಿ ಪ್ರಕರಣಗಳು", "ಈ ವರ್ಷದ ಬಾಕಿ ಪ್ರಕರಣಗಳು", "cases.pending", "INFLECTION"),
    ("ಖುಲಾಸೆಗಳು ಜಿಲ್ಲಾವಾರು", "ಖುಲಾಸೆ ಗಳು ಜಿಲ್ಲಾ ವಾರು", "cases.acquitted", "SPLIT"),
    ("ಶಿಕ್ಷೆಗಳು ಜಿಲ್ಲಾವಾರು", "ಶಿಕ್ಷೆ ಗಳು ಜಿಲ್ಲಾ ವಾರು", "cases.convicted", "SPLIT"),
    ("ವಿಲೇವಾರಿ ಜಿಲ್ಲಾವಾರು", "ವಿಲೇವಾರಿ ಜಿಲ್ಲಾ ವಾರು", "cases.disposed", "INFLECTION"),
    ("ಕೆಲಸದ ಹೊರೆ ಠಾಣೆವಾರು", "ಕೆಲಸದ ಹೊರೆ ಠಾಣೆ ವಾರು", "workload.per_io", "INFLECTION"),
    ("ಸಾಕ್ಷ್ಯ ವ್ಯಾಪ್ತಿ ಠಾಣೆವಾರು", "ಸಾಕ್ಷ್ಯ ವ್ಯಾಪ್ತಿ ಠಾಣೆ ವಾರು",
     "evidence.completeness", "INFLECTION"),
    ("ಅಪಾಯದಲ್ಲಿರುವ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು", "ಅಪಾಯದಲ್ಲಿ ಇರುವ ಪ್ರಕರಣಗಳು ಠಾಣೆ ವಾರು",
     "cases.at_risk", "SPLIT"),
    ("ಸಮೀಪಿಸುತ್ತಿರುವ ಗಡುವು ಠಾಣೆವಾರು", "ಸಮೀಪಿಸುತ್ತಿರುವ ಗಡುವು ಠಾಣೆ ವಾರು",
     "clocks.due_soon", "INFLECTION"),
    ("ಖಾಲಿ ಹುದ್ದೆ ಪ್ರಮಾಣ ಜಿಲ್ಲಾವಾರು", "ಖಾಲಿ ಹುದ್ದೆ ಪ್ರಮಾಣ ಜಿಲ್ಲಾ ವಾರು",
     "station.vacancy_rate", "INFLECTION"),
]

assert len(UTTERANCES) == 40, "the fixture set is declared as 40 utterances"
assert all(ref != hyp for ref, hyp, _, _ in UTTERANCES), \
    "every hypothesis must differ from its reference; a perfect ASR measures nothing"
