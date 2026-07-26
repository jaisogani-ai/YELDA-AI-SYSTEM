"""Voice evaluation: WER plus intent preservation.

Intent preservation is the figure an officer cares about. A 20% WER that never
changes the resolved metric is operationally fine; a 5% WER that flips
"pending" to "disposed" is not.
"""

from __future__ import annotations

from datetime import datetime

from ..semantic.resolver import resolve
from .fixtures import UTTERANCES
from .wer import compute_wer, corpus_wer

NOW = datetime(2026, 7, 26, 11, 0, 0)


def evaluate() -> dict:
    pairs = [(ref, hyp) for ref, hyp, _, _ in UTTERANCES]
    wer = corpus_wer(pairs)

    preserved = ref_ok = 0
    failures = []
    by_class: dict[str, dict] = {}

    for ref, hyp, expected, err_class in UTTERANCES:
        bucket = by_class.setdefault(err_class, {"n": 0, "preserved": 0})
        bucket["n"] += 1

        r_cands, r_sig = resolve(ref, now=NOW)
        h_cands, h_sig = resolve(hyp, now=NOW)
        r_metric = r_cands[0].metric_name if r_cands else None
        h_metric = h_cands[0].metric_name if h_cands else None

        if r_metric == expected:
            ref_ok += 1
        if h_metric == expected:
            preserved += 1
            bucket["preserved"] += 1
        else:
            failures.append({
                "reference": ref, "hypothesis": hyp, "error_class": err_class,
                "expected": expected, "resolved_from_hypothesis": h_metric,
                "resolved_from_reference": r_metric,
            })

    n = len(UTTERANCES)
    # Of the utterances that lost their intent, how many failed SAFE (refused)
    # versus how many resolved to a DIFFERENT governed metric? This is the
    # distinction that matters operationally. A refusal costs the officer a
    # repeat; a silently wrong metric costs them a wrong number they will act
    # on. The two are not interchangeable and must never be reported as one
    # accuracy figure.
    safe = sum(1 for f in failures if f["resolved_from_hypothesis"] is None)
    unsafe = len(failures) - safe

    return {
        "failed_safe_refused": safe,
        "failed_unsafe_wrong_metric": unsafe,
        "unsafe_failure_rate": round(unsafe / n, 4),
        **wer,
        "reference_resolution_accuracy": round(ref_ok / n, 4),
        "intent_preservation_rate": round(preserved / n, 4),
        "by_error_class": {
            k: {**v, "preservation": round(v["preserved"] / v["n"], 3)}
            for k, v in sorted(by_class.items())
        },
        "failures": failures,
        "source": "fixture",
        "model": "simulated — IndicConformer is NOT loaded in this build",
        "honest_note": (
            "The hypotheses are simulated with error classes IndicConformer is "
            "documented to produce on Kannada. This measures THIS PIPELINE'S "
            "TOLERANCE for those errors, not IndicConformer's accuracy. A real "
            "WER requires the model and recorded Karnataka police speech, "
            "neither of which this build has."
        ),
    }


if __name__ == "__main__":
    r = evaluate()
    print("\nYELDA — voice evaluation (Kannada fixture set)")
    print(f"  utterances                    {r['utterances']}")
    print(f"  corpus WER                    {r['corpus_wer']:.1%}")
    print(f"  mean per-utterance WER        {r['mean_utterance_wer']:.1%}")
    print(f"  substitutions/insertions/dels {r['substitutions']}/{r['insertions']}/{r['deletions']}")
    print(f"  reference resolution accuracy {r['reference_resolution_accuracy']:.1%}")
    print(f"  INTENT PRESERVATION           {r['intent_preservation_rate']:.1%}")
    print(f"  failed safe (refused)         {r['failed_safe_refused']}")
    print(f"  failed UNSAFE (wrong metric)  {r['failed_unsafe_wrong_metric']}"
          f"  = {r['unsafe_failure_rate']:.1%}")
    print("\n  by error class")
    for k, v in r["by_error_class"].items():
        print(f"    {k:<12} n={v['n']:<3} preserved {v['preservation']:.0%}")
    if r["failures"]:
        print(f"\n  {len(r['failures'])} utterance(s) lost their intent:")
        for f in r["failures"][:6]:
            print(f"    [{f['error_class']}] expected {f['expected']} "
                  f"-> got {f['resolved_from_hypothesis']}")
            print(f"      ref: {f['reference']}")
            print(f"      hyp: {f['hypothesis']}")
