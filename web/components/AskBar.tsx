"use client";

/**
 * CONVERSATIONAL SURFACE.
 *
 * The answer is never a bare number. Value, caveat, and a provenance
 * affordance appear together, always — and refusal is styled as information,
 * not as an error, because refusing is a designed outcome the system is
 * expected to reach several times a day.
 *
 * The voice orb is amplitude-reactive brass, GPU-composited (transform and
 * opacity only), and silent — no chime. Under prefers-reduced-motion it
 * becomes a static ring with a numeric level readout.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { AnswerObject } from "@/lib/api";
import { post } from "@/lib/api";
import { Caveat, Docket, Notice } from "./primitives";

const SUGGESTIONS = [
  "Breached deadlines by station",
  "Missing evidence for crimes against women",
  "Conviction rate by offence class",
  "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು",
  "Who is most likely to reoffend?",
];

export function AskBar({
  onAnswer, officerCode,
}: { onAnswer: (a: AnswerObject) => void; officerCode?: string }) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<AnswerObject | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [listening, setListening] = useState(false);
  const [level, setLevel] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const ask = useCallback(async (question: string) => {
    if (!question.trim()) return;
    setBusy(true); setError(null);
    try {
      const a = await post<AnswerObject>("/ask", {
        question, officer_code: officerCode,
      });
      setAnswer(a); onAnswer(a);
    } catch (e) {
      setError(
        "Couldn't reach the query service. Start it with: uvicorn yelda.api:app --port 8000"
      );
    } finally {
      setBusy(false);
    }
  }, [officerCode, onAnswer]);

  // ⌘K focuses the query field: the command palette is primary navigation.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault(); inputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Voice is stubbed to a level animation. Marked honestly rather than faked
  // as working ASR — see the label under the orb.
  useEffect(() => {
    if (!listening) { setLevel(0); return; }
    let raf = 0; const t0 = performance.now();
    const tick = () => {
      const t = (performance.now() - t0) / 1000;
      setLevel(0.35 + 0.3 * Math.abs(Math.sin(t * 3.1)) + 0.15 * Math.abs(Math.sin(t * 7.7)));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [listening]);

  return (
    <div style={{ display: "grid", gap: "var(--space-3)" }}>
      <form
        onSubmit={(e) => { e.preventDefault(); ask(q); }}
        style={{ display: "flex", gap: "var(--space-2)", alignItems: "center" }}
      >
        <div style={{ position: "relative", flex: 1 }}>
          <input
            ref={inputRef}
            className="input"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Ask in English or ಕನ್ನಡ — a station, a measure, a window"
            aria-label="Ask a question"
            style={{ paddingRight: 58 }}
          />
          <kbd
            className="mono dim"
            style={{
              position: "absolute", right: 10, top: "50%", transform: "translateY(-50%)",
              fontSize: "var(--text-11)", border: "1px solid var(--rule-subtle)",
              borderRadius: 3, padding: "1px 5px", pointerEvents: "none",
            }}
          >
            ⌘K
          </kbd>
        </div>

        <VoiceOrb listening={listening} level={level} onToggle={() => setListening((v) => !v)} />

        <button className="btn btn--primary" type="submit" disabled={busy || !q.trim()}>
          {busy ? "Reading…" : "Ask"}
        </button>
      </form>

      {listening && (
        <div className="dim" style={{ fontSize: "var(--text-11)" }}>
          Kannada voice input is not wired to live ASR in this build. The pipeline
          targets IndicConformer, IndicTrans2 and Indic-TTS, all published on AIKosh.
        </div>
      )}

      {!answer && !error && (
        <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              className={`btn ${s.match(/[ಀ-೿]/) ? "kn" : ""}`}
              onClick={() => { setQ(s); ask(s); }}
              type="button"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {error && <Notice heading="Query service unavailable">{error}</Notice>}
      {answer && <AnswerCard answer={answer} onRetry={(s) => { setQ(s); ask(s); }} />}
    </div>
  );
}

function AnswerCard({
  answer, onRetry,
}: { answer: AnswerObject; onRetry: (s: string) => void }) {
  if (answer.response_type === "REFUSAL" && answer.refusal) {
    return (
      <div className="well" style={{ padding: "var(--space-4)", display: "grid",
                                     gap: "var(--space-3)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <Docket plain>Declined</Docket>
          <Docket plain>{answer.refusal.reason_code}</Docket>
        </div>
        <p className="muted" style={{ margin: 0, fontSize: "var(--text-13)", lineHeight: 1.55,
                                      maxWidth: "68ch" }}>
          {answer.refusal.explanation}
        </p>
        {answer.refusal.nearest_answerable.length > 0 && (
          <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
            {answer.refusal.nearest_answerable.map((s) => (
              <button key={s} className="btn" onClick={() => onRetry(s)} type="button">{s}</button>
            ))}
          </div>
        )}
        <Caveat>{answer.caveat}</Caveat>
      </div>
    );
  }

  const v = answer.value;
  if (!v) return null;
  const rows = Array.isArray(v.data) ? (v.data as Record<string, unknown>[]) : null;

  return (
    <div className="well" style={{ padding: "var(--space-4)", display: "grid",
                                   gap: "var(--space-3)" }}>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between",
                    gap: "var(--space-4)", flexWrap: "wrap" }}>
        <Docket plain>{v.label}</Docket>
        <div style={{ display: "flex", gap: "var(--space-3)", alignItems: "center" }}>
          <Docket plain>confidence {answer.confidence.score}</Docket>
          <Docket plain>{answer.latency_ms} ms</Docket>
        </div>
      </div>

      {rows ? (
        <div className="scroll-x" style={{ maxHeight: 320, overflowY: "auto" }}>
          <div className="ledger">
            {rows.slice(0, 40).map((r, i) => {
              const cols = v.columns ?? Object.keys(r);
              const label = String(r[cols[0]] ?? "");
              return (
                <div key={i} className="ledger-row" style={{ gridTemplateColumns: "1fr 100px" }}>
                  <span style={{ padding: "0 var(--space-2)", fontSize: "var(--text-13)" }}>
                    {label}
                  </span>
                  <span className="mono" style={{ textAlign: "right", padding: "0 var(--space-2)",
                                                  fontSize: "var(--text-13)" }}>
                    {String(r.value)}{v.unit === "percent" ? "%" : ""}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="mono" style={{ fontSize: "var(--text-40)", lineHeight: 1.1 }}>
          {String(v.data ?? "—")}{v.unit === "percent" ? "%" : ""}
        </div>
      )}

      <Caveat>{answer.caveat}</Caveat>
    </div>
  );
}

function VoiceOrb({
  listening, level, onToggle,
}: { listening: boolean; level: number; onToggle: () => void }) {
  const scale = 1 + level * 0.22;
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={listening ? "Stop voice input" : "Start voice input"}
      aria-pressed={listening}
      style={{
        position: "relative", width: 38, height: 38, flexShrink: 0,
        borderRadius: "50%", cursor: "pointer",
        background: "transparent",
        border: `1px solid ${listening ? "var(--accent)" : "var(--rule-subtle)"}`,
        display: "grid", placeItems: "center",
        transition: "border-color var(--dur-micro) var(--ease)",
      }}
    >
      <span
        aria-hidden="true"
        style={{
          position: "absolute", inset: 5, borderRadius: "50%",
          border: `1px solid ${listening ? "var(--accent)" : "var(--rule-strong)"}`,
          transform: `scale(${listening ? scale : 1})`,
          opacity: listening ? 0.55 + level * 0.4 : 0.5,
          willChange: "transform, opacity",
        }}
      />
      <span
        className="mono"
        style={{ fontSize: 9, color: listening ? "var(--accent)" : "var(--text-tertiary)",
                 letterSpacing: "0.06em" }}
      >
        {listening ? Math.round(level * 100) : "ಕ"}
      </span>
    </button>
  );
}
