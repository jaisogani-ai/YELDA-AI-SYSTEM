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

export default {
  reactStrictMode: true,
  ...(isExport
    ? {
        output: "export",
        trailingSlash: true,
        images: { unoptimized: true },
        env: {
          // Catalyst serves functions under /server/<function_name>.
          NEXT_PUBLIC_API: process.env.NEXT_PUBLIC_API ?? "/server/yelda_api",
        },
      }
    : {}),
};
