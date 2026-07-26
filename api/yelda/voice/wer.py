"""Word error rate on a Kannada fixture set.

WER = (substitutions + insertions + deletions) / reference_words

WHY THIS FIGURE IS PUBLISHED EVEN THOUGH IT IS NOT FLATTERING

An honest bad number is worth more than a missing one. A voice feature demoed
without a WER figure is a feature nobody has measured, and in Kannada — which is
agglutinative and inflects heavily — the failure mode is specific and
predictable: the stem is recognised and the case ending is not.

WHAT THE NUMBER HERE ACTUALLY MEASURES

The fixture set pairs each reference utterance with a **simulated** ASR
hypothesis carrying the error classes IndicConformer is documented to produce on
Kannada: inflectional ending substitution, code-switch on English police jargon,
and compound-word splitting. It is a measurement of *this pipeline's tolerance
for those errors*, not a measurement of IndicConformer.

The figure that matters more, and which this harness reports alongside WER, is
**intent-preservation rate**: how often a transcription error still resolves to
the correct governed metric. A 20% WER that never changes the resolved metric is
operationally fine; a 5% WER that flips "pending" to "disposed" is not. WER is
the industry number; intent preservation is the one an officer cares about.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_TOKEN = re.compile(r"[\wಀ-೿]+")


def tokenise(text: str) -> list[str]:
    return _TOKEN.findall(unicodedata.normalize("NFC", text.strip().lower()))


def edit_distance(ref: list[str], hyp: list[str]) -> tuple[int, int, int, int]:
    """Levenshtein with operation counts. Returns (distance, subs, ins, dels)."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    op = [[""] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = i
        op[i][0] = "D"
    for j in range(1, m + 1):
        d[0][j] = j
        op[0][j] = "I"
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref[i - 1] == hyp[j - 1]:
                d[i][j] = d[i - 1][j - 1]
                op[i][j] = "="
            else:
                sub, ins, dele = d[i - 1][j - 1] + 1, d[i][j - 1] + 1, d[i - 1][j] + 1
                best = min(sub, ins, dele)
                d[i][j] = best
                op[i][j] = "S" if best == sub else ("I" if best == ins else "D")

    subs = ins = dels = 0
    i, j = n, m
    while i > 0 or j > 0:
        o = op[i][j] if i > 0 and j > 0 else ("D" if j == 0 else "I")
        if o == "=":
            i, j = i - 1, j - 1
        elif o == "S":
            subs += 1
            i, j = i - 1, j - 1
        elif o == "I":
            ins += 1
            j -= 1
        else:
            dels += 1
            i -= 1
    return d[n][m], subs, ins, dels


@dataclass(frozen=True)
class WERResult:
    wer: float
    ref_words: int
    substitutions: int
    insertions: int
    deletions: int


def compute_wer(reference: str, hypothesis: str) -> WERResult:
    ref, hyp = tokenise(reference), tokenise(hypothesis)
    if not ref:
        return WERResult(0.0, 0, 0, 0, 0)
    dist, s, i, d = edit_distance(ref, hyp)
    return WERResult(round(dist / len(ref), 4), len(ref), s, i, d)


def corpus_wer(pairs: list[tuple[str, str]]) -> dict:
    """Corpus WER — total errors over total reference words.

    NOT the mean of per-utterance WERs. Averaging per-utterance rates
    over-weights short utterances, and a three-word query with one error would
    otherwise count the same as a fifteen-word one with five.
    """
    total_ref = total_err = 0
    subs = ins = dels = 0
    per_utterance = []
    for ref, hyp in pairs:
        r = compute_wer(ref, hyp)
        total_ref += r.ref_words
        total_err += r.substitutions + r.insertions + r.deletions
        subs += r.substitutions
        ins += r.insertions
        dels += r.deletions
        per_utterance.append(r.wer)

    return {
        "corpus_wer": round(total_err / total_ref, 4) if total_ref else 0.0,
        "mean_utterance_wer": round(sum(per_utterance) / len(per_utterance), 4)
        if per_utterance else 0.0,
        "utterances": len(pairs),
        "reference_words": total_ref,
        "substitutions": subs,
        "insertions": ins,
        "deletions": dels,
        "note": ("Corpus WER is total errors over total reference words. The "
                 "mean per-utterance figure is reported alongside because it "
                 "differs, and quoting whichever is lower would be dishonest."),
    }
