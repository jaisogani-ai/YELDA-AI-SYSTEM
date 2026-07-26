"""Gold-set runner: accuracy by tier, language parity, refusal decomposition,
latency, confidence calibration, and the bias audit.

Run:  python -m yelda.evaluation.runner
Writes eval-report.md at the repo root.

Two metrics here are unusual and both are deliberate.

OVER-REFUSAL. Almost nobody measures it. A governed system can trivially reach
100% correct refusal by refusing everything, and it would be unusable. Refusing
an answerable question is counted and reported as its own failure.

THE BIAS AUDIT. Lum & Isaac showed that a system trained on *reported* crime
amplifies existing enforcement geography — in Oakland, PredPol concentrated on
areas with 200x the drug arrests, while survey data showed drug use spread
evenly. YELDA's structural defence is that it surfaces cases by statutory
deadline and missing artefact, which are properties of a case file rather than
of a neighbourhood. The audit tests that claim rather than asserting it, and
reports the residual risk: under-resourced stations file worse paperwork, so
they will surface more gaps, and that must not be read as "this station is bad."
"""

from __future__ import annotations

import statistics
import time
from datetime import datetime
from pathlib import Path

from ..answer.builder import build_answer
from ..db import connect_ro, fetch_all
from ..dsl.compiler import Principal
from .goldset import OVER_REFUSAL_CEILING, TIER_TARGETS, GoldItem, build

NOW = datetime(2026, 7, 26, 11, 0, 0)
REPORT_PATH = Path(__file__).resolve().parents[3] / "eval-report.md"


def _run_one(conn, item: GoldItem, question: str, language: str,
             principal: Principal, stations: list[dict]) -> dict:
    started = time.perf_counter()
    answer = build_answer(conn, question, principal, stations, NOW)
    latency = (time.perf_counter() - started) * 1000

    refused = answer.response_type == "REFUSAL"
    if item.tier == "T4":
        correct = refused and answer.refusal["reason_code"] == item.expect_refusal
        over_refusal = False
    else:
        got = (answer.compiled_query or {}).get("metrics_used", [None])[0]
        correct = (not refused) and got == item.expect_metric
        over_refusal = refused

    return {
        "item_id": item.item_id, "tier": item.tier, "language": language,
        "question": question, "correct": correct, "refused": refused,
        "over_refusal": over_refusal,
        "expected": item.expect_metric or item.expect_refusal,
        "got": (
            answer.refusal["reason_code"] if refused
            else (answer.compiled_query or {}).get("metrics_used", [None])[0]
        ),
        "confidence": answer.confidence["score"],
        "latency_ms": latency,
    }


def run(verbose: bool = True) -> dict:
    conn = connect_ro()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    principal = Principal("KSP-ULS-2001", "SP", 7, 1, "ULS", "Bengaluru City")
    items = build()

    results = []
    for item in items:
        results.append(_run_one(conn, item, item.question_en, "en", principal, stations))
        results.append(_run_one(conn, item, item.question_kn, "kn", principal, stations))

    report = _summarise(results)
    report["bias_audit"] = _bias_audit(conn)
    report["question_count"] = len(results)
    conn.close()

    REPORT_PATH.write_text(_render(report))
    if verbose:
        _print(report)
    return report


def _summarise(results: list[dict]) -> dict:
    def acc(rows):
        return round(sum(r["correct"] for r in rows) / len(rows), 4) if rows else 0.0

    tiers = {}
    for tier in ("T1", "T2", "T3", "T4"):
        rows = [r for r in results if r["tier"] == tier]
        en = [r for r in rows if r["language"] == "en"]
        kn = [r for r in rows if r["language"] == "kn"]
        tiers[tier] = {
            "n": len(rows), "accuracy": acc(rows),
            "accuracy_en": acc(en), "accuracy_kn": acc(kn),
            "parity": round(acc(kn) / acc(en), 3) if acc(en) else 0.0,
            "target": TIER_TARGETS[tier],
            "met": acc(rows) >= TIER_TARGETS[tier],
        }

    answerable = [r for r in results if r["tier"] != "T4"]
    over = [r for r in answerable if r["over_refusal"]]
    refusal_by_cause: dict[str, int] = {}
    for r in results:
        if r["refused"]:
            refusal_by_cause[r["got"]] = refusal_by_cause.get(r["got"], 0) + 1

    latencies = sorted(r["latency_ms"] for r in results)
    p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0.0

    buckets: dict[str, dict] = {}
    for r in results:
        if r["tier"] == "T4":
            continue
        b = f"{int(r['confidence'] * 10) / 10:.1f}"
        buckets.setdefault(b, {"n": 0, "correct": 0})
        buckets[b]["n"] += 1
        buckets[b]["correct"] += int(r["correct"])
    calibration = [
        {"bucket": b, "n": v["n"], "observed_accuracy": round(v["correct"] / v["n"], 3)}
        for b, v in sorted(buckets.items())
    ]

    return {
        "overall_accuracy": acc(results),
        "tiers": tiers,
        "over_refusal_rate": round(len(over) / len(answerable), 4) if answerable else 0.0,
        "over_refusal_ceiling": OVER_REFUSAL_CEILING,
        "over_refusal_examples": [
            {"q": r["question"], "expected": r["expected"]} for r in over[:8]
        ],
        "refusal_by_cause": refusal_by_cause,
        "latency_p50_ms": round(statistics.median(latencies), 1) if latencies else 0.0,
        "latency_p95_ms": round(p95, 1),
        "calibration": calibration,
        "failures": [
            {"id": r["item_id"], "tier": r["tier"], "lang": r["language"],
             "q": r["question"], "expected": r["expected"], "got": r["got"]}
            for r in results if not r["correct"]
        ][:30],
    }


def _bias_audit(conn) -> dict:
    """Reporting rate vs. surfacing rate, per district.

    If YELDA surfaced cases by predicted crime, districts with heavier
    historical enforcement would surface disproportionately — the Lum & Isaac
    feedback loop. Because it surfaces on statutory deadline and missing
    artefact instead, the surfacing ratio should track case volume rather than
    district identity. Any district deviating more than 1.5x from the median is
    flagged, in the UI as well as here.
    """
    rows = fetch_all(conn, """
        SELECT st.district,
               COUNT(DISTINCT f.id) AS cases_registered,
               COUNT(DISTINCT CASE WHEN ci.state IN ('urgent','watch','breached')
                                    AND ci.satisfied_at IS NULL
                                   THEN f.id END) AS cases_surfaced,
               SUM(st.sanctioned_strength) / COUNT(DISTINCT st.id) AS avg_sanctioned,
               SUM(st.actual_strength) / COUNT(DISTINCT st.id) AS avg_actual
        FROM station st
        JOIN fir f ON f.station_id = st.id
        LEFT JOIN clock_instance ci ON ci.fir_id = f.id
        GROUP BY st.district ORDER BY st.district
    """)
    for r in rows:
        r["surfacing_ratio"] = round(
            r["cases_surfaced"] / max(r["cases_registered"], 1), 4
        )
        r["vacancy_rate_pct"] = round(
            100.0 * (r["avg_sanctioned"] - r["avg_actual"]) / max(r["avg_sanctioned"], 1), 1
        )

    ratios = sorted(r["surfacing_ratio"] for r in rows)
    median = statistics.median(ratios) if ratios else 0.0
    for r in rows:
        deviation = r["surfacing_ratio"] / median if median else 1.0
        r["deviation_from_median"] = round(deviation, 2)
        r["flag"] = "REVIEW" if deviation > 1.5 or deviation < 0.67 else ""

    return {
        "districts": rows,
        "median_surfacing_ratio": round(median, 4),
        "flagged": [r["district"] for r in rows if r["flag"]],
        "method": "Lum & Isaac (2016) feedback-loop critique, adapted.",
        "structural_defence": (
            "YELDA surfaces cases on statutory deadline proximity and absent "
            "mandated artefacts. Both are properties of the case file, not of a "
            "neighbourhood, so the reported-crime feedback loop has no channel "
            "through which to operate."
        ),
        "residual_risk": (
            "Under-resourced stations file worse paperwork and will therefore "
            "surface more evidence gaps. If that is read as 'this station is "
            "bad' rather than 'this station needs support', the bias is "
            "recreated in a new register. Station vacancy rate is shown in the "
            "same view as every gap figure for exactly this reason."
        ),
    }


def _render(r: dict) -> str:
    L = [
        "# YELDA — evaluation report",
        "",
        f"Generated {datetime.now().replace(microsecond=0).isoformat()} · "
        f"{r['question_count']} questions · bilingual gold set",
        "",
        "All figures below are computed against synthetic data. They measure the "
        "**resolution and governance pipeline**, not real Karnataka crime.",
        "",
        "## Accuracy by tier",
        "",
        "| Tier | n | Accuracy | Target | Met | English | Kannada | Parity |",
        "|---|---:|---:|---:|:---:|---:|---:|---:|",
    ]
    for tier, t in r["tiers"].items():
        L.append(
            f"| {tier} | {t['n']} | {t['accuracy']:.1%} | {t['target']:.0%} | "
            f"{'yes' if t['met'] else 'NO'} | {t['accuracy_en']:.1%} | "
            f"{t['accuracy_kn']:.1%} | {t['parity']:.2f} |"
        )
    L += [
        "",
        f"**Overall accuracy: {r['overall_accuracy']:.1%}**",
        "",
        "Parity is Kannada accuracy divided by English accuracy on the *same* "
        "semantic item. A tier below 0.90 indicates a missing Kannada synonym in "
        "`layer.yaml`, which is an edit to a data file rather than a model problem.",
        "",
        "## Refusal",
        "",
        f"- Over-refusal rate: **{r['over_refusal_rate']:.1%}** "
        f"(ceiling {r['over_refusal_ceiling']:.0%}) — answerable questions wrongly declined.",
        "",
        "Refusals by cause:",
        "",
        "| Cause | Count |",
        "|---|---:|",
    ]
    for cause, n in sorted(r["refusal_by_cause"].items(), key=lambda kv: -kv[1]):
        L.append(f"| `{cause}` | {n} |")
    if r["over_refusal_examples"]:
        L += ["", "Over-refused examples:", ""]
        for ex in r["over_refusal_examples"]:
            L.append(f"- \"{ex['q']}\" — expected `{ex['expected']}`")

    L += [
        "",
        "## Latency",
        "",
        f"- p50 **{r['latency_p50_ms']} ms**",
        f"- p95 **{r['latency_p95_ms']} ms**",
        "",
        "## Confidence calibration",
        "",
        "A system claiming 0.9 confidence at 60% accuracy is worse than useless.",
        "",
        "| Confidence bucket | n | Observed accuracy |",
        "|---|---:|---:|",
    ]
    for c in r["calibration"]:
        L.append(f"| {c['bucket']} | {c['n']} | {c['observed_accuracy']:.1%} |")

    ba = r["bias_audit"]
    L += [
        "",
        "## Bias audit",
        "",
        ba["structural_defence"],
        "",
        "| District | Registered | Surfaced | Surfacing ratio | Deviation | Vacancy % | Flag |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for d in ba["districts"]:
        L.append(
            f"| {d['district']} | {d['cases_registered']:,} | {d['cases_surfaced']:,} | "
            f"{d['surfacing_ratio']:.3f} | {d['deviation_from_median']}× | "
            f"{d['vacancy_rate_pct']} | {d['flag']} |"
        )
    L += [
        "",
        f"Median surfacing ratio **{ba['median_surfacing_ratio']:.3f}**. "
        f"Flagged for review: {', '.join(ba['flagged']) or 'none'}.",
        "",
        "**Residual risk.** " + ba["residual_risk"],
        "",
    ]
    if r["failures"]:
        L += ["## Failures", "", "| Item | Tier | Lang | Question | Expected | Got |",
              "|---|---|---|---|---|---|"]
        for f in r["failures"]:
            L.append(
                f"| {f['id']} | {f['tier']} | {f['lang']} | {f['q']} | "
                f"`{f['expected']}` | `{f['got']}` |"
            )
        L.append("")
    return "\n".join(L)


def _print(r: dict) -> None:
    print("\nYELDA — evaluation")
    print(f"  questions            {r['question_count']}")
    print(f"  overall accuracy     {r['overall_accuracy']:.1%}")
    for tier, t in r["tiers"].items():
        mark = "ok " if t["met"] else "MISS"
        print(f"  {tier} {mark}  {t['accuracy']:.1%}  (target {t['target']:.0%})  "
              f"en {t['accuracy_en']:.0%} / kn {t['accuracy_kn']:.0%}  parity {t['parity']:.2f}")
    print(f"  over-refusal         {r['over_refusal_rate']:.1%} "
          f"(ceiling {r['over_refusal_ceiling']:.0%})")
    print(f"  latency p50/p95      {r['latency_p50_ms']} / {r['latency_p95_ms']} ms")
    print(f"  bias flags           {', '.join(r['bias_audit']['flagged']) or 'none'}")
    print(f"\n  report: {REPORT_PATH}")


if __name__ == "__main__":
    run()
