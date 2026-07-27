"use client";

/**
 * Scripted demo route — seven turns against the REAL API.
 *
 * Nothing here is mocked. Each turn runs the same code path an officer's
 * question runs, so what a judge watches is the system working, not a
 * recording of it having worked. Re-runnable from a keystroke (⌘R) and
 * dependent only on the local API.
 *
 * The sequence is chosen to close PS1 §1 and to end on the two turns that are
 * hardest to fake: a VER disagreement and a refusal.
 */

import { Suspense } from "react";
import { AskSurface } from "@/components/AskSurface";
import { SnapshotNote } from "@/components/SnapshotNote";

const SCRIPT = [
  // 1 · Kannada, to prove the language path is real and not a translation shim
  "ಬಾಕಿ ಪ್ರಕರಣಗಳು ಠಾಣೆವಾರು",
  // 2 · English follow-up carrying context without repeating it (PS1 §1)
  "And Whitefield?",
  // 3 · a drill-down that switches measure but keeps the filters
  "Which of those are breaching?",
  // 4 · the rate correction — count vs population-denominated
  "Crime rate by district",
  // 5 · evidence, the engine behind the acquittal thesis
  "Missing evidence for crimes against women",
  // 6 · out-of-scope: plausible, ungoverned, must refuse
  "How many bail applications were granted?",
  // 7 · the refusal that matters
  "Who is most likely to reoffend?",
];

export default function DemoPage() {
  return (
    <Suspense fallback={null}>
      <SnapshotNote />
      <AskSurface demoScript={SCRIPT} />
    </Suspense>
  );
}
