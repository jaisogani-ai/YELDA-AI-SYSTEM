/**
 * Routing that survives being opened from the filesystem.
 *
 * The portable build (YELDA_PORTABLE=1) is meant to be demonstrated by opening
 * index.html directly — no server, no hosting, no network. Under file:// an
 * absolute href like /ask resolves to the filesystem root and Next's client
 * router cannot pushState across it, so links have to become the sibling
 * document: ask.html. Everywhere else this is the identity function.
 */

export function isFileMode(): boolean {
  return typeof window !== "undefined" && window.location.protocol === "file:";
}

/** Rewrite an app route to a sibling .html file when running from disk. */
export function routeHref(route: string): string {
  if (!isFileMode()) return route;
  const [path, query] = route.split("?");
  const page = path === "/" ? "index" : path.replace(/^\//, "").replace(/\/$/, "");
  return `${page}.html${query ? `?${query}` : ""}`;
}
