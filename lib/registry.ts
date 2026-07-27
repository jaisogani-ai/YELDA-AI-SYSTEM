/**
 * The component registry — the agent's entire rendering vocabulary.
 *
 * STATIC GENERATIVE UI. The agent has no power to emit HTML, markdown, or prose
 * containing numbers. Its only move is to select one governed component from
 * this fixed set and hand it a typed payload. If no component fits the answer
 * shape, the correct behaviour is refusal, not improvisation.
 *
 * This is the accountability layer. A sentence saying "there were 47 dacoity
 * cases" cannot be checked, cited, sorted, or challenged. A ScalarAnswer
 * component carrying 47 + its unit + denominator + interval + compiled query +
 * FIR ids can be. The interface IS the audit trail.
 *
 * `select()` is pure: an AnswerObject in, a registry key out. It never renders.
 */

import type { AnswerObject } from "./api";

export type RegistryKey =
  | "ScalarAnswer"
  | "LedgerTable"
  | "Refusal"
  | "Clarification"
  | "Disagreement"
  | "Unrenderable";

/**
 * Choose the one component that may render this answer.
 *
 * The mapping is deliberately total and deliberately narrow: an answer shape
 * with no home returns "Unrenderable", which the stage renders as an honest
 * refusal rather than guessing.
 */
export function select(answer: AnswerObject): RegistryKey {
  if (answer.response_type === "REFUSAL") return "Refusal";
  if (answer.response_type === "CLARIFICATION") return "Clarification";

  const v = answer.value;
  if (!v) return "Unrenderable";
  if (v.kind === "scalar") return "ScalarAnswer";
  if (v.kind === "table") return "LedgerTable";
  return "Unrenderable";
}

/**
 * Follow-up queries derived from the answer SHAPE, not invented.
 *
 * Each is a real next query that clicking executes — this is how PS1 §1's
 * context-carrying is demonstrated without the officer typing a paragraph. The
 * chips are generated from what the answer actually is, so a scalar offers
 * "break down by station" and a grouped table offers "show only the top".
 */
export function followUps(answer: AnswerObject): string[] {
  if (answer.response_type !== "VALUE" || !answer.value) return [];
  const metric = answer.compiled_query?.metrics_used?.[0] ?? "";
  const grouped = (answer.value.columns?.length ?? 0) > 1;
  const out: string[] = [];

  if (!grouped) {
    out.push("break it down by station");
    out.push("break it down by district");
  } else {
    out.push("show only the top 5");
  }

  if (metric.startsWith("clocks") || metric.includes("at_risk")) {
    out.push("show only breaching in 7 days");
  }
  if (metric.startsWith("cases") || metric.startsWith("rate")) {
    out.push("for crimes against women only");
  }
  if (!metric.startsWith("rate")) {
    out.push("as a rate per 1,000 residents");
  }
  return out.slice(0, 3);
}
