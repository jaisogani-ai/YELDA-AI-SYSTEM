"use client";

/**
 * AUDIT & RULES.
 *
 * Two claims made checkable rather than asserted:
 *
 *   * the audit log is append-only and hash-chained, and the verification runs
 *     live on this page rather than being described in a slide;
 *   * statutory rules are DATA. The rule table is rendered with its offsets,
 *     escalation ladders, owners and notification status visible, because a
 *     rule an SME cannot see is a rule an SME cannot own.
 */

import { useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { Docket, Notice, Panel, Stamp, SyntheticStrip } from "@/components/primitives";
import { get } from "@/lib/api";

export default function AuditPage() {
  const [entries, setEntries] = useState<any[]>([]);
  const [verify, setVerify] = useState<any>(null);
  const [rules, setRules] = useState<any[]>([]);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      get<any>("/audit?limit=60"),
      get<any>("/audit/verify"),
      get<any>("/rules/clocks"),
    ])
      .then(([a, v, r]) => { setEntries(a.entries); setVerify(v); setRules(r.rules); })
      .catch(() => setErr("Couldn't reach the query service on port 8000."));
  }, []);

  if (err) {
    return (
      <Shell right={<SyntheticStrip />}>
        <div style={{ padding: "var(--space-6)" }}>
          <Notice heading="Service unavailable">{err}</Notice>
        </div>
      </Shell>
    );
  }

  return (
    <Shell right={<SyntheticStrip />}>
      <div style={{ padding: "var(--space-6)", display: "grid", gap: "var(--space-6)",
                    maxWidth: 1500, width: "100%" }}>

        <Panel
          title="Audit log"
          subtitle="Append-only, hash-chained"
          right={
            verify && (
              <Stamp
                state={verify.intact ? "clear" : "breached"}
                label={verify.intact
                  ? `Chain intact · ${verify.entries_checked} entries`
                  : `Broken at ${verify.broken_at_id}`}
              />
            )
          }
        >
          {entries.length === 0 ? (
            <Notice heading="No queries logged yet.">
              Ask something on the Breach Horizon and it will appear here — including
              questions the system declines.
            </Notice>
          ) : (
            <div className="ledger">
              {entries.map((e) => (
                <div key={e.id} className="ledger-row"
                     style={{ gridTemplateColumns: "132px 88px 1fr 108px 92px" }}>
                  <span className="mono dim" style={{ fontSize: "var(--text-11)" }}>
                    {e.occurred_at.slice(0, 16).replace("T", " ")}
                  </span>
                  <Docket plain>{e.officer_rank} {e.station_code}</Docket>
                  <span style={{ fontSize: "var(--text-12)", overflow: "hidden",
                                 textOverflow: "ellipsis", whiteSpace: "nowrap",
                                 paddingRight: "var(--space-3)" }}
                        title={e.query_text}>
                    {e.query_text}
                  </span>
                  <span
                    className="mono"
                    data-state={e.response_type === "REFUSAL" ? "watch" : "clear"}
                    style={{ fontSize: "var(--text-11)" }}
                  >
                    {e.response_type}
                  </span>
                  <span className="mono dim" style={{ fontSize: "var(--text-11)",
                                                      textAlign: "right" }}>
                    {e.rows_touched} rows
                  </span>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel
          title="Statutory rule table"
          subtitle="Rules are data, owned by a legal SME — not hardcoded"
        >
          <div className="ledger">
            {rules.map((r) => (
              <div key={r.id} className="ledger-row"
                   style={{ gridTemplateColumns: "1fr 92px 74px 128px 132px", alignItems: "stretch" }}>
                <div style={{ padding: "var(--space-2) 0", minWidth: 0 }}>
                  <div style={{ fontSize: "var(--text-13)" }}>{r.label}</div>
                  <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 3,
                                                maxWidth: "72ch", lineHeight: 1.45 }}>
                    {r.note}
                  </div>
                </div>
                <span style={{ display: "flex", alignItems: "center" }}>
                  <Docket plain>{r.statute_ref}</Docket>
                </span>
                <span className="mono dim" style={{ display: "flex", alignItems: "center",
                                                    fontSize: "var(--text-11)" }}>
                  {r.offset_days}d
                </span>
                <span className="mono dim" style={{ display: "flex", alignItems: "center",
                                                    fontSize: "var(--text-11)" }}>
                  {r.escalation_ladder}
                </span>
                <span style={{ display: "flex", alignItems: "center" }}>
                  {r.notification_status === "in_force"
                    ? <Docket plain>in force</Docket>
                    : <Stamp state="pending_notification" label="not notified" />}
                </span>
              </div>
            ))}
          </div>
          <p className="dim" style={{ fontSize: "var(--text-11)", marginTop: "var(--space-3)",
                                      maxWidth: "84ch", lineHeight: 1.55 }}>
            Default-bail case law is unsettled — Ritu Chhabaria and Kapil Wadhawan point
            in different directions — so a legal SME must be able to change an offset
            without a code change. Editing a rule writes a new version and retains the
            previous one; rule history is append-only.
          </p>
        </Panel>
      </div>
    </Shell>
  );
}
