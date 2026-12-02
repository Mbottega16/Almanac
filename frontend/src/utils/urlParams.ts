// Browse state in the address bar, so a search can be shared and the back button
// works. Pure functions: no React and no value imports from the API client.

import { EMPTY_FILTERS, isSortOption, type Filters } from "../api/filters";

export type Tab = "browse" | "studio" | "capture" | "stats";

const TABS: Tab[] = ["browse", "studio", "capture", "stats"];

/** Free-text and select filters that map one to one onto a URL parameter. */
const STRING_KEYS = [
  "q",
  "subject",
  "grade_band",
  "resource_type",
  "scope",
  "cost",
  "udl",
  "tag",
  "standard",
  "age",
  "credit_type",
] as const;

const DURATIONS = ["lt20", "period", "long"];

export function hasUrlState(search: string): boolean {
  const params = new URLSearchParams(search);
  return [...STRING_KEYS, "audience", "duration", "classReady", "sort", "tab"].some((k) =>
    params.has(k)
  );
}

export function parseTabFromUrl(search: string): Tab {
  const tab = new URLSearchParams(search).get("tab") as Tab | null;
  return tab && TABS.includes(tab) ? tab : "browse";
}

export function parseFiltersFromUrl(search: string, fallbackSort = EMPTY_FILTERS.sort): Filters {
  const params = new URLSearchParams(search);
  const filters: Filters = { ...EMPTY_FILTERS, sort: fallbackSort };
  for (const key of STRING_KEYS) filters[key] = params.get(key) ?? "";
  filters.audience = params.get("audience") === "educators" ? "educators" : "students";
  const duration = params.get("duration") ?? "";
  filters.duration = DURATIONS.includes(duration) ? duration : "";
  if (!/^\d{1,2}$/.test(filters.age)) filters.age = "";
  filters.classReady = params.get("classReady") === "true";
  const sort = params.get("sort");
  if (isSortOption(sort)) filters.sort = sort;
  return filters;
}

/** The query string for a view, with a leading "?" or "" for the plain page.
 *  `saved` is left out: bookmarks live in one browser, so a link can't carry them. */
export function buildSearch(tab: Tab, filters: Filters): string {
  const params = new URLSearchParams();
  if (tab !== "browse") {
    params.set("tab", tab);
  } else {
    if (filters.audience === "educators") params.set("audience", "educators");
    for (const key of STRING_KEYS) {
      const value = filters[key].trim();
      if (value) params.set(key, value);
    }
    if (filters.duration) params.set("duration", filters.duration);
    if (filters.classReady) params.set("classReady", "true");
    if (filters.sort && filters.sort !== "newest") params.set("sort", filters.sort);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

/** True when someone is still typing in a box that already had text. Those edits
 *  replace the history entry. Starting a search, or any other change, pushes one,
 *  so Back undoes one choice at a time. */
export function onlyTypingChanged(before: Filters, after: Filters): boolean {
  const keys = Object.keys({ ...before, ...after }) as (keyof Filters)[];
  const changed = keys.filter((k) => before[k] !== after[k]);
  return changed.length > 0 && changed.every((k) => (k === "q" || k === "age") && before[k] !== "");
}
