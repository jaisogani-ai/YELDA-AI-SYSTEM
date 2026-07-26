"use client";

/**
 * EVIDENCE LEDGER — a true ruled ledger, not a set of cards.
 *
 * Mono statute citation on the left, present / missing / not-applicable on the
 * right, one hairline rule per row. Missing rows carry the missing colour plus
 * a strikethrough rule, so the state survives greyscale.
 *
 * Two things this component refuses to render, both deliberate:
 *
 *   * a completeness score. Cases are never ranked by how complete they are —
 *     a completeness score is trivially repurposed into an instrument for
 *     quietly deprioritising weak cases, and gaps correlate with
 *     under-resourcing.
 *
 *   * gaps without their resourcing context. Station strength sits in the same
 *     view, so "more gaps here" reads as "this station is short-staffed"
 *     rather than "this station is negligent".
 */

import type { EvidenceReport } from "@/lib/api";
import { Caveat, Docket } from "./primitives";

const COLS = "1fr auto 132px";

export function EvidenceLedger({ report, kannada }: { report: EvidenceReport; kannada?: boolean }) {
  const ctx = report.station_context;

  return (
    <div>
      {/* resourcing context, above the ledger, not in an appendix */}
      <div
        className="hairline-b"
        style={{
          display: "flex", gap: "var(--space-6)", flexWrap: "wrap",
          padding: "0 0 var(--space-3)", marginBottom: "var(--space-1)",
        }}
      >
        <Figure label="Required" value={report.required_count} />
        <Figure label="On file" value={report.present_count} state="present" />
        <Figure label="Missing" value={report.missing_count} state="missing" />
        <Figure
          label="Station strength"
          value={`${ctx.actual_strength}/${ctx.sanctioned_strength}`}
          note={`${ctx.vacancy_rate_pct}% vacant`}
        />
      </div>

      <div className="ledger">
        {report.missing.map((g) => (
          <div key={g.artefact_code} className="ledger-row ledger-row--struck"
               style={{ gridTemplateColumns: COLS }}>
            <div style={{ padding: "var(--space-2) var(--space-4)", minWidth: 0 }}>
              <span className={kannada ? "kn" : ""} style={{ fontSize: "var(--text-13)" }}>
                {kannada ? g.label_kn : g.label}
              </span>
              <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 2,
                                            textDecoration: "none" }}>
                outstanding {g.days_outstanding} days · owner {g.owner}
              </div>
            </div>
            <div style={{ padding: "0 var(--space-3)", textDecoration: "none" }}>
              <Docket plain>{g.statute_ref}</Docket>
            </div>
            <div
              className="mono"
              data-state="missing"
              style={{ padding: "0 var(--space-4)", fontSize: "var(--text-12)",
                       textDecoration: "none", display: "flex", alignItems: "center",
                       gap: 6 }}
            >
              <span aria-hidden="true">✕</span> Missing
            </div>
          </div>
        ))}

        {report.present.map((p) => (
          <div key={p.artefact_code} className="ledger-row" style={{ gridTemplateColumns: COLS }}>
            <div style={{ padding: "var(--space-2) var(--space-4)", minWidth: 0 }}>
              <span style={{ fontSize: "var(--text-13)" }}>{p.label}</span>
              <div className="dim mono" style={{ fontSize: "var(--text-11)", marginTop: 2 }}>
                sha256:{(p.sha256 ?? "").slice(0, 16)}
              </div>
            </div>
            <div style={{ padding: "0 var(--space-3)" }}>
              <Docket plain>{p.statute_ref}</Docket>
            </div>
            <div
              className="mono" data-state="present"
              style={{ padding: "0 var(--space-4)", fontSize: "var(--text-12)",
                       display: "flex", alignItems: "center", gap: 6 }}
            >
              <span aria-hidden="true">○</span> On file
            </div>
          </div>
        ))}

        {report.pending_notification.map((p) => (
          <div key={p.artefact_code} className="ledger-row"
               style={{ gridTemplateColumns: COLS, opacity: 0.72 }}>
            <div style={{ padding: "var(--space-2) var(--space-4)", minWidth: 0 }}>
              <span style={{ fontSize: "var(--text-13)" }}>{p.label}</span>
              <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 2 }}>
                {p.note}
              </div>
            </div>
            <div style={{ padding: "0 var(--space-3)" }}>
              <Docket plain>{p.statute_ref}</Docket>
            </div>
            <div
              className="mono" data-state="na"
              style={{ padding: "0 var(--space-4)", fontSize: "var(--text-12)",
                       display: "flex", alignItems: "center", gap: 6 }}
            >
              <span aria-hidden="true">—</span> Not in force
            </div>
          </div>
        ))}
      </div>

      <div style={{ marginTop: "var(--space-3)" }}>
        <Caveat>{report.disclaimer}</Caveat>
      </div>
    </div>
  );
}

function Figure({
  label, value, state, note,
}: { label: string; value: string | number; state?: string; note?: string }) {
  return (
    <div>
      <div className="mono" data-state={state} style={{ fontSize: "var(--text-20)", lineHeight: 1.1 }}>
        {value}
      </div>
      <div style={{ marginTop: 4 }}>
        <Docket plain>{label}</Docket>
      </div>
      {note && <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 2 }}>{note}</div>}
    </div>
  );
}
