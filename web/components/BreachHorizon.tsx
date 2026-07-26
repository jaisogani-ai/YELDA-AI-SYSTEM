"use client";

/**
 * BREACH HORIZON — the hero.
 *
 * Cases as rows, the next N days as columns, statutory deadlines as marks.
 * Scannable in two seconds: everything to the left of the brass rule is
 * already breached.
 *
 * This is not a chart. It is a ledger with time on the x-axis — which is why
 * it carries no axis chrome beyond the dates, no gridlines heavier than the
 * data, and no legend.
 *
 * Motion budget for the entire product is spent here: marks stagger
 * left-to-right at 18ms per column, 320ms total, once, on load.
 */

import { useMemo, useState } from "react";
import type { Horizon, HorizonCase, HorizonMark } from "@/lib/api";
import { STATE_LABEL, fmtDay } from "@/lib/api";
import { Docket } from "./primitives";

const DAY_W = 26;      // px per day column
const PAST_DAYS = 7;   // breached cases sit to the left of today

function dayIndex(iso: string, origin: Date): number {
  const d = new Date(iso);
  return Math.round((d.getTime() - origin.getTime()) / 86_400_000);
}

export function BreachHorizon({
  horizon, onSelect, selectedId,
}: {
  horizon: Horizon;
  onSelect: (c: HorizonCase) => void;
  selectedId?: number;
}) {
  const [hover, setHover] = useState<{ mark: HorizonMark; fir: string } | null>(null);

  const origin = useMemo(() => {
    const d = new Date(horizon.as_of);
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - PAST_DAYS);
    return d;
  }, [horizon.as_of]);

  const totalDays = PAST_DAYS + horizon.window_days;
  const todayX = PAST_DAYS * DAY_W;

  // Date ruler: label every 5th day so the axis stays quiet.
  const ticks = useMemo(() => {
    const out: { i: number; label: string }[] = [];
    for (let i = 0; i < totalDays; i += 5) {
      const d = new Date(origin);
      d.setDate(d.getDate() + i);
      out.push({ i, label: fmtDay(d.toISOString()) });
    }
    return out;
  }, [origin, totalDays]);

  return (
    <div style={{ position: "relative" }}>
      <div className="scroll-x" style={{ position: "relative" }}>
        <div style={{ minWidth: 300 + totalDays * DAY_W }}>

          {/* --- date ruler ------------------------------------------- */}
          <div
            className="hairline-b"
            style={{
              display: "grid", gridTemplateColumns: `300px ${totalDays * DAY_W}px`,
              position: "sticky", top: 0, zIndex: 2, background: "var(--surface-raised)",
            }}
          >
            <div
              className="hairline-r"
              style={{ padding: "var(--space-2) var(--space-4)" }}
            >
              <Docket plain>{horizon.case_count} cases · {horizon.mark_count} deadlines</Docket>
            </div>
            <div style={{ position: "relative", height: 28 }}>
              {ticks.map((t) => (
                <span
                  key={t.i}
                  className="mono dim"
                  style={{
                    position: "absolute", left: t.i * DAY_W + 3, top: 8,
                    fontSize: "var(--text-11)", whiteSpace: "nowrap",
                  }}
                >
                  {t.label}
                </span>
              ))}
            </div>
          </div>

          {/* --- rows -------------------------------------------------- */}
          <div style={{ position: "relative" }}>
            {/* today: a single 1px brass rule. the only chrome on the field */}
            <div
              aria-hidden="true"
              style={{
                position: "absolute", left: 300 + todayX, top: 0, bottom: 0,
                width: 1, background: "var(--accent)", zIndex: 1, opacity: 0.8,
              }}
            />
            <div className="ledger">
              {horizon.cases.map((c) => (
                <div
                  key={c.fir_id}
                  className="ledger-row"
                  style={{ gridTemplateColumns: `300px ${totalDays * DAY_W}px`, cursor: "pointer" }}
                  data-selected={selectedId === c.fir_id ? "true" : undefined}
                  onClick={() => onSelect(c)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(c); }
                  }}
                  role="button"
                  tabIndex={0}
                  aria-label={`${c.fir_number}, ${c.station}, ${c.marks.length} deadlines`}
                >
                  {/* left: the case, in the diary's own hand */}
                  <div
                    className="hairline-r"
                    style={{
                      padding: "0 var(--space-4)", display: "flex",
                      alignItems: "center", gap: "var(--space-3)", minWidth: 0,
                    }}
                  >
                    <Docket bright>{c.fir_number}</Docket>
                    <span
                      className="dim"
                      style={{
                        fontSize: "var(--text-12)", overflow: "hidden",
                        textOverflow: "ellipsis", whiteSpace: "nowrap",
                      }}
                      title={`${c.station} · ${c.sections}`}
                    >
                      {c.station}
                    </span>
                  </div>

                  {/* right: the marks */}
                  <div style={{ position: "relative" }}>
                    {c.marks.map((m, mi) => {
                      const i = dayIndex(m.due, origin);
                      if (i < 0 || i >= totalDays) return null;
                      return (
                        <span
                          key={`${m.rule_code}-${mi}`}
                          className="mono horizon-mark"
                          data-state={m.state}
                          style={{
                            position: "absolute",
                            left: i * DAY_W + DAY_W / 2 - 6,
                            top: "50%",
                            transform: "translateY(-50%)",
                            fontSize: "var(--text-12)",
                            lineHeight: 1,
                            animationDelay: `${Math.min(i, 20) * 18}ms`,
                            cursor: "pointer",
                          }}
                          onMouseEnter={() => setHover({ mark: m, fir: c.fir_number })}
                          onMouseLeave={() => setHover(null)}
                          title={`${m.label} · ${m.statute_ref} · ${STATE_LABEL[m.state]}`}
                        >
                          {m.glyph}
                        </span>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* --- hover disclosure, in the marginalia idiom ------------------ */}
      {hover && (
        <div
          className="panel"
          style={{
            position: "sticky", bottom: 0, marginTop: "var(--space-2)",
            padding: "var(--space-2) var(--space-4)", display: "flex",
            alignItems: "center", gap: "var(--space-4)", flexWrap: "wrap",
            background: "var(--surface-overlay)",
          }}
        >
          <Docket bright>{hover.fir}</Docket>
          <Docket plain>{hover.mark.statute_ref}</Docket>
          <span style={{ fontSize: "var(--text-12)" }}>{hover.mark.label}</span>
          <span className="mono" data-state={hover.mark.state} style={{ fontSize: "var(--text-12)" }}>
            {hover.mark.glyph} {STATE_LABEL[hover.mark.state]}
            {" · "}
            {hover.mark.days_remaining < 0
              ? `${Math.abs(Math.ceil(hover.mark.days_remaining))} days over`
              : `${Math.floor(hover.mark.days_remaining)} days`}
          </span>
          {hover.mark.escalate_to && (
            <span className="dim" style={{ fontSize: "var(--text-11)" }}>
              escalates to {hover.mark.escalate_to}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
