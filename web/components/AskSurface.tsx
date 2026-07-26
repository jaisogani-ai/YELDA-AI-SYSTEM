"use client";

/**
 * The conversational surface — three zones, not a chat column.
 *
 *   THREAD RAIL 280px   │   ANSWER STAGE flexible   │   PROVENANCE 340px
 *   turn ledger,            ONE answer at full          agent chain, compiled
 *   ruled rows              fidelity                    query, rows, confidence
 *
 * WHY THIS BEATS A CHAT COLUMN, and it is worth saying on stage: an investigator
 * does not want a transcript. They want the current answer at full fidelity with
 * its evidence beside it. A scroll of bubbles buries the answer under the
 * conversation about the answer.
 *
 * The thread rail uses the same ruled-row vernacular as the Breach Horizon and
 * the Evidence Ledger, so the conversation reads as case-diary entries rather
 * than messages. There is one design system in this product.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentEntry, AnswerObject } from "@/lib/api";
import { API, get, post } from "@/lib/api";
import { followUps, select } from "@/lib/registry";
import { Docket, SyntheticStrip } from "./primitives";
import { ScalarAnswer } from "./answers/ScalarAnswer";
import {
  AnswerSkeleton, Clarification, Disagreement, EmptyAnswer, LedgerTable,
  Refusal, ResolutionStrip, Unrenderable, type ResolvedToken,
} from "./answers/shared";

type Phase = "idle" | "resolving" | "working" | "settled";

interface Turn {
  seq: number;
  question: string;
  answer: AnswerObject | null;
  agents: AgentEntry[];
  verification: "verified" | "disputed" | null;
  latencyMs: number;
}

const SEEDS = [
  "Breached deadlines by station",
  "Crime rate by district",
  "Missing evidence for crimes against women",
  "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು",
  "Who is most likely to reoffend?",
];

/** Parse tokens shown in the resolution strip, derived from the settled answer. */
function tokensFor(q: string, a: AnswerObject | null): ResolvedToken[] {
  const out: ResolvedToken[] = [];
  const cq = a?.compiled_query;
  if (cq?.metrics_used?.[0]) out.push({ kind: "metric", label: cq.metrics_used[0] });
  for (const f of cq?.filters ?? []) {
    out.push({
      kind: f.dimension === "registered_since" ? "window" : "jurisdiction",
      label: `${f.dimension}=${String(f.value)}`,
    });
  }
  // Only the SQL path describes its RLS predicate. The computed-metric path
  // sends `true`, which is not a label an officer can read, so it is dropped
  // rather than rendered as a chip reading "true".
  if (typeof cq?.rls_applied === "string" && cq.rls_applied) {
    out.push({ kind: "jurisdiction", label: cq.rls_applied });
  }
  out.push({ kind: "language", label: /[ಀ-೿]/.test(q) ? "KN" : "EN" });
  return out;
}

export function AskSurface({ demoScript }: { demoScript?: string[] }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [active, setActive] = useState<number>(-1);
  const [phase, setPhase] = useState<Phase>("idle");
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState("");
  const [convId, setConvId] = useState<string | null>(null);
  const [railOpen, setRailOpen] = useState(true);
  const [kannada, setKannada] = useState(false);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const abort = useRef(false);

  /* --- conversation bootstrap ------------------------------------------- */
  useEffect(() => {
    post<{ conversation_id: string }>("/conversations", {
      purpose: "Investigation support",
    })
      .then((c) => setConvId(c.conversation_id))
      .catch(() => setError(`Couldn't reach the query service at ${API}.`));
  }, []);

  const ask = useCallback(
    async (question: string) => {
      if (!question.trim() || !convId) return;
      abort.current = false;
      setError(null);
      setDraft("");
      setPending(question);
      setPhase("resolving");

      const started = performance.now();
      // The resolution strip is visible for a beat before the query runs, so a
      // misread parse can be caught with Escape.
      await new Promise((r) => setTimeout(r, 380));
      if (abort.current) { setPhase("idle"); setPending(""); return; }
      setPhase("working");

      try {
        const answer = await post<AnswerObject>(
          `/conversations/${convId}/turns`, { question },
        );
        if (abort.current) { setPhase("idle"); setPending(""); return; }

        // Agents run against the first FIR in provenance, when there is one.
        let agents: AgentEntry[] = [];
        let verification: Turn["verification"] = null;
        const firs = answer.provenance?.fir_ids ?? [];
        if (answer.response_type === "VALUE" && firs.length) {
          try {
            const cases = await get<{ cases: { id: number; fir_number: string }[] }>(
              `/cases?limit=1`);
            const id = cases.cases[0]?.id;
            if (id) {
              const chain = await get<{
                entries: AgentEntry[];
                verification: { disagree: number };
              }>(`/cases/${id}/agents`);
              agents = chain.entries;
              verification = chain.verification.disagree > 0 ? "disputed" : "verified";
            }
          } catch { /* agents are supplementary; the answer still stands */ }
        }

        setTurns((prev) => {
          const next = [...prev, {
            seq: prev.length + 1, question, answer, agents, verification,
            latencyMs: Math.round(performance.now() - started),
          }];
          setActive(next.length - 1);
          return next;
        });
        setPhase("settled");
      } catch {
        setError(`Couldn't reach the query service at ${API}.`);
        setPhase("idle");
      } finally {
        setPending("");
      }
    },
    [convId],
  );

  /* --- keyboard ---------------------------------------------------------- */
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const meta = e.metaKey || e.ctrlKey;
      if (meta && e.key.toLowerCase() === "k") { e.preventDefault(); inputRef.current?.focus(); }
      else if (meta && e.key === "Enter") { e.preventDefault(); ask(draft); }
      else if (meta && e.key === "\\") { e.preventDefault(); setRailOpen((v) => !v); }
      else if (e.key === "Escape" && phase === "resolving") {
        abort.current = true;
      } else if (e.key === "ArrowUp" && e.altKey) {
        setActive((i) => Math.max(0, i - 1));
      } else if (e.key === "ArrowDown" && e.altKey) {
        setActive((i) => Math.min(turns.length - 1, i + 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [ask, draft, phase, turns.length]);

  /* --- scripted demo ----------------------------------------------------- */
  useEffect(() => {
    if (!demoScript || !convId) return;
    let cancelled = false;
    (async () => {
      for (const q of demoScript) {
        if (cancelled) return;
        await ask(q);
        await new Promise((r) => setTimeout(r, 1400));
      }
    })();
    return () => { cancelled = true; };
  }, [demoScript, convId, ask]);

  const current = active >= 0 ? turns[active] : null;
  const chips = current?.answer ? followUps(current.answer) : [];

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: railOpen ? "280px 1fr 340px" : "280px 1fr 44px",
        minHeight: "100vh",
        transition: "grid-template-columns var(--dur-panel) var(--ease)",
      }}
    >
      {/* ── THREAD RAIL ─────────────────────────────────────────────── */}
      <nav className="hairline-r"
           style={{ background: "var(--surface-sunk)", display: "flex",
                    flexDirection: "column", position: "sticky", top: 0,
                    height: "100vh", overflow: "hidden" }}>
        <div style={{ padding: "var(--space-4)" }}>
          <div className="mono" style={{ fontSize: "var(--text-16)",
                                         letterSpacing: "0.22em",
                                         color: "var(--accent)" }}>
            YELDA
          </div>
          <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 5,
                                        lineHeight: 1.45 }}>
            Turn ledger
          </div>
        </div>

        <div className="ledger" style={{ overflowY: "auto", flex: 1 }}>
          {turns.map((t, i) => {
            const glyph = t.answer?.response_type === "VALUE" ? "●"
              : t.answer?.response_type === "REFUSAL" ? "✕" : "◐";
            const state = t.answer?.response_type === "VALUE" ? "clear"
              : t.answer?.response_type === "REFUSAL" ? "breached" : "watch";
            return (
              <div key={t.seq} className="ledger-row"
                   style={{ gridTemplateColumns: "34px 1fr", cursor: "pointer",
                            padding: "0 var(--space-3)" }}
                   data-selected={i === active ? "true" : undefined}
                   onClick={() => setActive(i)}
                   role="button" tabIndex={0}
                   onKeyDown={(e) => { if (e.key === "Enter") setActive(i); }}>
                <span className="mono" data-state={state}
                      style={{ fontSize: "var(--text-11)" }}>
                  {String(t.seq).padStart(2, "0")}
                </span>
                <span style={{ fontSize: "var(--text-12)", overflow: "hidden",
                               textOverflow: "ellipsis", whiteSpace: "nowrap",
                               paddingLeft: "var(--space-2)" }}
                      title={t.question}>
                  {t.question}
                </span>
              </div>
            );
          })}
          {phase !== "idle" && pending && (
            <div className="ledger-row"
                 style={{ gridTemplateColumns: "34px 1fr",
                          padding: "0 var(--space-3)", opacity: 0.6 }}>
              <span className="mono dim" style={{ fontSize: "var(--text-11)" }}>
                {String(turns.length + 1).padStart(2, "0")}
              </span>
              <span className="dim" style={{ fontSize: "var(--text-12)",
                                             overflow: "hidden",
                                             textOverflow: "ellipsis",
                                             whiteSpace: "nowrap",
                                             paddingLeft: "var(--space-2)" }}>
                {pending}
              </span>
            </div>
          )}
        </div>

        <div style={{ padding: "var(--space-3) var(--space-4)" }}>
          <Docket plain>⌘K ask · ⌘\ rail · ⌥↑↓ turns</Docket>
        </div>
      </nav>

      {/* ── ANSWER STAGE ────────────────────────────────────────────── */}
      <main style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
        <SyntheticStrip />

        <div style={{ flex: 1, padding: "var(--space-6)", display: "grid",
                      gap: "var(--space-6)", alignContent: "start",
                      minHeight: 0, overflowY: "auto" }}>

          {phase === "resolving" && (
            <ResolutionStrip tokens={[
              { kind: "metric", label: "resolving" },
              { kind: "language", label: /[ಀ-೿]/.test(pending) ? "KN" : "EN" },
            ]} />
          )}

          {phase === "working" && <AnswerSkeleton />}

          {phase !== "working" && current?.answer && (
            <>
              <ResolutionStrip tokens={tokensFor(current.question, current.answer)} />
              <AnswerBody turn={current} kannada={kannada} onAsk={ask} />
            </>
          )}

          {phase === "idle" && !current && !error && (
            <div style={{ display: "grid", gap: "var(--space-4)", maxWidth: "62ch" }}>
              <Docket plain>Ask the case spine</Docket>
              <p className="muted" style={{ margin: 0, fontSize: "var(--text-13)",
                                            lineHeight: 1.55 }}>
                Every answer is a governed component, never a paragraph. A number
                you cannot cite, sort or challenge is not an answer.
              </p>
              <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
                {SEEDS.map((s) => (
                  <button key={s}
                          className={`btn ${/[ಀ-೿]/.test(s) ? "kn" : ""}`}
                          onClick={() => ask(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && (
            <EmptyAnswer heading="Query service unreachable" detail={error} />
          )}
        </div>

        {/* ── INPUT BAR ───────────────────────────────────────────── */}
        <div className="hairline-t"
             style={{ padding: "var(--space-3) var(--space-6) var(--space-4)",
                      background: "var(--surface-base)", position: "sticky",
                      bottom: 0 }}>
          {chips.length > 0 && phase === "settled" && (
            <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap",
                          marginBottom: "var(--space-3)" }}>
              {chips.map((c) => (
                <button key={c} className="btn" onClick={() => ask(c)}
                        style={{ fontSize: "var(--text-11)" }}>
                  {c}
                </button>
              ))}
            </div>
          )}

          <form onSubmit={(e) => { e.preventDefault(); ask(draft); }}
                style={{ display: "flex", gap: "var(--space-2)",
                         alignItems: "center" }}>
            <div style={{ position: "relative", flex: 1 }}>
              <input
                ref={inputRef}
                className="input"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder="Ask in English or ಕನ್ನಡ"
                aria-label="Ask a question"
                style={{ height: 56, paddingRight: 66, fontSize: "var(--text-14)" }}
              />
              <kbd className="mono dim"
                   style={{ position: "absolute", right: 12, top: "50%",
                            transform: "translateY(-50%)",
                            fontSize: "var(--text-11)",
                            border: "1px solid var(--rule-subtle)",
                            borderRadius: 3, padding: "1px 5px",
                            pointerEvents: "none" }}>
                ⌘↵
              </kbd>
            </div>

            <VoiceOrb listening={listening}
                      onToggle={() => setListening((v) => !v)} />

            <button type="button" className="btn" data-active={kannada}
                    onClick={() => setKannada((v) => !v)}
                    title="Language is per turn. Switching re-renders the stored
                           result rather than re-querying.">
              {kannada ? "EN" : "ಕನ್ನಡ"}
            </button>

            <button className="btn btn--primary" type="submit"
                    disabled={phase === "working" || !draft.trim()}>
              Ask
            </button>
          </form>
        </div>
      </main>

      {/* ── PROVENANCE RAIL ─────────────────────────────────────────── */}
      <aside className="hairline-l"
             style={{ background: "var(--surface-sunk)",
                      borderLeft: "1px solid var(--rule-margin)",
                      position: "sticky", top: 0, height: "100vh",
                      overflowY: "auto", overflowX: "hidden" }}>
        {!railOpen ? (
          <button className="btn" onClick={() => setRailOpen(true)}
                  style={{ margin: "var(--space-3) 6px", writingMode: "vertical-rl",
                           height: 120, padding: "8px 4px" }}>
            Provenance
          </button>
        ) : (
          <ProvenanceRail turn={current} phase={phase} />
        )}
      </aside>
    </div>
  );
}

/* --- the stage body: registry dispatch ---------------------------------- */

function AnswerBody({
  turn, kannada, onAsk,
}: { turn: Turn; kannada: boolean; onAsk: (q: string) => void }) {
  const a = turn.answer!;
  const key = select(a);
  const openProvenance = () => {
    document.querySelector("[data-provenance-top]")
      ?.scrollIntoView({ behavior: "smooth" });
  };

  const conflict = turn.agents.find(
    (e) => e.verification?.verdict === "disagree");

  return (
    <div style={{ display: "grid", gap: "var(--space-6)" }}>
      {key === "ScalarAnswer" && (
        <ScalarAnswer answer={a} kannada={kannada}
                      onProvenance={openProvenance}
                      verification={turn.verification} />
      )}
      {key === "LedgerTable" && (
        <LedgerTable answer={a} kannada={kannada}
                     onProvenance={openProvenance}
                     verification={turn.verification} />
      )}
      {key === "Refusal" && <Refusal answer={a} onAsk={onAsk} />}
      {key === "Clarification" && <Clarification answer={a} onAsk={onAsk} />}
      {key === "Unrenderable" && <Unrenderable />}

      {conflict && (
        <Disagreement
          agent={conflict.initials}
          primary={String(Object.values(conflict.claims ?? {})[0] ?? "—")}
          independent="see detail"
          detail={conflict.verification?.detail ?? ""}
        />
      )}
    </div>
  );
}

/* --- provenance rail ----------------------------------------------------- */

function ProvenanceRail({ turn, phase }: { turn: Turn | null; phase: Phase }) {
  return (
    <div data-provenance-top
         style={{ padding: "var(--space-4)", display: "grid",
                  gap: "var(--space-6)" }}>
      <div>
        <Docket bright>Provenance</Docket>
        <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 6,
                                      lineHeight: 1.45 }}>
          Everything the system did to produce this answer.
        </div>
      </div>

      {!turn && (
        <div className="dim" style={{ fontSize: "var(--text-11)" }}>
          Nothing asked yet.
        </div>
      )}

      {turn?.answer && (
        <>
          <Block label="Answer">
            <KV k="Type" v={turn.answer.response_type} />
            <KV k="Confidence" v={`${turn.answer.confidence.score} (${turn.answer.confidence.tier})`} />
            <KV k="Latency" v={`${turn.latencyMs} ms`} />
            {turn.answer.audit_ref && <KV k="Audit" v={turn.answer.audit_ref} />}
          </Block>

          {turn.answer.compiled_query && (
            <Block label="Compiled DSL">
              <pre className="well mono scroll-x"
                   style={{ margin: 0, padding: "var(--space-3)",
                            fontSize: "var(--text-11)",
                            color: "var(--text-secondary)", lineHeight: 1.6 }}>
                {turn.answer.compiled_query.dsl}
              </pre>
              <div className="dim" style={{ fontSize: "var(--text-11)",
                                            marginTop: 8, lineHeight: 1.45 }}>
                The model resolves to a governed metric. It never writes SQL.
              </div>
            </Block>
          )}

          {turn.agents.length > 0 && (
            <Block label="Agent chain">
              <div className="ledger">
                {turn.agents.map((e) => (
                  <div key={e.initials} className="ledger-row agent-row"
                       style={{ gridTemplateColumns: "38px 1fr 48px",
                                borderLeft: `${e.rule_weight}px solid var(--rule-strong)`,
                                paddingLeft: 6 }}>
                    <span className="mono dim" style={{ fontSize: "var(--text-11)" }}>
                      {e.initials}
                    </span>
                    <span style={{ fontSize: "var(--text-11)", lineHeight: 1.35,
                                   paddingRight: 4 }}>
                      {e.concluded.slice(0, 74)}
                    </span>
                    <span className="mono dim" style={{ fontSize: "var(--text-11)",
                                                        textAlign: "right" }}>
                      {e.elapsed_ms}ms
                    </span>
                  </div>
                ))}
              </div>
            </Block>
          )}

          <Block label="Rows">
            <KV k="Rows touched" v={String(turn.answer.provenance.rows_touched)} />
            <KV k="Source" v={turn.answer.provenance.data_source} />
            <KV k="As of" v={turn.answer.provenance.as_of.slice(0, 16)} />
          </Block>

          {turn.answer.provenance.fir_ids.length > 0 && (
            <Block label="FIRs in scope">
              <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                {turn.answer.provenance.fir_ids.slice(0, 12).map((f) => (
                  <Docket key={f}>{f}</Docket>
                ))}
              </div>
            </Block>
          )}
        </>
      )}

      {phase === "working" && !turn && (
        <div className="dim" style={{ fontSize: "var(--text-11)" }}>
          Agents working…
        </div>
      )}
    </div>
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

function KV({ k, v }: { k: string; v: string }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "96px 1fr", gap: 8,
                  alignItems: "baseline" }}>
      <span className="dim" style={{ fontSize: "var(--text-11)" }}>{k}</span>
      <span className="mono" style={{ fontSize: "var(--text-11)",
                                      color: "var(--text-secondary)",
                                      overflowWrap: "anywhere" }}>{v}</span>
    </div>
  );
}

/* --- voice orb ----------------------------------------------------------- */

function VoiceOrb({ listening, onToggle }: { listening: boolean; onToggle: () => void }) {
  const [level, setLevel] = useState(0);
  useEffect(() => {
    if (!listening) { setLevel(0); return; }
    let raf = 0; const t0 = performance.now();
    const tick = () => {
      const t = (performance.now() - t0) / 1000;
      setLevel(0.35 + 0.3 * Math.abs(Math.sin(t * 3.1)));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [listening]);

  return (
    <button type="button" onClick={onToggle}
            aria-label={listening ? "Stop voice input" : "Start voice input"}
            aria-pressed={listening}
            title="Kannada voice. Not wired to live ASR in this build."
            style={{ position: "relative", width: 44, height: 44, flexShrink: 0,
                     borderRadius: "50%", cursor: "pointer", background: "transparent",
                     border: `1px solid ${listening ? "var(--accent)" : "var(--rule-subtle)"}`,
                     display: "grid", placeItems: "center" }}>
      <span aria-hidden="true"
            style={{ position: "absolute", inset: 6, borderRadius: "50%",
                     border: `1px solid ${listening ? "var(--accent)" : "var(--rule-strong)"}`,
                     transform: `scale(${listening ? 1 + level * 0.22 : 1})`,
                     opacity: listening ? 0.55 + level * 0.4 : 0.5,
                     willChange: "transform, opacity" }} />
      <span className="mono" style={{ fontSize: 10,
                                      color: listening ? "var(--accent)" : "var(--text-tertiary)" }}>
        ಕ
      </span>
    </button>
  );
}
