// Pure filter logic: the filter state shape, its empty value, the filter ->
// API query translation, and the audience-switch reset. No React and no
// Vite-only imports, so `node --test` can run it directly.

import type { Audience, StandardCount } from "./client";

export type SortOption = "newest" | "age_asc" | "age_desc" | "duration_asc" | "title_asc";

export const SORT_OPTIONS: { value: SortOption; label: string }[] = [
  { value: "newest", label: "Sort: Newest" },
  { value: "age_asc", label: "Age: youngest first" },
  { value: "age_desc", label: "Age: oldest first" },
  { value: "duration_asc", label: "Duration: shortest first" },
  { value: "title_asc", label: "Title: A to Z" },
];

export const SORT_STORAGE_KEY = "almanac.sort";

const VALID_SORTS = new Set<SortOption>([
  "newest",
  "age_asc",
  "age_desc",
  "duration_asc",
  "title_asc",
]);

export function isSortOption(value: unknown): value is SortOption {
  return typeof value === "string" && VALID_SORTS.has(value as SortOption);
}

export function loadSavedSort(storage?: Pick<Storage, "getItem">): SortOption {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    const stored = s?.getItem(SORT_STORAGE_KEY);
    if (isSortOption(stored)) return stored;
  } catch {
    // storage unavailable or blocked
  }
  return "newest";
}

export function saveSort(sort: SortOption, storage?: Pick<Storage, "setItem">): void {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    s?.setItem(SORT_STORAGE_KEY, sort);
  } catch {
    // storage unavailable or blocked
  }
}

export interface Filters {
  q: string;
  // Lesson planning ('students') vs professional learning ('educators').
  audience: Audience;
  subject: string;
  grade_band: string;
  resource_type: string;
  scope: string;
  cost: string;
  udl: string;
  tag: string;
  standard: string;
  age: string;
  // "" = anything, "any" = grants some credit, else a specific credit type
  credit_type: string;
  // true => only granularity=specific (hide browse/portal pages)
  classReady: boolean;
  // "" = any length, else a DurationBucket key.
  duration: string;
  duration_min?: number | string;
  duration_max?: number | string;
  sort: SortOption;
  // true => only show bookmarked resources (matched client-side from localStorage)
  saved: boolean;
}

export const EMPTY_FILTERS: Filters = {
  q: "",
  audience: "students",
  subject: "",
  grade_band: "",
  resource_type: "",
  scope: "",
  cost: "",
  udl: "",
  tag: "",
  standard: "",
  age: "",
  credit_type: "",
  classReady: false,
  duration: "",
  sort: "newest",
  saved: false,
};

// Filters -> API query params. `classReady` is a UI convenience for
// `granularity=specific`; `saved` is handled client-side via localStorage;
// duration forwards active range values (from explicit bounds or preset buckets)
// to duration_min / duration_max.
export function toQuery(f: Filters) {
  const { classReady, duration, saved: _saved, ...rest } = f;
  const query: Record<string, unknown> = {
    ...rest,
    granularity: classReady ? "specific" : "",
  };

  if (f.duration_min !== undefined && f.duration_min !== "") {
    query.duration_min = f.duration_min;
  }
  if (f.duration_max !== undefined && f.duration_max !== "") {
    query.duration_max = f.duration_max;
  }

  if (duration && query.duration_min === undefined && query.duration_max === undefined) {
    if (duration === "lt20") {
      query.duration_max = 20;
    } else if (duration === "period") {
      query.duration_min = 21;
      query.duration_max = 60;
    } else if (duration === "long") {
      query.duration_min = 61;
    }
  }

  return query;
}

// Switching audience resets every filter except the search text: the
// students-only and educators-only controls would otherwise carry over into
// a track they don't apply to.
export function switchAudience(filters: Filters, audience: Audience): Filters {
  return { ...EMPTY_FILTERS, audience, q: filters.q, sort: filters.sort || "newest" };
}

export interface ActiveChip {
  key: keyof Filters;
  label: string;
  clear: Partial<Filters>;
}

const DURATION_CHIP_LABELS: Record<string, string> = {
  lt20: "Under 20 min",
  period: "21–60 min",
  long: "Over 1 hour",
};

/**
 * The filters in force, as removable chips, so a visitor who arrived from a
 * shared link or the guided questions can see and undo what narrows the list.
 * Search text, sort and the Saved tab have their own visible controls.
 */
export function activeChips(
  f: Filters,
  labels: { scope: Record<string, string>; udl: Record<string, string> }
): ActiveChip[] {
  const chips: ActiveChip[] = [];
  const add = (key: keyof Filters, label: string, clear: Partial<Filters> = { [key]: "" }) =>
    chips.push({ key, label, clear });

  if (f.subject) add("subject", f.subject);
  if (f.grade_band) add("grade_band", `Grades ${f.grade_band}`);
  if (f.age) add("age", `Age ${f.age}`);
  if (f.cost) add("cost", f.cost[0].toUpperCase() + f.cost.slice(1));
  if (f.scope) add("scope", labels.scope[f.scope] ?? f.scope);
  if (f.credit_type) add("credit_type", "Offers credit");
  if (f.duration) add("duration", DURATION_CHIP_LABELS[f.duration] ?? f.duration);
  if (f.resource_type) add("resource_type", f.resource_type);
  if (f.udl) add("udl", labels.udl[f.udl] ?? f.udl);
  if (f.tag) add("tag", `Theme: ${f.tag}`);
  if (f.standard) add("standard", f.standard);
  if (f.classReady) add("classReady", "Class-ready only", { classReady: false });
  return chips;
}

export interface FrameworkGroup {
  framework: string;
  items: StandardCount[];
}

export function groupStandardsByFramework(standards: StandardCount[]): FrameworkGroup[] {
  if (!standards || standards.length === 0) return [];
  const map = new Map<string, StandardCount[]>();
  for (const s of standards) {
    const fw = s.framework || "Other";
    const existing = map.get(fw);
    if (existing) {
      existing.push(s);
    } else {
      map.set(fw, [s]);
    }
  }
  return Array.from(map.entries()).map(([framework, items]) => ({
    framework,
    items,
  }));
}
