"use client";

/**
 * PROVENANCE DRAWER — the product.
 *
 * Slides from the right on any answer, carrying the compiled DSL, the
 * parameterised SQL shape, the rows touched, the FIR ids behind them, the
 * row-level-security scope, the semantic-layer version, the metric owner, the
 * confidence basis, and the response hash.
 *
 * It is the entire responsible-AI argument, rendered — so it is built to be
 * something you *want* to open on stage rather than a compliance panel.
 *
 * Deliberately has no close button: Escape and click-outside are enough, and a
 * close affordance invites dismissal of the thing that makes the answer
 * accountable.
 */

import { useEffect } from "react";
import type { AnswerObject } from "@/lib/api";
import { Docket } from "./primitives";

export function ProvenanceDrawer({
  answer, open, onClose,
}: { answer: AnswerObject | null; open: boolean; onClose: () => void }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!answer) return null;

  return (
    <>
      <div
        aria-hidden="true"
        onClick={onClose}
        style={{
          position: "fixed", inset: 0, zIndex: 40,
          background: "rgba(8,8,7,0.55)",
          opacity: open ? 1 : 0,
          pointerEvents: open ? "auto" : "none",
          transition: "opacity var(--dur-panel) var(--ease)",
        }}
      />
      <aside
        aria-label="Provenance"
        style={{
          position: "fixed", top: 0, right: 0, bottom: 0, zIndex: 41,
          width: "min(560px, 94vw)",
          background: "var(--surface-overlay)",
          borderLeft: "1px solid var(--rule-strong)",
          transform: open ? "none" : "translateX(100%)",
          transition: "transform var(--dur-panel) var(--ease)",
          overflowY: "auto",
          display: "flex", flexDirection: "column",
        }}
      >
        <header
          className="hairline-b"
          style={{ padding: "var(--space-4)", position: "sticky", top: 0,
                   background: "var(--surface-overlay)", zIndex: 1 }}
        >
          <Docket bright>Provenance</Docket>
          <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 6 }}>
            Everything the system did to produce this answer. Press Escape to close.
          </div>
        </header>

        <div style={{ padding: "var(--space-4)", display: "grid", gap: "var(--space-6)" }}>

          <Block label="Answer">
            <KV k="Type" v={answer.response_type} />
            <KV k="Confidence" v={`${answer.confidence.score} (${answer.confidence.tier})`} />
            <KV k="Basis" v={answer.confidence.basis} wrap />
            <KV k="Latency" v={`${answer.latency_ms} ms`} />
            <KV k="Answer id" v={answer.answer_id} />
            {answer.audit_ref && <KV k="Audit entry" v={answer.audit_ref} />}
          </Block>

          {answer.compiled_query && (
            <>
              <Block label="Compiled DSL">
                <Pre>{answer.compiled_query.dsl}</Pre>
                <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 8 }}>
                  The model resolves a question to a governed metric. It never writes SQL.
                </div>
              </Block>

              <Block label="Parameterised SQL shape">
                <Pre>{answer.compiled_query.sql_shape}</Pre>
                <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 8 }}>
                  {answer.compiled_query.param_count} bound parameter
                  {answer.compiled_query.param_count === 1 ? "" : "s"}. No user value is
                  concatenated into this statement — which is why it is safe to display.
                </div>
              </Block>

              <Block label="Access control">
                <KV k="Scope"
                    v={typeof answer.compiled_query.rls_applied === "string"
                        ? answer.compiled_query.rls_applied
                        : answer.compiled_query.rls_applied
                          ? "Applied — computed metric, scoped before aggregation"
                          : "Not applied"}
                    wrap />
                <KV k="Row cap" v={String(answer.compiled_query.row_cap)} />
                <KV k="Metric" v={answer.compiled_query.metrics_used.join(", ")} />
                <KV k="Metric owner" v={answer.provenance.metric_owner ?? "—"} />
                <KV k="Semantic layer" v={answer.compiled_query.semantic_version} />
              </Block>
            </>
          )}

          <Block label="Rows">
            <KV k="Rows touched" v={String(answer.provenance.rows_touched)} />
            <KV k="Tables" v={answer.provenance.tables_touched.join(", ") || "—"} wrap />
            <KV k="As of" v={answer.provenance.as_of} />
            <KV k="Data source" v={answer.provenance.data_source} />
          </Block>

          {answer.provenance.fir_ids.length > 0 && (
            <Block label={`FIRs in scope${answer.provenance.fir_ids_truncated ? " (sample)" : ""}`}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-2)" }}>
                {answer.provenance.fir_ids.map((f) => <Docket key={f}>{f}</Docket>)}
              </div>
            </Block>
          )}

          {answer.refusal && (
            <Block label="Refusal">
              <KV k="Reason" v={answer.refusal.reason_code} />
              {answer.refusal.matched_phrase && (
                <KV k="Matched" v={`"${answer.refusal.matched_phrase}"`} />
              )}
              <div className="muted" style={{ fontSize: "var(--text-12)", marginTop: 8, lineHeight: 1.5 }}>
                {answer.refusal.explanation}
              </div>
            </Block>
          )}

          {answer.alternatives.length > 0 && (
            <Block label="Other readings considered">
              {answer.alternatives.map((a) => (
                <KV key={a.metric} k={a.label} v={`${a.metric} · ${a.score}`} />
              ))}
              <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 8 }}>
                Candidates are executed and reranked on whether they return rows,
                not on resolution score alone.
              </div>
            </Block>
          )}

          <Block label="Integrity">
            <KV k="Response hash" v={answer.response_hash} wrap />
            <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 8, lineHeight: 1.5 }}>
              This query is written to an append-only audit log chained by hash.
              SQL triggers reject any update or delete on that log.
            </div>
          </Block>
        </div>
      </aside>
    </>
  );
}

function Block({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section>
      <div style={{ marginBottom: "var(--space-2)" }}><Docket plain>{label}</Docket></div>
      <div style={{ display: "grid", gap: 4 }}>{children}</div>
    </section>
  );
}

function KV({ k, v, wrap }: { k: string; v: string; wrap?: boolean }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "130px 1fr", gap: "var(--space-3)",
                  alignItems: "baseline" }}>
      <span className="dim" style={{ fontSize: "var(--text-11)" }}>{k}</span>
      <span
        className="mono"
        style={{
          fontSize: "var(--text-11)", color: "var(--text-secondary)",
          wordBreak: wrap ? "break-word" : "normal",
          overflowWrap: wrap ? "anywhere" : "normal",
        }}
      >
        {v}
      </span>
    </div>
  );
}

function Pre({ children }: { children: React.ReactNode }) {
  return (
    <pre
      className="well mono scroll-x"
      style={{
        margin: 0, padding: "var(--space-3)", fontSize: "var(--text-11)",
        color: "var(--text-secondary)", lineHeight: 1.6, whiteSpace: "pre",
      }}
    >
      {children}
    </pre>
  );
}
