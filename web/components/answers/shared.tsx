"use client";

/**
 * Shared answer primitives: the verification glyph, the resolution strip, and
 * the remaining registry components.
 *
 * Everything here inherits tokens.css. No new colours, no second design system.
 */

import type { AnswerObject } from "@/lib/api";
import { Docket } from "../primitives";

/* --------------------------------------------------------------------------
 * VERIFICATION GLYPH
 *
 * Settles once beside the answer when VER completes. 200ms, no pulse.
 * Disagreement is the persuasive state: the system visibly downgrading its own
 * confidence is more trustworthy than a system that never does.
 * ----------------------------------------------------------------------- */

export function VerificationGlyph({
  state,
}: { state?: "verified" | "disputed" | null }) {
  if (!state) return null;
  const verified = state === "verified";
  return (
    <span
      className="mono glyph-settle"
      title={verified
        ? "Independently re-derived by a second route; the figures agree."
        : "An independent re-derivation disagrees. Both are shown; neither is chosen."}
      style={{
        fontSize: "var(--text-16)",
        lineHeight: 1,
        marginTop: 6,
        color: verified
          ? "var(--provenance-verified)"
          : "var(--clock-breached)",
      }}
      aria-label={verified ? "Verified" : "Disputed"}
    >
      {verified ? "✓" : "⚠"}
    </span>
  );
}

/* --------------------------------------------------------------------------
 * RESOLUTION STRIP
 *
 * NOT a loading state. It is the system showing its parse, token by token, so
 * the officer can catch a misread before the query runs. If a token is wrong,
 * Escape cancels.
 *
 * This is the only place --accent appears as text, so brass reads as the
 * system's own voice and nothing else competes with it.
 * ----------------------------------------------------------------------- */

export interface ResolvedToken {
  kind: "metric" | "jurisdiction" | "window" | "language";
  label: string;
}

export function ResolutionStrip({ tokens }: { tokens: ResolvedToken[] }) {
  if (!tokens.length) return null;
  return (
    <div
      className="hairline-b"
      style={{
        display: "flex", alignItems: "center", gap: "var(--space-3)",
        flexWrap: "wrap", paddingBottom: "var(--space-3)",
      }}
      aria-live="polite"
    >
      <Docket plain>Understood as</Docket>
      {tokens.map((t, i) => (
        <span
          key={`${t.kind}-${t.label}`}
          className="mono token-in"
          style={{
            fontSize: "var(--text-11)",
            textTransform: "uppercase",
            letterSpacing: "0.08em",
            color: "var(--accent)",
            animationDelay: `${i * 80}ms`,
          }}
        >
          {t.label}
        </span>
      ))}
      <span className="dim" style={{ fontSize: "var(--text-11)", marginLeft: "auto" }}>
        Esc to cancel
      </span>
    </div>
  );
}

/* --------------------------------------------------------------------------
 * LEDGER TABLE — ruled rows, mono, exportable. Never a markdown table.
 * ----------------------------------------------------------------------- */

export function LedgerTable({
  answer, kannada, onProvenance, verification,
}: {
  answer: AnswerObject; kannada?: boolean;
  onProvenance: () => void;
  verification?: "verified" | "disputed" | null;
}) {
  const v = answer.value!;
  const rows = (v.data as Record<string, unknown>[]) ?? [];
  const cols = v.columns ?? [];
  const dimension = cols[0] ?? "group";
  const isPercent = v.unit === "percent";

  if (!rows.length) {
    return (
      <EmptyAnswer heading="No rows match."
                   detail="Widen the window or clear the section filter." />
    );
  }

  const max = Math.max(...rows.map((r) => Number(r.value) || 0), 1);

  return (
    <section className="answer-rise" style={{ display: "grid", gap: "var(--space-3)" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "var(--space-3)" }}>
        <Docket bright>{kannada ? v.label_kn : v.label}</Docket>
        <Docket plain>by {dimension}</Docket>
        <VerificationGlyph state={verification} />
        <span style={{ marginLeft: "auto" }}>
          <Docket plain>{rows.length} rows</Docket>
        </span>
      </div>

      <div className="ledger" style={{ maxHeight: 420, overflowY: "auto" }}>
        {rows.map((r, i) => {
          const val = Number(r.value) || 0;
          return (
            <div
              key={i}
              className="ledger-row"
              style={{ gridTemplateColumns: "1fr 88px 120px" }}
            >
              <span style={{ fontSize: "var(--text-13)", paddingRight: "var(--space-3)",
                             overflow: "hidden", textOverflow: "ellipsis",
                             whiteSpace: "nowrap" }}>
                {String(r[dimension] ?? "—")}
              </span>
              <span className="mono" style={{ textAlign: "right",
                                              fontSize: "var(--text-13)" }}>
                {val.toLocaleString("en-IN",
                  { maximumFractionDigits: isPercent ? 2 : 0 })}
                {isPercent ? "%" : ""}
              </span>
              {/* Magnitude as a hairline rule, not a coloured bar. The data is
                  the brightest thing; the scale is structure. */}
              <span style={{ display: "flex", alignItems: "center",
                             paddingLeft: "var(--space-3)" }}>
                <span
                  aria-hidden="true"
                  style={{
                    height: 2, width: `${Math.max((val / max) * 100, 2)}%`,
                    background: "var(--rule-strong)",
                  }}
                />
              </span>
            </div>
          );
        })}
      </div>

      <AnswerFooter answer={answer} onProvenance={onProvenance} />
    </section>
  );
}

/* --------------------------------------------------------------------------
 * REFUSAL — styled as information, never as an error.
 * ----------------------------------------------------------------------- */

export function Refusal({
  answer, onAsk,
}: { answer: AnswerObject; onAsk: (q: string) => void }) {
  const r = answer.refusal!;
  return (
    <section className="answer-rise well"
             style={{ padding: "var(--space-4)", display: "grid",
                      gap: "var(--space-3)", maxWidth: "68ch" }}>
      <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center" }}>
        <Docket plain>Declined</Docket>
        <Docket plain>{r.reason_code}</Docket>
      </div>
      <p className="muted" style={{ margin: 0, fontSize: "var(--text-13)",
                                    lineHeight: 1.55 }}>
        {r.explanation}
      </p>
      {r.nearest_answerable.length > 0 && (
        <div style={{ display: "grid", gap: "var(--space-2)" }}>
          <Docket plain>Answerable instead</Docket>
          <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
            {r.nearest_answerable.map((q) => (
              <button key={q} className="btn" onClick={() => onAsk(q)}>{q}</button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

/* --------------------------------------------------------------------------
 * CLARIFICATION — selectable chips, each a valid next turn.
 * ----------------------------------------------------------------------- */

export function Clarification({
  answer, onAsk,
}: { answer: AnswerObject; onAsk: (q: string) => void }) {
  const c = answer.clarification!;
  return (
    <section className="answer-rise well"
             style={{ padding: "var(--space-4)", display: "grid",
                      gap: "var(--space-3)", maxWidth: "62ch" }}>
      <Docket plain>Needs one more detail</Docket>
      <p style={{ margin: 0, fontSize: "var(--text-16)", lineHeight: 1.4 }}>
        {c.question}
      </p>
      <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
        {c.options.map((o) => (
          <button key={o} className="btn" onClick={() => onAsk(o)}
                  style={{ borderColor: "var(--rule-strong)" }}>
            {o}
          </button>
        ))}
      </div>
    </section>
  );
}

/* --------------------------------------------------------------------------
 * DISAGREEMENT — two derivations, both shown, neither chosen.
 *
 * The Keystone move. A system that can admit internal disagreement is more
 * trustworthy than one that never does, and this is the most persuasive two
 * seconds in the demo.
 * ----------------------------------------------------------------------- */

export function Disagreement({
  agent, primary, independent, detail,
}: {
  agent: string; primary: string; independent: string; detail: string;
}) {
  return (
    <section className="answer-rise well"
             style={{ padding: "var(--space-4)", display: "grid",
                      gap: "var(--space-4)",
                      borderLeft: "2px solid var(--clock-breached)" }}>
      <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center" }}>
        <span className="mono" data-state="breached"
              style={{ fontSize: "var(--text-14)" }}>⚠</span>
        <Docket bright>Independent re-derivation disagrees</Docket>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr",
                    gap: "var(--space-4)" }}>
        <Derivation label={`${agent} — primary route`} value={primary} />
        <Derivation label="VER — independent route" value={independent} />
      </div>

      <p className="muted" style={{ margin: 0, fontSize: "var(--text-12)",
                                    lineHeight: 1.55 }}>
        {detail}
      </p>
      <p className="dim" style={{ margin: 0, fontSize: "var(--text-11)",
                                  lineHeight: 1.5 }}>
        Neither figure is marked correct. The conflict is surfaced to the officer
        rather than resolved in favour of one agent.
      </p>
    </section>
  );
}

function Derivation({ label, value }: { label: string; value: string }) {
  return (
    <div className="hairline-t" style={{ paddingTop: "var(--space-2)" }}>
      <Docket plain>{label}</Docket>
      <div className="mono" style={{ fontSize: "var(--text-28)", lineHeight: 1.1,
                                     marginTop: 6 }}>
        {value}
      </div>
    </div>
  );
}

/* --------------------------------------------------------------------------
 * SHARED FOOTER / EMPTY / UNRENDERABLE
 * ----------------------------------------------------------------------- */

export function AnswerFooter({
  answer, onProvenance,
}: { answer: AnswerObject; onProvenance: () => void }) {
  return (
    <>
      <div className="hairline-t"
           style={{ paddingTop: "var(--space-3)", display: "flex",
                    alignItems: "center", justifyContent: "space-between",
                    gap: "var(--space-4)", flexWrap: "wrap" }}>
        <button className="btn" onClick={onProvenance}
                style={{ color: "var(--accent)", borderColor: "var(--accent)" }}>
          Provenance
        </button>
        <Docket plain>{answer.provenance.data_source}</Docket>
      </div>
      <p className="dim" style={{ fontSize: "var(--text-11)", margin: 0,
                                  lineHeight: 1.5 }}>
        {answer.caveat}
      </p>
    </>
  );
}

export function EmptyAnswer({
  heading, detail,
}: { heading: string; detail: string }) {
  return (
    <section className="answer-rise well" style={{ padding: "var(--space-4)" }}>
      <strong style={{ fontSize: "var(--text-13)", fontWeight: 560 }}>{heading}</strong>
      <p className="muted" style={{ margin: "6px 0 0", fontSize: "var(--text-12)" }}>
        {detail}
      </p>
    </section>
  );
}

export function Unrenderable() {
  return (
    <EmptyAnswer
      heading="No governed component fits this answer shape."
      detail="Rather than improvise a layout, the system declines to render. This
              is the designed behaviour: the agent may only select from a fixed
              registry, never invent one."
    />
  );
}

/* --------------------------------------------------------------------------
 * SKELETON — shimmer is reserved for AI computation. Plain data loading uses a
 * duller static placeholder, so the two are never confused.
 * ----------------------------------------------------------------------- */

export function AnswerSkeleton() {
  return (
    <div style={{ display: "grid", gap: "var(--space-4)", maxWidth: "62ch" }}>
      <div className="shimmer" style={{ height: 40, width: 180, borderRadius: 2 }} />
      <div className="shimmer" style={{ height: 9, width: 240, borderRadius: 2 }} />
      <div className="shimmer" style={{ height: 9, width: 160, borderRadius: 2 }} />
    </div>
  );
}
