// Pure helper for identifying Almanac Original resources by their URL scheme.
// Kept free of Vite-only or browser-only dependencies so node:test can run it directly.

export function isAlmanacOriginal(link: string | null | undefined): boolean {
  return typeof link === "string" && link.startsWith("almanac-original://");
}
