"use client";

/**
 * AGENT LEDGER — the anti-cliché centrepiece.
 *
 * Agents are diary entrants, not chat bubbles. Each gets a ruled row: mono
 * initials, the step it performed, what it read, what it concluded, its
 * citation, elapsed ms.
 *
 * Agents are differentiated by INITIALS and LEFT-RULE WEIGHT only. Never by
 * colour, never by avatar, never by emoji. There is no typewriter streaming,
 * no pulsing dots, no "thinking…" copy — work either has a result or a
 * skeleton placeholder.
 *
 * This is the whole design position: the machine does not get its own special
 * chrome. It writes in the same diary as the officer, in the same hand, and
 * signs its entry.
 */

import { useState } from "react";
import type { AgentEntry } from "@/lib/api";
import { Docket } from "./primitives";

export function AgentLedger({
  entries, loading, totalMs,
}: { entries: AgentEntry[]; loading?: boolean; totalMs?: number }) {
  if (loading) {
    return (
      <div className="ledger">
        {[0, 1, 2, 3].map((i) => <SkeletonRow key={i} />)}
      </div>
    );
  }

  return (
    <div>
      <div className="ledger">
        {entries.map((e, i) => (
          <AgentRow key={e.initials} entry={e} index={i} />
        ))}
      </div>
      {typeof totalMs === "number" && (
        <div style={{ padding: "var(--space-3) var(--space-4)" }}>
          <Docket plain>
            {entries.length} entries · {entries.reduce((a, e) => a + e.finding_count, 0)} findings ·{" "}
            {totalMs} ms
          </Docket>
        </div>
      )}
    </div>
  );
}

function AgentRow({ entry: e, index }: { entry: AgentEntry; index: number }) {
  const [open, setOpen] = useState(false);

  return (
    <div
      className="agent-row"
      style={{ animationDelay: `${index * 60}ms`, overflow: "hidden" }}
    >
      <div
        className="ledger-row"
        style={{
          gridTemplateColumns: "56px 1fr 92px",
          alignItems: "stretch",
          cursor: "pointer",
          // weight of the left rule, not colour, distinguishes the agent
          borderLeft: `${e.rule_weight}px solid var(--rule-strong)`,
        }}
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(k) => {
          if (k.key === "Enter" || k.key === " ") { k.preventDefault(); setOpen((v) => !v); }
        }}
        role="button"
        tabIndex={0}
        aria-expanded={open}
        aria-label={`${e.name}: ${e.concluded}`}
      >
        <div
          className="mono hairline-r"
          style={{
            display: "flex", alignItems: "center", justifyContent: "center",
            fontSize: "var(--text-11)", letterSpacing: "0.08em",
            color: "var(--text-tertiary)",
          }}
        >
          {e.initials}
        </div>

        <div style={{ padding: "var(--space-2) var(--space-3)", minWidth: 0 }}>
          <div style={{ fontSize: "var(--text-13)", lineHeight: 1.4 }}>{e.concluded}</div>
          <div
            className="dim"
            style={{ fontSize: "var(--text-11)", marginTop: 3, display: "flex",
                     gap: "var(--space-3)", flexWrap: "wrap" }}
          >
            <span>{e.step}</span>
            <span>read {e.read}</span>
          </div>
          <div style={{ marginTop: 5 }}>
            <Docket>{e.citation}</Docket>
          </div>
        </div>

        <div
          className="mono dim"
          style={{ display: "flex", alignItems: "center", justifyContent: "flex-end",
                   padding: "0 var(--space-4)", fontSize: "var(--text-11)" }}
        >
          {e.elapsed_ms} ms
        </div>
      </div>

      {open && (
        <div
          className="well"
          style={{ margin: "var(--space-2) var(--space-4) var(--space-3) 60px",
                   padding: "var(--space-3)" }}
        >
          <Docket plain>Tool calls</Docket>
          <div style={{ display: "grid", gap: 4, marginTop: "var(--space-2)" }}>
            {e.tool_calls.map((t, i) => (
              <code
                key={i}
                className="mono"
                style={{ fontSize: "var(--text-11)", color: "var(--text-secondary)" }}
              >
                {JSON.stringify(t)}
              </code>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/** No spinner. Work either has a result or a skeleton placeholder. */
function SkeletonRow() {
  return (
    <div
      className="ledger-row"
      style={{ gridTemplateColumns: "56px 1fr 92px", borderLeft: "1px solid var(--rule-strong)" }}
    >
      <div className="hairline-r" />
      <div style={{ padding: "var(--space-3)" }}>
        <div style={{ height: 9, width: "62%", background: "var(--rule-hairline)",
                      borderRadius: 2 }} />
        <div style={{ height: 7, width: "38%", background: "var(--rule-hairline)",
                      borderRadius: 2, marginTop: 8 }} />
      </div>
      <div />
    </div>
  );
}
