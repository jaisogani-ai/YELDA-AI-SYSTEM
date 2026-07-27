"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AskBar } from "@/components/AskBar";
import { BreachHorizon } from "@/components/BreachHorizon";
import { ProvenanceDrawer } from "@/components/ProvenanceDrawer";
import { Shell } from "@/components/Shell";
import { Docket, Notice, Panel, SyntheticStrip } from "@/components/primitives";
import { ApiSetup } from "@/components/ApiSetup";
import { apiBase, get } from "@/lib/api";
import { isFileMode, routeHref } from "@/lib/nav";
import type { AnswerObject, Horizon } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [horizon, setHorizon] = useState<Horizon | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<AnswerObject | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [days, setDays] = useState(30);

  useEffect(() => {
    get<Horizon>(`/horizon?days=${days}&limit=140`)
      .then(setHorizon)
      .catch(() => setError(
        `Couldn't reach the query service at ${apiBase()}.`
      ));
  }, [days]);

  const onAnswer = useCallback((a: AnswerObject) => {
    setAnswer(a);
  }, []);

  const counts = horizon
    ? horizon.cases.reduce(
        (acc, c) => {
          for (const m of c.marks) {
            if (m.state === "breached") acc.breached += 1;
            else if (m.state === "urgent") acc.urgent += 1;
            else if (m.state === "watch") acc.watch += 1;
          }
          return acc;
        },
        { breached: 0, urgent: 0, watch: 0 },
      )
    : null;

  return (
    <Shell right={<SyntheticStrip />}>
      <div style={{ padding: "var(--space-6)", display: "grid", gap: "var(--space-6)",
                    maxWidth: 1600, width: "100%" }}>

        {/* --- ask ------------------------------------------------------ */}
        <Panel
          title="Ask"
          subtitle="English or ಕನ್ನಡ"
          right={
            answer && (
              <button className="btn" onClick={() => setDrawer(true)}>
                Provenance
              </button>
            )
          }
        >
          <AskBar onAnswer={onAnswer} />
        </Panel>

        {/* --- horizon -------------------------------------------------- */}
        <Panel
          flush
          title="Breach Horizon"
          subtitle={
            counts
              ? `${counts.breached} breached · ${counts.urgent} urgent · ${counts.watch} watch`
              : undefined
          }
          right={
            <div style={{ display: "flex", gap: 4 }}>
              {[14, 30, 60].map((d) => (
                <button
                  key={d}
                  className="btn"
                  data-active={days === d}
                  onClick={() => setDays(d)}
                  style={{ padding: "4px 8px", fontSize: "var(--text-11)" }}
                >
                  {d}d
                </button>
              ))}
            </div>
          }
        >
          {error && (
            <div style={{ padding: "var(--space-4)" }}>
              <Notice heading="Query service unavailable">
                {error}{" "}
                {apiBase().includes("127.0.0.1") || apiBase().includes("localhost")
                  ? <>Locally, start it with <code className="mono">uvicorn yelda.api:app --port 8000</code> from <code className="mono">api/</code>. If this is a deployed build, give it the address of the deployed function below.</>
                  : <>The function may still be deploying, or the address below may be wrong.</>}
                <ApiSetup />
              </Notice>
            </div>
          )}

          {!error && !horizon && (
            <div style={{ padding: "var(--space-6)" }}>
              <Docket plain>Loading deadlines…</Docket>
            </div>
          )}

          {horizon && horizon.cases.length === 0 && (
            <div style={{ padding: "var(--space-4)" }}>
              <Notice heading={`No cases breaching within ${days} days.`}>
                Widen the window or switch division.
              </Notice>
            </div>
          )}

          {horizon && horizon.cases.length > 0 && (
            <BreachHorizon
              horizon={horizon}
              onSelect={(c) => {
                const to = `/case?id=${c.fir_id}`;
                if (isFileMode()) window.location.href = routeHref(to);
                else router.push(to);
              }}
            />
          )}
        </Panel>

        <p className="dim" style={{ fontSize: "var(--text-11)", margin: 0, maxWidth: "80ch",
                                    lineHeight: 1.55 }}>
          Deadlines are computed to the <em>effective</em> date, which accounts for court
          working days and the 5pm e-filing cutoff, so a mark may fall earlier than the
          statutory date. Cases are ordered by deadline proximity and never by evidence
          completeness.
        </p>
      </div>

      <ProvenanceDrawer answer={answer} open={drawer} onClose={() => setDrawer(false)} />
    </Shell>
  );
}
