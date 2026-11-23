// LocalStorage bookmarking for resources.
// Persists saved resource IDs entirely in browser localStorage with zero backend spend.
// Safe against blocked storage, quota exceeded, or SSR/Node test environments.

export const BOOKMARKS_STORAGE_KEY = "almanac.bookmarks";
export const BOOKMARKS_FALLBACK_KEY = "almanac.saved";
export const BOOKMARKS_CHANGED_EVENT = "almanac:bookmarks-changed";

export type BookmarkStorage = Pick<Storage, "getItem" | "setItem">;

/**
 * Loads the array of saved resource IDs from localStorage.
 * Deduplicates, validates positive integers, and handles corrupted or throwing storage quietly.
 */
export function loadSavedResourceIds(
  storage?: Pick<Storage, "getItem">,
  key = BOOKMARKS_STORAGE_KEY
): number[] {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    if (!s) return [];
    const raw = s.getItem(key) ?? s.getItem(BOOKMARKS_FALLBACK_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const valid = parsed
      .map((x) => (typeof x === "string" ? parseInt(x, 10) : x))
      .filter((x): x is number => typeof x === "number" && Number.isInteger(x) && x > 0);
    return Array.from(new Set(valid));
  } catch {
    return [];
  }
}

/**
 * Serializes and saves the given resource IDs into localStorage.
 * Normalizes to unique positive integers, and dispatches a change event if in browser.
 */
export function saveSavedResourceIds(
  ids: Iterable<number>,
  storage?: Pick<Storage, "setItem">,
  key = BOOKMARKS_STORAGE_KEY
): void {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    if (!s) return;
    const clean = Array.from(new Set(ids)).filter(
      (x): x is number => typeof x === "number" && Number.isInteger(x) && x > 0
    );
    s.setItem(key, JSON.stringify(clean));
    if (typeof window !== "undefined" && typeof window.dispatchEvent === "function") {
      window.dispatchEvent(
        new CustomEvent(BOOKMARKS_CHANGED_EVENT, { detail: clean })
      );
    }
  } catch {
    // Quota exceeded, blocked or throwing storage
  }
}

/**
 * Checks whether a given resource ID is in the saved IDs set.
 */
export function isResourceSaved(
  id: number,
  savedIds: Iterable<number> | Set<number>
): boolean {
  if (savedIds instanceof Set) {
    return savedIds.has(id);
  }
  for (const item of savedIds) {
    if (item === id) return true;
  }
  return false;
}

/**
 * Toggles a resource ID in storage: if present, removes it; if absent, adds it.
 * Returns the new saved state and updated array of saved IDs.
 */
export function toggleSavedResourceId(
  id: number,
  storage?: Storage,
  key = BOOKMARKS_STORAGE_KEY
): { saved: boolean; ids: number[] } {
  const current = new Set(loadSavedResourceIds(storage, key));
  let saved = false;
  if (current.has(id)) {
    current.delete(id);
    saved = false;
  } else {
    current.add(id);
    saved = true;
  }
  const nextIds = Array.from(current);
  saveSavedResourceIds(nextIds, storage, key);
  return { saved, ids: nextIds };
}

/**
 * Pure filter function that filters a list of resources down to only those that are saved.
 */
export function filterBySaved<T extends { id: number }>(
  resources: T[],
  savedIds: Iterable<number> | Set<number>
): T[] {
  const set = savedIds instanceof Set ? savedIds : new Set(savedIds);
  return resources.filter((r) => set.has(r.id));
}

/**
 * Subscribes to bookmark changes from within the window or cross-tab storage events.
 * Returns an unsubscribe callback.
 */
export function onBookmarksChange(callback: (ids: number[]) => void): () => void {
  if (typeof window === "undefined") return () => {};

  const handleCustom = (e: Event) => {
    const detail = (e as CustomEvent<number[]>).detail;
    if (Array.isArray(detail)) {
      callback(detail);
    } else {
      callback(loadSavedResourceIds());
    }
  };

  const handleStorage = (e: StorageEvent) => {
    if (e.key === BOOKMARKS_STORAGE_KEY || e.key === BOOKMARKS_FALLBACK_KEY) {
      callback(loadSavedResourceIds());
    }
  };

  window.addEventListener(BOOKMARKS_CHANGED_EVENT, handleCustom);
  window.addEventListener("storage", handleStorage);

  return () => {
    window.removeEventListener(BOOKMARKS_CHANGED_EVENT, handleCustom);
    window.removeEventListener("storage", handleStorage);
  };
}
