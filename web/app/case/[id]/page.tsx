"use client";

/**
 * CASE DETAIL — every lens is a tab on one case spine.
 *
 * Timeline, evidence, deadlines, linkage, agents and satellite are not separate
 * pages. They are views of the same case. That is the architectural idea that
 * makes this an operating system rather than a suite of tools.
 */

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { AgentLedger } from "@/components/AgentLedger";
import { ClockRail } from "@/components/ClockRail";
import { EvidenceLedger } from "@/components/EvidenceLedger";
import { Shell } from "@/components/Shell";
import { Caveat, Docket, Notice, Panel, Stamp, SyntheticStrip } from "@/components/primitives";
import { get, fmtDate } from "@/lib/api";
import type { AgentEntry, EvidenceReport } from "@/lib/api";

const LENSES = [
  { id: "diary", label: "Case diary", hint: "S4" },
  { id: "deadlines", label: "Deadlines", hint: "S1" },
  { id: "evidence", label: "Evidence", hint: "S2" },
  { id: "linkage", label: "Linkage", hint: "S3" },
  { id: "agents", label: "Agents", hint: "S9" },
  { id: "satellite", label: "Satellite", hint: "S6" },
] as const;

type LensId = (typeof LENSES)[number]["id"];

export default function CasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [lens, setLens] = useState<LensId>("deadlines");
  const [kn, setKn] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [clocks, setClocks] = useState<any>(null);
  const [evidence, setEvidence] = useState<EvidenceReport | null>(null);
  const [timeline, setTimeline] = useState<any>(null);
  const [linkage, setLinkage] = useState<any>(null);
  const [agents, setAgents] = useState<{ entries: AgentEntry[]; total_elapsed_ms: number } | null>(null);
  const [satellite, setSatellite] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      get<any>(`/cases/${id}`),
      get<any>(`/cases/${id}/clocks`),
      get<EvidenceReport>(`/cases/${id}/evidence`),
      get<any>(`/cases/${id}/timeline`),
      get<any>(`/cases/${id}/linkage?depth=2&cap=60`),
      get<any>(`/cases/${id}/agents`),
      get<any>(`/cases/${id}/satellite`),
    ])
      .then(([d, c, e, t, l, a, s]) => {
        setDetail(d); setClocks(c); setEvidence(e);
        setTimeline(t); setLinkage(l); setAgents(a); setSatellite(s);
      })
      .catch(() => setErr("Couldn't load this case. Is the query service running on port 8000?"));
  }, [id]);

  if (err) {
    return (
      <Shell right={<SyntheticStrip />}>
        <div style={{ padding: "var(--space-6)" }}>
          <Notice heading="Case unavailable">{err}</Notice>
        </div>
      </Shell>
    );
  }

  const c = detail?.case;

  return (
    <Shell right={<SyntheticStrip />}>
      <div style={{ padding: "var(--space-6)", display: "grid", gap: "var(--space-4)",
                    maxWidth: 1500, width: "100%" }}>

        {/* --- header: the FIR number is the shared element from the list -- */}
        <header style={{ display: "grid", gap: "var(--space-3)" }}>
          <Link href="/" className="dim" style={{ fontSize: "var(--text-11)" }}>
            ← Breach Horizon
          </Link>
          <div style={{ display: "flex", alignItems: "baseline", gap: "var(--space-4)",
                        flexWrap: "wrap" }}>
            <h1 className="mono" style={{ fontSize: "var(--text-28)", letterSpacing: "-0.01em" }}>
              {c?.fir_number ?? "—"}
            </h1>
            {c && <Stamp state={c.status === "under_investigation" ? "watch" : "clear"}
                         label={c.status.replace(/_/g, " ")} />}
            <span className="dim" style={{ fontSize: "var(--text-13)" }}>
              {kn ? c?.station_kn : c?.station} · {c?.district}
            </span>
            <button className="btn" data-active={kn} onClick={() => setKn((v) => !v)}
                    style={{ marginLeft: "auto" }}>
              {kn ? "English" : "ಕನ್ನಡ"}
            </button>
          </div>

          {c && (
            <div style={{ display: "flex", gap: "var(--space-4)", flexWrap: "wrap" }}>
              <Docket>{detail.sections.map((s: any) => s.code).join(" · ")}</Docket>
              <Docket>IO {c.io_code}</Docket>
              <Docket>Registered {fmtDate(c.registered_at)}</Docket>
            </div>
          )}
        </header>

        {/* --- lens tabs -------------------------------------------------- */}
        <div className="hairline-b" style={{ display: "flex", gap: 2, flexWrap: "wrap",
                                             paddingBottom: "var(--space-2)" }}>
          {LENSES.map((l) => (
            <button
              key={l.id}
              className="btn"
              data-active={lens === l.id}
              onClick={() => setLens(l.id)}
              style={{ display: "flex", gap: 7, alignItems: "center" }}
            >
              {l.label}
              <span className="mono dim" style={{ fontSize: 9 }}>{l.hint}</span>
            </button>
          ))}
        </div>

        {/* --- lens body -------------------------------------------------- */}
        {lens === "deadlines" && clocks && (
          <Panel flush title="Statutory deadlines"
                 subtitle={`${clocks.clocks.filter((x: any) => !x.satisfied_at).length} live`}>
            <ClockRail clocks={clocks.clocks} pending={clocks.pending_notification} kannada={kn} />
            <div style={{ padding: "var(--space-3) var(--space-4)" }}>
              <Caveat>{clocks.note}</Caveat>
            </div>
          </Panel>
        )}

        {lens === "evidence" && evidence && (
          <Panel title="Evidence ledger"
                 subtitle={`${evidence.missing_count} of ${evidence.required_count} mandated artefacts absent`}>
            <EvidenceLedger report={evidence} kannada={kn} />
          </Panel>
        )}

        {lens === "diary" && timeline && (
          <Panel flush title="Case diary" subtitle={`${timeline.entries.length} entries`}>
            <div className="ledger">
              {timeline.entries.map((e: any, i: number) => (
                <div key={i} className="ledger-row"
                     style={{ gridTemplateColumns: "112px 1fr", alignItems: "stretch" }}>
                  <div className="hairline-r mono dim"
                       style={{ padding: "var(--space-2) var(--space-3)",
                                fontSize: "var(--text-11)" }}>
                    {fmtDate(e.at)}
                  </div>
                  <div style={{ padding: "var(--space-2) var(--space-4)", minWidth: 0,
                                borderLeft: e.kind === "deadline"
                                  ? "2px solid var(--accent)" : undefined }}>
                    <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "baseline",
                                  flexWrap: "wrap" }}>
                      <span style={{ fontSize: "var(--text-13)" }}>{e.title}</span>
                      <Docket plain>{e.actor}</Docket>
                    </div>
                    <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 3 }}>
                      {e.detail}
                    </div>
                    {e.provenance && (
                      <div style={{ marginTop: 5 }}><Docket>{e.provenance}</Docket></div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        )}

        {lens === "linkage" && linkage && (
          <Panel title="Linked cases"
                 subtitle={`${linkage.nodes.length} cases · ${linkage.edges.length} links`}>
            {linkage.edges.length === 0 ? (
              <Notice heading="No other case shares enough markers to record a link.">
                Links are recorded when two cases share at least two modus operandi
                markers within a time and place window.
              </Notice>
            ) : (
              <div className="ledger">
                {linkage.edges.slice(0, 30).map((e: any, i: number) => (
                  <div key={i} className="ledger-row"
                       style={{ gridTemplateColumns: "auto auto 1fr 64px" }}>
                    <span style={{ padding: "0 var(--space-3)" }}><Docket>{e.source}</Docket></span>
                    <span className="dim mono" style={{ fontSize: "var(--text-11)" }}>→</span>
                    <span style={{ padding: "0 var(--space-3)", display: "grid", gap: 3 }}>
                      <Docket>{e.target}</Docket>
                      <span className="dim" style={{ fontSize: "var(--text-11)" }}>
                        {e.explanation}
                      </span>
                    </span>
                    <span className="mono dim" style={{ textAlign: "right",
                                                        padding: "0 var(--space-4)",
                                                        fontSize: "var(--text-11)" }}>
                      {e.weight}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <div style={{ marginTop: "var(--space-3)" }}>
              <Caveat>
                Nodes are cases, never people. A link records shared modus operandi;
                it does not assert that the same person committed both offences.
              </Caveat>
            </div>
          </Panel>
        )}

        {lens === "agents" && (
          <Panel flush title="Agent ledger" subtitle="Machine entries in the case diary">
            <AgentLedger
              entries={agents?.entries ?? []}
              loading={!agents}
              totalMs={agents?.total_elapsed_ms}
            />
          </Panel>
        )}

        {lens === "satellite" && satellite && (
          <Panel title="Satellite observations"
                 subtitle={`${satellite.observations.length} in record`}>
            <div
              className="well"
              style={{ padding: "var(--space-3)", marginBottom: "var(--space-3)",
                       borderLeft: "2px solid var(--provenance-verified)" }}
            >
              <Docket plain>Corroborative — survey trigger, not evidence</Docket>
              <p className="muted" style={{ fontSize: "var(--text-12)", margin: "8px 0 0",
                                            lineHeight: 1.55, maxWidth: "76ch" }}>
                {satellite.legal_note}
              </p>
            </div>

            {satellite.observations.length === 0 ? (
              <Notice heading="No satellite observation is scoped to this case type.">
                Satellite is scoped to illegal mining, land encroachment and illegal
                construction only.
              </Notice>
            ) : (
              <div className="ledger">
                {satellite.observations.map((o: any) => (
                  <div key={o.id} className="ledger-row"
                       style={{ gridTemplateColumns: "1fr auto" }}>
                    <div style={{ padding: "var(--space-2) 0", display: "grid", gap: 4 }}>
                      <span style={{ fontSize: "var(--text-13)" }}>
                        {o.change_type === "material_removed"
                          ? "Material removed — excavation or clearing"
                          : "Material added — construction or dumping"}
                        {" · "}
                        <span className="mono">{Math.round(o.change_area_sqm).toLocaleString()} m²</span>
                      </span>
                      <div style={{ display: "flex", gap: "var(--space-3)", flexWrap: "wrap" }}>
                        <Docket>{o.sensor}</Docket>
                        <Docket>{fmtDate(o.acquired_at)}</Docket>
                        <Docket>{o.resolution_m} m</Docket>
                        <Docket>{o.source_api}</Docket>
                        <Docket>sha256:{o.asset_sha256.slice(0, 12)}</Docket>
                      </div>
                    </div>
                    <span
                      aria-hidden="true"
                      style={{
                        width: 36, height: 22, alignSelf: "center",
                        border: "1px solid var(--geo-change)",
                        background: o.change_type === "material_removed"
                          ? "repeating-linear-gradient(45deg, var(--geo-change) 0 1px, transparent 1px 5px)"
                          : "color-mix(in srgb, var(--geo-change) 45%, transparent)",
                      }}
                    />
                  </div>
                ))}
              </div>
            )}
          </Panel>
        )}
      </div>
    </Shell>
  );
}
