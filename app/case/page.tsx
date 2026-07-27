"use client";

/**
 * Query-string case route: /case?id=275
 *
 * Exists because Catalyst Client hosting serves static files, and a static
 * export cannot pre-render /case/[id] for case IDs that do not exist until an
 * officer registers them. This page reads the id at runtime instead.
 *
 * It is a real route in both modes, not an export-only shim — so what a
 * reviewer sees deployed is what was tested locally.
 */

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import CaseDetail from "../../components/CaseDetail";
import { Shell } from "@/components/Shell";
import { Notice, SyntheticStrip } from "@/components/primitives";

function CaseFromQuery() {
  const id = useSearchParams().get("id");
  if (!id) {
    return (
      <Shell right={<SyntheticStrip />}>
        <div style={{ padding: "var(--space-6)" }}>
          <Notice heading="No case selected.">
            Open a case from the Breach Horizon, or add <code>?id=</code> with an
            FIR record id.
          </Notice>
        </div>
      </Shell>
    );
  }
  return <CaseDetail id={id} />;
}

export default function CaseQueryPage() {
  return (
    <Suspense fallback={null}>
      <CaseFromQuery />
    </Suspense>
  );
}
