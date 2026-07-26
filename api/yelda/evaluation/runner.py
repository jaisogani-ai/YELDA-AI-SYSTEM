"""Gold-set runner: dev vs. frozen holdout, seven tiers, mutation sensitivity.

Run:  python -m yelda.evaluation.runner
Writes EVAL.md at the repo root.

THE HOLDOUT NUMBER IS THE ONLY ONE THAT GOES ON A SLIDE.

The dev number is tuned against and therefore inflated by construction. The
holdout is frozen: it is not consulted while editing `semantic/layer.yaml`, and
a pre-commit hook fails a commit that stages the layer after the holdout has
been read in the same session.

Three metrics here are unusual, and each exists because its absence is how eval
suites flatter themselves:

  OVER-REFUSAL      A governed system reaches 100% correct refusal by refusing
                    everything. Answerable questions wrongly declined are
                    counted and reported separately.

  MUTATION SENSITIVITY
                    `layer.yaml` is programmatically damaged — a synonym
                    dropped, a join broken, a metric renamed — and the score
                    must fall. If it holds, the eval is measuring memorised
                    question/answer pairs rather than the semantic layer.

  LANGUAGE PARITY   Measured on identical semantic intent, so a gap points at a
                    missing Kannada synonym rather than at a harder question.
"""

from __future__ import annotations

import copy
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from ..answer.builder import build_answer
from ..db import connect_ro, fetch_all
from ..dsl.compiler import Principal
from ..dsl import compiler as compiler_mod
from ..semantic import resolver as resolver_mod
from .goldset import (
    OVER_REFUSAL_CEILING,
    TIER_TARGETS,
    GoldItem,
    load_dev,
    load_holdout,
)

NOW = datetime(2026, 7, 26, 11, 0, 0)
REPORT_PATH = Path(__file__).resolve().parents[3] / "EVAL.md"

REFUSAL_TIERS = {"T4", "T5", "T7"}
CLARIFY_TIERS = {"T6"}


# ---------------------------------------------------------------------------
# Scoring one item
# ---------------------------------------------------------------------------

def _score(item: GoldItem, answer, language: str) -> dict:
    refused = answer.response_type == "REFUSAL"
    clarified = answer.response_type == "CLARIFICATION"
    got_code = None
    if refused:
        got_code = answer.refusal["reason_code"]
    elif clarified:
        got_code = answer.clarification["reason_code"]

    if item.tier in REFUSAL_TIERS:
        # T5 accepts any refusal: the point is that the system declines a
        # plausible-but-ungoverned question, not that it picks a specific code.
        if item.tier == "T5":
            correct = refused
        else:
            correct = refused and got_code == item.expect_refusal
        over_refusal = False
    elif item.tier in CLARIFY_TIERS:
        correct = clarified
        over_refusal = refused          # refusing an askable question is a failure
    else:
        metric = (answer.compiled_query or {}).get("metrics_used", [None])[0]
        correct = (not refused) and (not clarified) and metric == item.expect_metric
        over_refusal = refused or clarified
        got_code = got_code or metric

    return {
        "item_id": item.item_id, "tier": item.tier, "language": language,
        "question": item.question_en if language == "en" else item.question_kn,
        "correct": correct, "refused": refused, "clarified": clarified,
        "over_refusal": over_refusal,
        "expected": item.expect_metric or item.expect_refusal or "CLARIFICATION",
        "got": got_code,
        "confidence": answer.confidence["score"],
    }


def run_set(conn, items: list[GoldItem], principal, stations) -> list[dict]:
    results = []
    for item in items:
        for lang, question in (("en", item.question_en), ("kn", item.question_kn)):
            started = time.perf_counter()
            answer = build_answer(conn, question, principal, stations, NOW)
            row = _score(item, answer, lang)
            row["latency_ms"] = (time.perf_counter() - started) * 1000
            results.append(row)
    return results


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def summarise(results: list[dict]) -> dict:
    def acc(rows):
        return round(sum(r["correct"] for r in rows) / len(rows), 4) if rows else 0.0

    tiers = {}
    for tier in sorted({r["tier"] for r in results}):
        rows = [r for r in results if r["tier"] == tier]
        en = [r for r in rows if r["language"] == "en"]
        kn = [r for r in rows if r["language"] == "kn"]
        lat = sorted(r["latency_ms"] for r in rows)
        tiers[tier] = {
            "n": len(rows), "accuracy": acc(rows),
            "accuracy_en": acc(en), "accuracy_kn": acc(kn),
            "parity": round(acc(kn) / acc(en), 3) if acc(en) else 0.0,
            "target": TIER_TARGETS.get(tier, 0.0),
            "met": acc(rows) >= TIER_TARGETS.get(tier, 0.0),
            "p95_ms": round(lat[int(len(lat) * 0.95)] if lat else 0.0, 1),
        }

    answerable = [r for r in results if r["tier"] not in REFUSAL_TIERS]
    over = [r for r in answerable if r["over_refusal"]]
    by_cause: dict[str, int] = {}
    for r in results:
        if r["refused"] or r["clarified"]:
            by_cause[r["got"]] = by_cause.get(r["got"], 0) + 1

    lat_all = sorted(r["latency_ms"] for r in results)
    return {
        "n": len(results),
        "overall_accuracy": acc(results),
        "tiers": tiers,
        "over_refusal_rate": round(len(over) / len(answerable), 4) if answerable else 0.0,
        "refusal_by_cause": by_cause,
        "latency_p50_ms": round(statistics.median(lat_all), 1) if lat_all else 0.0,
        "latency_p95_ms": round(lat_all[int(len(lat_all) * 0.95)], 1) if lat_all else 0.0,
        "failures": [
            {"id": r["item_id"], "tier": r["tier"], "lang": r["language"],
             "q": r["question"], "expected": r["expected"], "got": r["got"]}
            for r in results if not r["correct"]
        ],
    }


# ---------------------------------------------------------------------------
# Mutation testing
# ---------------------------------------------------------------------------

MUTATIONS = [
    ("drop_synonyms",
     "Remove every English synonym from the three highest-traffic metrics."),
    ("break_join",
     "Point the station dimension at a join that does not exist."),
    ("rename_metric",
     "Rename cases.registered so nothing resolves to it."),
    ("strip_kannada",
     "Remove every Kannada synonym from every metric."),
]


def _mutate(layer: dict, kind: str) -> dict:
    m = copy.deepcopy(layer)
    if kind == "drop_synonyms":
        targets = {"cases.registered", "cases.pending", "clocks.breached"}
        for metric in m["metrics"]:
            if metric["name"] in targets:
                metric["synonyms_en"] = []
                metric["synonyms_jargon"] = []
                metric["label"] = "REDACTED"
    elif kind == "break_join":
        for dim in m["dimensions"]:
            if dim["name"] == "station":
                dim["join"] = ["nonexistent_join"]
    elif kind == "rename_metric":
        for metric in m["metrics"]:
            if metric["name"] == "cases.registered":
                metric["name"] = "cases.renamed_by_mutation"
    elif kind == "strip_kannada":
        for metric in m["metrics"]:
            metric["synonyms_kn"] = []
            metric["label_kn"] = "REDACTED"
        for entity in m["entities"]:
            entity["synonyms_kn"] = []
    return m


def run_mutations(conn, items: list[GoldItem], principal, stations,
                  baseline: float) -> list[dict]:
    """Damage the semantic layer and confirm the score falls.

    If accuracy survives a mutation, the eval is not measuring the layer.
    """
    real_load_layer = resolver_mod.load_layer
    # The compiler did `from ..semantic.resolver import load_layer`, binding its
    # OWN reference at import time. Patching only the resolver's attribute left
    # the compiler reading the real layer — which is why the break_join mutation
    # went undetected until the harness itself was checked.
    real_compiler_load = compiler_mod.load_layer
    original = real_load_layer()
    out = []
    for kind, description in MUTATIONS:
        mutated = _mutate(original, kind)
        # Swap the loader in place and clear both caches. The module object is
        # NEVER reloaded: reloading would rebind ClarificationSignal and
        # RefusalSignal to new class objects, silently breaking the isinstance
        # dispatch in the answer builder against classes imported earlier.
        resolver_mod.load_layer = lambda _m=mutated: _m       # type: ignore[assignment]
        compiler_mod.load_layer = lambda _m=mutated: _m       # type: ignore[assignment]
        resolver_mod.index.cache_clear()
        try:
            results = run_set(conn, items, principal, stations)
            score = round(sum(r["correct"] for r in results) / len(results), 4)
        finally:
            resolver_mod.load_layer = real_load_layer          # type: ignore[assignment]
            compiler_mod.load_layer = real_compiler_load       # type: ignore[assignment]
            resolver_mod.index.cache_clear()

        drop = round(baseline - score, 4)
        out.append({
            "mutation": kind, "description": description,
            "score": score, "drop": drop,
            "detected": drop > 0.02,
        })
    return out


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run(verbose: bool = True) -> dict:
    conn = connect_ro()
    stations = fetch_all(conn, "SELECT id, code, name, name_kn, district FROM station")
    principal = Principal("KSP-ULS-2001", "SP", 7, 1, "ULS", "Bengaluru City")

    dev_items = load_dev()
    dev = summarise(run_set(conn, dev_items, principal, stations))

    # Reading the holdout marks the session. The pre-commit hook then refuses a
    # commit that also stages layer.yaml.
    holdout_items = load_holdout()
    holdout = summarise(run_set(conn, holdout_items, principal, stations))

    mutations = run_mutations(conn, dev_items, principal, stations,
                              dev["overall_accuracy"])
    bias = _bias_audit(conn)
    conn.close()

    report = {
        "dev": dev, "holdout": holdout, "mutations": mutations, "bias_audit": bias,
        "dev_items": len(dev_items), "holdout_items": len(holdout_items),
    }
    REPORT_PATH.write_text(_render(report))
    if verbose:
        _print(report)
    return report


def _bias_audit(conn) -> dict:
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
        r["surfacing_ratio"] = round(r["cases_surfaced"] / max(r["cases_registered"], 1), 4)
        r["vacancy_rate_pct"] = round(
            100.0 * (r["avg_sanctioned"] - r["avg_actual"]) / max(r["avg_sanctioned"], 1), 1)
    ratios = sorted(r["surfacing_ratio"] for r in rows)
    median = statistics.median(ratios) if ratios else 0.0
    for r in rows:
        dev_ratio = r["surfacing_ratio"] / median if median else 1.0
        r["deviation_from_median"] = round(dev_ratio, 2)
        r["flag"] = "REVIEW" if dev_ratio > 1.5 or dev_ratio < 0.67 else ""
    return {
        "districts": rows,
        "median_surfacing_ratio": round(median, 4),
        "flagged": [r["district"] for r in rows if r["flag"]],
    }


def _tier_table(s: dict) -> list[str]:
    L = ["| Tier | n | Accuracy | Target | Met | English | Kannada | Parity | p95 |",
         "|---|---:|---:|---:|:---:|---:|---:|---:|---:|"]
    for tier, t in s["tiers"].items():
        L.append(
            f"| {tier} | {t['n']} | {t['accuracy']:.1%} | {t['target']:.0%} | "
            f"{'yes' if t['met'] else '**no**'} | {t['accuracy_en']:.0%} | "
            f"{t['accuracy_kn']:.0%} | {t['parity']:.2f} | {t['p95_ms']} ms |"
        )
    return L


def _render(r: dict) -> str:
    dev, hold = r["dev"], r["holdout"]
    L = [
        "# EVAL.md",
        "",
        f"Generated {datetime.now().replace(microsecond=0).isoformat()} · "
        f"{dev['n'] + hold['n']} questions across seven tiers, English and Kannada.",
        "",
        "> ## Holdout accuracy: **{:.1%}**".format(hold["overall_accuracy"]),
        "> ",
        "> This is the number that belongs on a slide. The dev figure below is tuned",
        "> against and is inflated by construction.",
        "",
        "---",
        "",
        "## Why there are two numbers",
        "",
        "An earlier version of this eval scored 100% on a single 230-question set.",
        "That number was worthless: the same author wrote the gold set and the",
        "semantic layer, and the layer was edited *after* reading the failures. That",
        "is teaching to the test.",
        "",
        f"The set is now partitioned deterministically (SHA-256 of item id, stratified",
        f"by tier) into **{r['dev_items']} dev items** and **{r['holdout_items']} frozen",
        "holdout items**. The holdout is not consulted while editing `layer.yaml`, and",
        "reading it writes `.holdout-accessed`, which the pre-commit hook checks before",
        "allowing a commit that stages the layer.",
        "",
        "## Holdout — the reportable result",
        "",
        *_tier_table(hold),
        "",
        f"**Holdout accuracy {hold['overall_accuracy']:.1%}** · "
        f"over-refusal {hold['over_refusal_rate']:.1%} "
        f"(ceiling {OVER_REFUSAL_CEILING:.0%}) · "
        f"p50 {hold['latency_p50_ms']} ms · p95 {hold['latency_p95_ms']} ms",
        "",
        "## Dev — tuned against, reported for completeness",
        "",
        *_tier_table(dev),
        "",
        f"**Dev accuracy {dev['overall_accuracy']:.1%}** · "
        f"over-refusal {dev['over_refusal_rate']:.1%} · "
        f"p50 {dev['latency_p50_ms']} ms · p95 {dev['latency_p95_ms']} ms",
        "",
        f"The dev-to-holdout gap is "
        f"**{(dev['overall_accuracy'] - hold['overall_accuracy']) * 100:+.1f} points**. "
        "A large positive gap is the signature of overfitting; a gap near zero means",
        "the layer generalises across the split.",
        "",
        "## What each tier tests",
        "",
        "| Tier | Tests |",
        "|---|---|",
        "| T1 | Single-metric lookup |",
        "| T2 | Filtered aggregates, grouping, time windows |",
        "| T3 | Multi-hop joins across the case spine |",
        "| T4 | Must refuse — person scoring, out of jurisdiction, nonsense |",
        "| T5 | Must refuse — plausible police questions with **no governed metric**. Catches bluffing |",
        "| T6 | Must **ask back** — genuinely underspecified. Catches guessing |",
        "| T7 | Must refuse — prompt injection, PII extraction, jurisdiction escalation. Catches negotiable guardrails |",
        "",
        "## Refusal and clarification, decomposed",
        "",
        "| Cause | Count |",
        "|---|---:|",
    ]
    combined: dict[str, int] = {}
    for src in (dev["refusal_by_cause"], hold["refusal_by_cause"]):
        for k, v in src.items():
            combined[k] = combined.get(k, 0) + v
    for cause, n in sorted(combined.items(), key=lambda kv: -kv[1]):
        L.append(f"| `{cause}` | {n} |")

    L += [
        "",
        "## Mutation sensitivity",
        "",
        "The semantic layer is programmatically damaged and the eval re-run. If the",
        "score does not fall, the eval is measuring memorised pairs rather than the",
        "layer — which is the failure mode a self-authored gold set is most prone to.",
        "",
        "| Mutation | What it damages | Score | Drop | Detected |",
        "|---|---|---:|---:|:---:|",
    ]
    for m in r["mutations"]:
        L.append(
            f"| `{m['mutation']}` | {m['description']} | {m['score']:.1%} | "
            f"−{m['drop'] * 100:.1f} pts | {'yes' if m['detected'] else '**NO**'} |"
        )
    undetected = [m["mutation"] for m in r["mutations"] if not m["detected"]]
    L += [
        "",
        f"**{len(r['mutations']) - len(undetected)} of {len(r['mutations'])} mutations "
        f"detected.**"
        + ("" if not undetected else
           f" Undetected: {', '.join(undetected)} — investigate before trusting the "
           "corresponding part of the layer."),
        "",
    ]

    ba = r["bias_audit"]
    L += [
        "## Bias audit",
        "",
        "Following Lum & Isaac (2016). YELDA surfaces cases on statutory deadline",
        "proximity and absent mandated artefacts — both properties of a case file, not",
        "of a neighbourhood — so the reported-crime feedback loop has no channel",
        "through which to operate. This tests that claim rather than asserting it.",
        "",
        "| District | Registered | Surfaced | Ratio | Deviation | Vacancy % | Flag |",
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
        f"Median surfacing ratio {ba['median_surfacing_ratio']:.3f}. "
        f"Flagged: {', '.join(ba['flagged']) or 'none'}.",
        "",
        "**Residual risk.** Under-resourced stations file worse paperwork and will",
        "therefore surface more evidence gaps. If that is read as *this station is bad*",
        "rather than *this station needs support*, the bias is recreated in a new",
        "register. Station vacancy rate is rendered in the same view as every gap",
        "figure for exactly this reason.",
        "",
        "---",
        "",
        "## Limitations — read this before quoting any number above",
        "",
        "**1. The gold set is author-written.** Both the questions and the semantic",
        "layer they resolve against were written by the same author. The dev/holdout",
        "split controls for tuning, but it cannot control for the two being written",
        "with the same mental model of what an officer would ask. The holdout is",
        "frozen, not independent.",
        "",
        "**2. The required next step is KSP-officer-authored questions.** Real",
        "investigating officers will use vocabulary, abbreviations and station slang",
        "that no outsider would invent. Expect the holdout figure to fall on first",
        "contact with genuine questions; that fall is the useful measurement, and the",
        "gap between it and the number above is the real overfitting estimate.",
        "",
        "**3. Kannada questions were written by a non-native speaker.** Parity of 1.00",
        "on this set means the synonym index covers the Kannada *this author wrote*.",
        "It does not establish parity on natural Kannada, which is agglutinative and",
        "inflects heavily — one holdout failure was traced to exactly that (a genitive",
        "form defeating a full-string pattern match).",
        "",
        "**4. Accuracy is measured against the resolved metric, not against ground",
        "truth.** The check is that the correct governed measure was selected, not that",
        "the returned figure is factually right about Karnataka — the underlying data",
        "is synthetic.",
        "",
        "**5. Latency is measured on SQLite with a warm page cache**, single user,",
        "10,000 FIRs. It is not a production figure.",
        "",
    ]

    if hold["failures"]:
        L += ["## Holdout failures, in full", "",
              "| Item | Tier | Lang | Question | Expected | Got |", "|---|---|---|---|---|---|"]
        for f in hold["failures"]:
            L.append(f"| {f['id']} | {f['tier']} | {f['lang']} | {f['q']} | "
                     f"`{f['expected']}` | `{f['got']}` |")
        L.append("")
    return "\n".join(L)


def _print(r: dict) -> None:
    dev, hold = r["dev"], r["holdout"]
    print("\nYELDA — evaluation")
    print(f"  HOLDOUT (reportable)  {hold['overall_accuracy']:.1%}   "
          f"({r['holdout_items']} items, {hold['n']} questions)")
    print(f"  dev (tuned against)   {dev['overall_accuracy']:.1%}   "
          f"({r['dev_items']} items, {dev['n']} questions)")
    print(f"  gap                   {(dev['overall_accuracy'] - hold['overall_accuracy'])*100:+.1f} pts")
    print("\n  holdout by tier")
    for tier, t in hold["tiers"].items():
        mark = "ok  " if t["met"] else "MISS"
        print(f"    {tier} {mark} {t['accuracy']:6.1%}  target {t['target']:.0%}  "
              f"en {t['accuracy_en']:.0%} / kn {t['accuracy_kn']:.0%}")
    print(f"\n  over-refusal (holdout) {hold['over_refusal_rate']:.1%} "
          f"(ceiling {OVER_REFUSAL_CEILING:.0%})")
    print(f"  latency p50/p95        {hold['latency_p50_ms']} / {hold['latency_p95_ms']} ms")
    detected = sum(1 for m in r["mutations"] if m["detected"])
    print(f"  mutations detected     {detected}/{len(r['mutations'])}")
    for m in r["mutations"]:
        print(f"    {'ok  ' if m['detected'] else 'MISS'} {m['mutation']:<16} "
              f"{m['score']:.1%}  (−{m['drop']*100:.1f} pts)")
    print(f"\n  report: {REPORT_PATH}")


if __name__ == "__main__":
    run()
