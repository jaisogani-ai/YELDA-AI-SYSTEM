import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "YELDA — AI Investigation OS",
  description:
    "Workflow-driven investigation OS for Karnataka State Police. Synthetic data.",
};

/**
 * Stage mode is applied before paint, from ?stage=1, so a projector demo never
 * flashes the dark-on-dark palette first. Density and grain preferences are
 * restored from localStorage in the same pass.
 */
const BOOT = `
(function () {
  try {
    var p = new URLSearchParams(location.search);
    if (p.get('stage') === '1') document.documentElement.dataset.stage = '1';
    var d = localStorage.getItem('yelda-density');
    if (d) document.documentElement.dataset.density = d;
    if (localStorage.getItem('yelda-grain') === 'off')
      document.documentElement.dataset.grain = 'off';
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // suppressHydrationWarning: the BOOT script below stamps data-stage,
    // data-density and data-grain onto <html> BEFORE React hydrates, so the
    // server markup and the client DOM legitimately differ on those attributes.
    // That is the point — the alternative is a visible flash of the wrong
    // palette on a projector. The suppression is scoped to this one element and
    // does not hide mismatches anywhere else in the tree.
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,400..650&family=JetBrains+Mono:wght@400;500&family=Noto+Sans+Kannada:wght@400;500&display=swap"
          rel="stylesheet"
        />
        <script dangerouslySetInnerHTML={{ __html: BOOT }} />
      </head>
      <body>
        <div className="grain" aria-hidden="true" />
        {children}
      </body>
    </html>
  );
}
