/**
 * Next.js config.
 *
 * CATALYST_EXPORT=1 switches to a static export for Catalyst Client hosting,
 * which serves files rather than running a Node server. The UI needs nothing
 * server-side — every dynamic surface already calls the FastAPI function
 * directly — so the only cost is that the dynamic route /case/[id] cannot be
 * pre-rendered. The exported build uses /case?id=N instead, which is a real
 * page in both modes rather than an export-only special case.
 *
 * @type {import('next').NextConfig}
 */
const isExport = process.env.CATALYST_EXPORT === "1";

/**
 * YELDA_PORTABLE=1 builds the demo to run from the filesystem — opened by
 * double-clicking index.html, with no server of any kind. That needs relative
 * asset paths, which in turn needs pages at the top level (`/ask.html`, not
 * `/ask/index.html`), because `./_next/…` resolves against the page's own
 * directory. The API is left unset so requests fail immediately and the
 * bundled recording answers instead.
 */
const isPortable = process.env.YELDA_PORTABLE === "1";

export default {
  reactStrictMode: true,

  // Nothing in this UI uses next/image — the only bitmaps are the README
  // screenshots, which are never served by the app. Left on, a Node deploy
  // builds an image-optimization function and pulls sharp's ~30 MB native
  // libvips over the network at build time; on Catalyst that download timed
  // out and failed the build for a function with no images to optimize.
  images: { unoptimized: true },

  ...(isPortable
    ? {
        output: "export",
        trailingSlash: false,
        assetPrefix: ".",
        env: { NEXT_PUBLIC_API: "" },
      }
    : {}),

  ...(isExport
    ? {
        output: "export",
        trailingSlash: true,
        env: {
          // Catalyst serves functions under /server/<function_name>.
          NEXT_PUBLIC_API: process.env.NEXT_PUBLIC_API ?? "/server/yelda_api",
        },
      }
    : {}),
};
