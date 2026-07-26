"use client";

/**
 * ScalarAnswer — the most important component in the product.
 *
 * A single number, at the largest type size anywhere in YELDA. Nothing else on
 * any screen may exceed it, because the hierarchy of the entire system points
 * at the answer.
 *
 * Renders exactly five things and refuses to render a sixth:
 *
 *   1. the number            40px JetBrains Mono, tabular-nums
 *   2. what it measures      docket treatment
 *   3. the denominator       docket treatment, when the metric is a rate
 *   4. the interval          hairline bracket, when uncertainty is quantified
 *   5. one brass affordance  opens provenance
 *
 * THE NUMBER DOES NOT COUNT UP. Counting animations are a consumer-app tell and
 * they make a police figure read like a game score. The value appears at its
 * final state on a 220ms rise, once.
 *
 * The interval is rendered as a bracket rather than "±" because the propagated
 * interval is ASYMMETRIC — a population underestimate inflates a rate, so the
 * bounds cross when inverted. A "±" would be a lie about the arithmetic.
 */

import type { AnswerObject } from "@/lib/api";
import { Docket } from "../primitives";
import { VerificationGlyph } from "./shared";

export function ScalarAnswer({
  answer, kannada, onProvenance, verification,
}: {
  answer: AnswerObject;
  kannada?: boolean;
  onProvenance: () => void;
  verification?: "verified" | "disputed" | null;
}) {
  const v = answer.value!;
  const raw = v.data;
  const isPercent = v.unit === "percent";

  // Formatted, never animated. Tabular figures so the width cannot shift.
  const display =
    raw === null || raw === undefined
      ? "—"
      : typeof raw === "number"
        ? raw.toLocaleString("en-IN", {
            maximumFractionDigits: isPercent ? 2 : 0,
          })
        : String(raw);

  const label = kannada ? v.label_kn : v.label;

  return (
    <section
      className="answer-rise"
      style={{ display: "grid", gap: "var(--space-4)", maxWidth: "62ch" }}
      aria-label={`${label}: ${display}`}
    >
      {/* --- the number ------------------------------------------------ */}
      <div style={{ display: "flex", alignItems: "flex-start", gap: "var(--space-3)" }}>
        <span
          className="mono"
          style={{
            fontSize: "var(--text-40)",
            lineHeight: 1,
            letterSpacing: "-0.015em",
            color: "var(--text-primary)",
          }}
        >
          {display}
          {isPercent && (
            <span style={{ fontSize: "var(--text-20)", marginLeft: 2 }}>%</span>
          )}
        </span>
        <VerificationGlyph state={verification} />
      </div>

      {/* --- what it measures, and over what ---------------------------- */}
      <div style={{ display: "grid", gap: 6 }}>
        <Docket bright>{label}</Docket>
        {v.unit && v.unit !== "count" && !isPercent && (
          <Docket plain>per {v.unit.replace("per_", "")}</Docket>
        )}
      </div>

      {/* --- the interval, when uncertainty is quantified ---------------- */}
      <Interval answer={answer} />

      {/* --- one affordance --------------------------------------------- */}
      <div
        className="hairline-t"
        style={{ paddingTop: "var(--space-3)", display: "flex",
                 alignItems: "center", justifyContent: "space-between",
                 gap: "var(--space-4)", flexWrap: "wrap" }}
      >
        <button
          className="btn"
          onClick={onProvenance}
          style={{ color: "var(--accent)", borderColor: "var(--accent)" }}
        >
          Provenance
        </button>
        <Docket plain>{answer.provenance.data_source}</Docket>
      </div>

      <p
        className="dim"
        style={{ fontSize: "var(--text-11)", margin: 0, lineHeight: 1.5 }}
      >
        {answer.caveat}
      </p>
    </section>
  );
}

/**
 * The confidence interval as a hairline bracket.
 *
 * Only rendered when the payload actually carries one. A bracket around a
 * figure with no computed interval would imply a precision that was never
 * calculated, which is worse than showing nothing.
 */
function Interval({ answer }: { answer: AnswerObject }) {
  const v = answer.value as unknown as {
    rate_low?: number | null;
    rate_high?: number | null;
  };
  if (v?.rate_low == null || v?.rate_high == null) return null;

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
      <span
        aria-hidden="true"
        style={{
          display: "inline-block", width: 1, height: 12,
          background: "var(--rule-strong)",
        }}
      />
      <span className="mono dim" style={{ fontSize: "var(--text-12)" }}>
        {v.rate_low.toLocaleString("en-IN")} – {v.rate_high.toLocaleString("en-IN")}
      </span>
      <span
        aria-hidden="true"
        style={{
          display: "inline-block", width: 1, height: 12,
          background: "var(--rule-strong)",
        }}
      />
      <Docket plain>95% interval</Docket>
    </div>
  );
}
