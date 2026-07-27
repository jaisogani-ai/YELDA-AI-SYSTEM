/**
 * API client.
 *
 * Every payload that carries case data also carries `data_source`. The UI is
 * required to render it — see <SyntheticStrip/>. There is no code path that
 * displays a figure without it.
 */

/** Where the query service lives, resolved fresh on every call.
 *
 * `NEXT_PUBLIC_API` is inlined by Next at BUILD time, so a deployed bundle that
 * was built without it can never be corrected by changing an environment
 * variable — it needs a rebuild. That is a bad property for a hosted demo, so
 * an operator-set value in localStorage wins over it and can be typed into the
 * error panel at runtime. Precedence: operator override, then build-time
 * variable, then local development.
 */
export const API_OVERRIDE_KEY = "yelda.api";

export function apiBase(): string {
  if (typeof window !== "undefined") {
    const override = window.localStorage.getItem(API_OVERRIDE_KEY);
    if (override) return override.replace(/\/+$/, "");
  }
  return (process.env.NEXT_PUBLIC_API ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
}

/** Point the client at a query service. Empty string clears the override. */
export function setApiBase(url: string): void {
  if (typeof window === "undefined") return;
  const trimmed = url.trim().replace(/\/+$/, "");
  if (trimmed) window.localStorage.setItem(API_OVERRIDE_KEY, trimmed);
  else window.localStorage.removeItem(API_OVERRIDE_KEY);
}

export async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

/* --- shapes ------------------------------------------------------------- */

export type ClockState =
  | "clear" | "watch" | "urgent" | "breached" | "satisfied" | "pending_notification";

export const GLYPH: Record<string, string> = {
  clear: "○", watch: "◐", urgent: "●", breached: "✕",
  satisfied: "✓", pending_notification: "—",
  present: "○", missing: "✕", na: "—",
};

/** Text label alongside colour and glyph. Status is never colour alone. */
export const STATE_LABEL: Record<string, string> = {
  clear: "Clear", watch: "Watch", urgent: "Urgent", breached: "Breached",
  satisfied: "Filed", pending_notification: "Not yet in force",
};

export interface HorizonMark {
  rule_code: string; label: string; label_kn: string; statute_ref: string;
  due: string; statutory_due: string; state: ClockState; glyph: string;
  days_remaining: number; escalate_to: string | null;
}

export interface HorizonCase {
  fir_id: number; fir_number: string; station: string; station_kn: string;
  station_code: string; sections: string; marks: HorizonMark[];
}

export interface Horizon {
  as_of: string; window_days: number; cases: HorizonCase[];
  case_count: number; mark_count: number; data_source: string;
}

export interface AnswerObject {
  answer_id: string;
  response_type: "VALUE" | "REFUSAL" | "CLARIFICATION";
  value: {
    kind: string; unit: string; label: string; label_kn: string;
    data: unknown; row_count: number; row_cap_applied: boolean;
    columns?: string[];
  } | null;
  compiled_query: {
    dsl: string; sql_shape: string; param_count: number;
    metrics_used: string[]; group_by: string[];
    // Surfaced so a conversation can carry the previous turn's filters into the
    // next one — see the compiled payload in api/yelda/answer/builder.py.
    filters: {
      dimension: string; operator: string;
      value: string | number | boolean | null; source_phrase: string;
    }[];
    row_cap: number; rls_applied: string;
    semantic_version: string;
  } | null;
  provenance: {
    fir_ids: string[]; fir_ids_truncated: boolean; tables_touched: string[];
    rows_touched: number; as_of: string; data_source: string;
    semantic_version: string; metric_owner: string | null;
  };
  confidence: { score: number; tier: string; basis: string };
  refusal: {
    reason_code: string; explanation: string; matched_phrase: string | null;
    nearest_answerable: string[];
  } | null;
  clarification: {
    reason_code: string; question: string;
    question_en: string; question_kn: string;
    options: string[]; matched_phrase: string | null;
  } | null;
  caveat: string;
  audit_ref: string | null;
  response_hash: string;
  latency_ms: number;
  alternatives: { metric: string; label: string; score: number }[];
}

export interface Gap {
  artefact_code: string; label: string; label_kn: string; statute_ref: string;
  owner: string; note: string | null; days_outstanding: number;
  notification_status: string;
}

export interface EvidenceReport {
  fir_id: number; fir_number: string; station: string; district: string;
  offence_class: string; registered_at: string; age_days: number;
  required_count: number; present_count: number; missing_count: number;
  missing: Gap[];
  present: { artefact_code: string; label: string; statute_ref: string;
             collected_at: string; sha256: string | null }[];
  pending_notification: { artefact_code: string; label: string; statute_ref: string;
                          notification_status: string; note: string | null }[];
  not_applicable: { artefact_code: string; label: string; statute_ref: string;
                    reason: string }[];
  station_context: { sanctioned_strength: number; actual_strength: number;
                     vacancy_rate_pct: number };
  disclaimer: string; data_source: string;
}

export interface AgentEntry {
  initials: string; name: string; step: string; read: string;
  concluded: string; citation: string; elapsed_ms: number;
  rule_weight: number; status: string; finding_count: number;
  // What VER re-derived the entry from, and what it concluded. `verification`
  // is null only while a chain is still being assembled.
  claims: Record<string, unknown>;
  tool_calls: Record<string, unknown>[];
  contract: Record<string, unknown>;
  verification: {
    verdict: "agree" | "disagree" | "cannot-verify"; detail: string;
  } | null;
}

export function fmtDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function fmtDay(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}
