"use client";

/**
 * Application shell.
 *
 * The sidebar is a fallback; ⌘K is primary navigation. Density and stage mode
 * are persisted, because an officer who works nine hours a day in this thing
 * should not re-choose their row height every morning.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Docket } from "./primitives";
import { isFileMode, routeHref } from "@/lib/nav";
import { SnapshotNote } from "./SnapshotNote";

const NAV = [
  { href: "/", label: "Breach Horizon", hint: "S1" },
  { href: "/ask", label: "Ask", hint: "S0" },
  { href: "/audit", label: "Audit & Rules", hint: "S11" },
];

export function Shell({
  children, right,
}: { children: React.ReactNode; right?: React.ReactNode }) {
  const pathname = usePathname();
  const [density, setDensity] = useState("comfortable");
  const [fileMode, setFileMode] = useState(false);
  const [stage, setStage] = useState(false);

  useEffect(() => {
    setFileMode(isFileMode());
  }, []);

  useEffect(() => {
    setDensity(document.documentElement.dataset.density ?? "comfortable");
    setStage(document.documentElement.dataset.stage === "1");
  }, []);

  const applyDensity = (d: string) => {
    document.documentElement.dataset.density = d;
    localStorage.setItem("yelda-density", d);
    setDensity(d);
  };

  const toggleStage = () => {
    const next = !stage;
    if (next) document.documentElement.dataset.stage = "1";
    else delete document.documentElement.dataset.stage;
    setStage(next);
  };

  return (
    <div style={{ display: "grid", gridTemplateColumns: "var(--sidebar-w) 1fr",
                  minHeight: "100vh" }}>
      <nav
        className="hairline-r"
        style={{ background: "var(--surface-sunk)", padding: "var(--space-4)",
                 display: "flex", flexDirection: "column", gap: "var(--space-6)",
                 position: "sticky", top: 0, height: "100vh" }}
      >
        <div>
          <div
            className="mono"
            style={{ fontSize: "var(--text-16)", letterSpacing: "0.22em",
                     color: "var(--accent)" }}
          >
            YELDA
          </div>
          <div className="dim" style={{ fontSize: "var(--text-11)", marginTop: 5,
                                        lineHeight: 1.45 }}>
            AI Investigation OS<br />Karnataka State Police
          </div>
        </div>

        <div style={{ display: "grid", gap: 2 }}>
          {NAV.map((n) => {
            const active = pathname === n.href;
            // Opened from disk there is no router to hand the click to: the
            // browser has to load the sibling document itself.
            const NavLink = (fileMode ? "a" : Link) as typeof Link;
            return (
              <NavLink
                key={n.href}
                href={fileMode ? routeHref(n.href) : n.href}
                style={{
                  display: "flex", justifyContent: "space-between", alignItems: "center",
                  padding: "7px 9px", borderRadius: "var(--radius-button)",
                  color: active ? "var(--accent)" : "var(--text-secondary)",
                  background: active ? "var(--accent-wash)" : "transparent",
                  fontSize: "var(--text-13)",
                }}
              >
                {n.label}
                <Docket plain>{n.hint}</Docket>
              </NavLink>
            );
          })}
        </div>

        <div style={{ marginTop: "auto", display: "grid", gap: "var(--space-3)" }}>
          <div>
            <Docket plain>Density</Docket>
            <div style={{ display: "flex", gap: 4, marginTop: 6 }}>
              {["comfortable", "compact", "dense"].map((d) => (
                <button
                  key={d}
                  className="btn"
                  data-active={density === d}
                  onClick={() => applyDensity(d)}
                  style={{ padding: "4px 7px", fontSize: "var(--text-11)" }}
                >
                  {d[0].toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          <button className="btn" data-active={stage} onClick={toggleStage}>
            Stage mode {stage ? "on" : "off"}
          </button>
          <div className="dim" style={{ fontSize: "var(--text-11)", lineHeight: 1.45 }}>
            Near-black turns to mud on projectors. Stage mode lifts surface
            lightness and thickens hairlines.
          </div>
        </div>
      </nav>

      <main style={{ minWidth: 0, display: "flex", flexDirection: "column" }}>
        {right}
        <SnapshotNote />
        {children}
      </main>
    </div>
  );
}
