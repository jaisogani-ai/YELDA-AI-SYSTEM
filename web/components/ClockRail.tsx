"use client";

/**
 * CLOCK RAIL — statutory deadlines as case-diary marginalia.
 *
 * A real Karnataka case diary carries dates in a ruled left column with
 * annotations against them. This is that column: a tick per deadline, its
 * vertical position encoding days remaining, colour and glyph encoding state.
 *
 * Two details carry the domain argument:
 *
 *   * where the effective deadline differs from the statutory date, the row
 *     says so. Kerala HC granted default bail on a 62-minute overrun because
 *     an e-filing after 5pm is deemed made the next working day — so "60 days"
 *     is not the date an officer can work to.
 *
 *   * a rule awaiting State notification is shown with its status, never as a
 *     live deadline. BNSS 176(3) takes effect from a date the State Government
 *     notifies within five years, and asserting it is already in force would
 *     be a factual error.
 */

import { Docket, Stamp } from "./primitives";
import { STATE_LABEL, fmtDate } from "@/lib/api";

interface Clock {
  id: number; code: string; statute_ref: string; label: string; label_kn: string;
  state: string; glyph: string; days_remaining: number;
  due_at: string; effective_due_at: string; satisfied_at: string | null;
  escalate_to: string | null; escalation_ladder: string;
  extension_provision: string | null; owner: string; note: string | null;
  statutory_vs_effective_days: number; trigger_event: string; offset_days: number;
}

/** Tick height encodes days remaining — the fourth status channel, position. */
function tickHeight(days: number): number {
  if (days < 0) return 22;
  if (days < 4) return 18;
  if (days < 14) return 13;
  return 8;
}

export function ClockRail({
  clocks, pending, kannada,
}: {
  clocks: Clock[];
  pending: { code: string; statute_ref: string; label: string; label_kn: string;
             notification_status: string; note: string | null }[];
  kannada?: boolean;
}) {
  const live = clocks.filter((c) => !c.satisfied_at);
  const done = clocks.filter((c) => c.satisfied_at);

  return (
    <div className="ledger">
      {live.map((c) => (
        <ClockRow key={c.id} clock={c} kannada={kannada} />
      ))}

      {done.length > 0 && (
        <div style={{ padding: "var(--space-3) var(--space-4) var(--space-1)" }}>
          <Docket plain>Satisfied · {done.length}</Docket>
        </div>
      )}
      {done.map((c) => (
        <ClockRow key={c.id} clock={c} kannada={kannada} />
      ))}

      {pending.length > 0 && (
        <>
          <div style={{ padding: "var(--space-4) var(--space-4) var(--space-1)" }}>
            <Docket plain>Awaiting State notification</Docket>
          </div>
          {pending.map((p) => (
            <div
              key={p.code}
              className="ledger-row"
              style={{ gridTemplateColumns: "38px 1fr auto", opacity: 0.72 }}
            >
              <span
                className="mono hairline-r"
                data-state="pending_notification"
                style={{ textAlign: "center", alignSelf: "stretch", paddingTop: 10 }}
              >
                —
              </span>
              <div style={{ padding: "var(--space-2) var(--space-3)", minWidth: 0 }}>
                <div style={{ fontSize: "var(--text-13)" }}>
                  {kannada ? p.label_kn : p.label}
                </div>
                <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 2 }}>
                  {p.note}
                </div>
              </div>
              <div style={{ padding: "0 var(--space-4)", display: "flex", alignItems: "center" }}>
                <Docket plain>{p.statute_ref}</Docket>
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}

function ClockRow({ clock: c, kannada }: { clock: Clock; kannada?: boolean }) {
  const state = c.satisfied_at ? "satisfied" : c.state;
  const days = Math.floor(Math.abs(c.days_remaining));
  const rollsEarlier = c.statutory_vs_effective_days > 0.4;

  return (
    <div
      className="ledger-row"
      style={{ gridTemplateColumns: "38px 1fr auto", alignItems: "stretch" }}
    >
      {/* marginalia tick: position and height encode urgency */}
      <div
        className="hairline-r"
        style={{
          display: "flex", flexDirection: "column", alignItems: "center",
          justifyContent: "center", gap: 3, padding: "var(--space-2) 0",
        }}
      >
        <span className="mono" data-state={state} style={{ fontSize: "var(--text-12)", lineHeight: 1 }}>
          {c.glyph}
        </span>
        <span
          aria-hidden="true"
          data-state={state}
          style={{
            width: 2, height: tickHeight(c.days_remaining),
            background: "currentColor", opacity: c.satisfied_at ? 0.35 : 0.9,
          }}
        />
      </div>

      {/* the entry */}
      <div style={{ padding: "var(--space-2) var(--space-3)", minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: "var(--space-2)", flexWrap: "wrap" }}>
          <span className={kannada ? "kn" : ""} style={{ fontSize: "var(--text-13)" }}>
            {kannada ? c.label_kn : c.label}
          </span>
          <Docket plain>{c.statute_ref}</Docket>
        </div>

        <div
          className="dim"
          style={{ fontSize: "var(--text-11)", marginTop: 3, display: "flex",
                   gap: "var(--space-3)", flexWrap: "wrap" }}
        >
          <span className="mono">
            {c.satisfied_at
              ? `filed ${fmtDate(c.satisfied_at)}`
              : c.days_remaining < 0
                ? `${days} days over · due ${fmtDate(c.effective_due_at)}`
                : `${days} days · due ${fmtDate(c.effective_due_at)}`}
          </span>
          {c.escalate_to && !c.satisfied_at && (
            <span>escalates to {c.escalate_to}</span>
          )}
        </div>

        {/* the Kerala HC point, made concrete on the row it applies to */}
        {rollsEarlier && !c.satisfied_at && (
          <div
            className="dim"
            style={{
              fontSize: "var(--text-11)", marginTop: 4, paddingLeft: "var(--space-2)",
              borderLeft: "1px solid var(--rule-margin)", lineHeight: 1.4,
            }}
          >
            Statutory date {fmtDate(c.due_at)}. Effective deadline is{" "}
            {Math.round(c.statutory_vs_effective_days)} day
            {Math.round(c.statutory_vs_effective_days) === 1 ? "" : "s"} earlier — filing
            must land on a court working day before the 5pm e-filing cutoff.
          </div>
        )}
      </div>

      <div style={{ padding: "0 var(--space-4)", display: "flex", alignItems: "center" }}>
        <Stamp state={state} label={STATE_LABEL[state]} />
      </div>
    </div>
  );
}
