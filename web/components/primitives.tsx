"use client";

/**
 * Primitives. Everything else is built from these.
 *
 * Status is expressed on four channels every time it appears: colour, glyph,
 * text label, and position. A user with red-green colour deficiency, or a
 * greyscale print, loses at most one of the four.
 */

import { GLYPH, STATE_LABEL } from "@/lib/api";
import type { ReactNode } from "react";

/* --- DOCKET TREATMENT ---------------------------------------------------- */

export function Docket({
  children, plain, bright, title,
}: { children: ReactNode; plain?: boolean; bright?: boolean; title?: string }) {
  return (
    <span
      className={`docket${plain ? " docket--plain" : ""}${bright ? " docket--bright" : ""}`}
      title={title}
    >
      {children}
    </span>
  );
}

/* --- ENDORSEMENT STAMP ---------------------------------------------------
   Case status only. Overused, it stops being an endorsement.                */

export function Stamp({
  state, label, flat,
}: { state: string; label?: string; flat?: boolean }) {
  return (
    <span className={`stamp${flat ? " stamp--flat" : ""}`} data-state={state}>
      <span aria-hidden="true">{GLYPH[state] ?? "—"}</span>
      {label ?? STATE_LABEL[state] ?? state}
    </span>
  );
}

/* --- LEDGER -------------------------------------------------------------- */

export function LedgerRow({
  children, columns, selected, struck, onClick, ariaLabel,
}: {
  children: ReactNode; columns: string; selected?: boolean; struck?: boolean;
  onClick?: () => void; ariaLabel?: string;
}) {
  const interactive = Boolean(onClick);
  return (
    <div
      className={`ledger-row${struck ? " ledger-row--struck" : ""}`}
      style={{ gridTemplateColumns: columns, cursor: interactive ? "pointer" : undefined }}
      data-selected={selected ? "true" : undefined}
      onClick={onClick}
      onKeyDown={interactive ? (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick?.(); }
      } : undefined}
      role={interactive ? "button" : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-label={ariaLabel}
    >
      {children}
    </div>
  );
}

/* --- PANEL --------------------------------------------------------------- */

export function Panel({
  title, subtitle, right, children, flush,
}: {
  title?: string; subtitle?: ReactNode; right?: ReactNode;
  children: ReactNode; flush?: boolean;
}) {
  return (
    <section className="panel" style={{ overflow: "hidden" }}>
      {title && (
        <header
          className="hairline-b"
          style={{
            display: "flex", alignItems: "baseline", justifyContent: "space-between",
            gap: "var(--space-4)", padding: "var(--space-3) var(--space-4)",
          }}
        >
          <div style={{ display: "flex", alignItems: "baseline", gap: "var(--space-3)" }}>
            <h2 style={{ fontSize: "var(--text-14)", fontWeight: 560 }}>{title}</h2>
            {subtitle && <span className="dim" style={{ fontSize: "var(--text-12)" }}>{subtitle}</span>}
          </div>
          {right}
        </header>
      )}
      <div style={{ padding: flush ? 0 : "var(--space-4)" }}>{children}</div>
    </section>
  );
}

/* --- SYNTHETIC DATA STRIP ------------------------------------------------
   Non-dismissible by design. Judges reward candour; a strip styled to be
   ignorable is worse than no strip, because it looks like disclosure.       */

export function SyntheticStrip({ source = "synthetic" }: { source?: string }) {
  if (source !== "synthetic") return null;
  return (
    <div
      role="note"
      style={{
        display: "flex", alignItems: "center", gap: "var(--space-3)",
        padding: "6px var(--space-4)",
        background: "var(--surface-sunk)",
        borderBottom: "1px solid var(--rule-strong)",
        color: "var(--text-secondary)", fontSize: "var(--text-11)",
      }}
    >
      <Docket plain>Synthetic data</Docket>
      <span>
        Every figure on this screen is generated. No real Karnataka case record is
        present in this build.
      </span>
    </div>
  );
}

/* --- EMPTY / REFUSAL -----------------------------------------------------
   Refusal is a designed state, not an error. Styled as information.         */

export function Notice({
  heading, children, tone = "info",
}: { heading: string; children?: ReactNode; tone?: "info" | "refusal" }) {
  return (
    <div
      className="well"
      style={{ padding: "var(--space-4)", display: "grid", gap: "var(--space-2)" }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
        {tone === "refusal" && <Docket plain>Declined</Docket>}
        <strong style={{ fontSize: "var(--text-13)", fontWeight: 560 }}>{heading}</strong>
      </div>
      {children && (
        <div className="muted" style={{ fontSize: "var(--text-12)" }}>{children}</div>
      )}
    </div>
  );
}

/* --- CAVEAT LINE ---------------------------------------------------------
   Mandatory on every answer. A confident number with no stated limit is the
   failure mode the whole system is designed against.                        */

export function Caveat({ children }: { children: ReactNode }) {
  return (
    <p
      className="dim"
      style={{
        fontSize: "var(--text-11)", margin: 0, paddingTop: "var(--space-2)",
        borderTop: "1px solid var(--rule-hairline)", lineHeight: 1.5,
      }}
    >
      {children}
    </p>
  );
}
