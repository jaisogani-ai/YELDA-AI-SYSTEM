"use client";

/**
 * Point a deployed client at its query service, without a rebuild.
 *
 * The API address is normally compiled in from NEXT_PUBLIC_API. When that was
 * missing at build time the deployed bundle is stranded — it will keep calling
 * localhost no matter what the hosting console says — and the only recovery is
 * another build. This panel is the escape hatch: paste the function URL, it is
 * stored in localStorage, and every subsequent request uses it.
 */

import { useState } from "react";
import { apiBase, setApiBase } from "@/lib/api";

export function ApiSetup() {
  const [url, setUrl] = useState("");
  const [saved, setSaved] = useState(false);

  const save = () => {
    if (!url.trim()) return;
    setApiBase(url);
    setSaved(true);
    window.location.reload();
  };

  return (
    <div style={{ display: "grid", gap: "var(--space-2)", marginTop: "var(--space-3)" }}>
      <label htmlFor="api-url" style={{ fontSize: "var(--text-13)", color: "var(--ink-2)" }}>
        Query service URL — the deployed <code className="mono">yelda_api</code> function,
        ending in <code className="mono">/server/yelda_api</code>
      </label>
      <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
        <input
          id="api-url"
          className="mono"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") save(); }}
          placeholder="https://<project>.catalystserverless.in/server/yelda_api"
          spellCheck={false}
          style={{
            flex: "1 1 32ch", minWidth: 0, padding: "var(--space-2)",
            background: "var(--surface-2)", color: "var(--ink-1)",
            border: "1px solid var(--rule-strong)", borderRadius: 2,
            fontSize: "var(--text-13)",
          }}
        />
        <button className="btn" onClick={save} disabled={!url.trim()}>
          {saved ? "Saved" : "Connect"}
        </button>
      </div>
      <p style={{ margin: 0, fontSize: "var(--text-13)", color: "var(--ink-3)" }}>
        Currently calling <code className="mono">{apiBase()}</code>. Stored in this
        browser only; it does not change what the next deploy builds.
      </p>
    </div>
  );
}
