"use client";

/**
 * Says so when the screen is being served from the bundled recording.
 *
 * The system's whole claim is that a figure is never shown without its
 * provenance. A recorded answer is still a real answer — it carries the
 * provenance the engines produced — but "recorded" is itself a fact about the
 * figure, so it is stated on screen rather than left to be discovered.
 */

import { useEffect, useState } from "react";
import { isSnapshot } from "@/lib/api";

export function SnapshotNote() {
  const [on, setOn] = useState(false);

  useEffect(() => {
    if (isSnapshot()) setOn(true);
    const listen = () => setOn(true);
    window.addEventListener("yelda:snapshot", listen);
    return () => window.removeEventListener("yelda:snapshot", listen);
  }, []);

  if (!on) return null;

  return (
    <div
      role="status"
      style={{
        padding: "var(--space-2) var(--space-4)",
        borderBottom: "1px solid var(--rule)",
        background: "var(--surface-2)",
        fontSize: "var(--text-13)",
        color: "var(--ink-2)",
      }}
    >
      <strong style={{ color: "var(--ink-1)", letterSpacing: "0.04em" }}>
        RECORDED
      </strong>{" "}
      The query service is not reachable, so these screens are replaying a
      recording of it. Figures and provenance are exactly what the engines
      returned; questions outside the recorded set are not answered.
    </div>
  );
}
