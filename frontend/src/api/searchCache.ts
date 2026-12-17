// sessionStorage cache for search responses. Repeat searches are answered
// without the network, which matters on Render's free tier, where a cold start
// can take about 40 seconds. Entries expire after 10 minutes, so a reload does
// not keep old results for the rest of the tab's life. When the store is full,
// the oldest entries are dropped to make room for the new one.
//
// No Vite-only imports here, so `node --test` can run the cache logic directly.

export const SEARCH_CACHE_MS = 10 * 60 * 1000;
export const SEARCH_CACHE_PREFIX = "almanac:search:";

export type CacheStorage = Pick<Storage, "getItem" | "setItem"> & {
  removeItem?: (key: string) => void;
  length?: number;
  key?: (index: number) => string | null;
  [key: string]: any;
};

export interface SearchCacheOptions {
  /** Defaults to the browser's sessionStorage. */
  storage?: CacheStorage;
  now?: () => number;
  ttlMs?: number;
}

export interface ClearSearchCacheOptions {
  /** Defaults to the browser's sessionStorage. */
  storage?: CacheStorage;
}

/**
 * Removes all cached 'almanac:search:*' entries from storage.
 * Safe against blocked, missing, or throwing storage implementations.
 */
export function clearSearchCache(
  optsOrStorage?: ClearSearchCacheOptions | CacheStorage
): void {
  try {
    let storage: any = undefined;
    if (optsOrStorage) {
      if (
        typeof optsOrStorage === "object" &&
        optsOrStorage !== null &&
        "storage" in optsOrStorage &&
        !("getItem" in optsOrStorage && typeof (optsOrStorage as any).getItem === "function" && "removeItem" in optsOrStorage)
      ) {
        storage = (optsOrStorage as ClearSearchCacheOptions).storage;
      } else {
        storage = optsOrStorage;
      }
    } else if (typeof sessionStorage !== "undefined") {
      storage = sessionStorage;
    }

    if (!storage) return;

    const keysToRemove: string[] = [];

    if (typeof storage.length === "number" && typeof storage.key === "function") {
      for (let i = 0; i < storage.length; i++) {
        const k = storage.key(i);
        if (typeof k === "string" && k.startsWith(SEARCH_CACHE_PREFIX)) {
          keysToRemove.push(k);
        }
      }
    }

    if ("items" in storage && storage.items instanceof Map) {
      for (const k of storage.items.keys()) {
        if (typeof k === "string" && k.startsWith(SEARCH_CACHE_PREFIX)) {
          if (!keysToRemove.includes(k)) {
            keysToRemove.push(k);
          }
        }
      }
    }

    try {
      for (const k of Object.keys(storage)) {
        if (typeof k === "string" && k.startsWith(SEARCH_CACHE_PREFIX)) {
          if (!keysToRemove.includes(k)) {
            keysToRemove.push(k);
          }
        }
      }
    } catch {
      // Ignore Object.keys errors
    }

    for (const key of keysToRemove) {
      try {
        if (typeof storage.removeItem === "function") {
          storage.removeItem(key);
        } else if ("items" in storage && storage.items instanceof Map) {
          storage.items.delete(key);
        } else {
          delete storage[key];
        }
      } catch {
        // Individual key deletion failure should not abort the loop
      }
    }
  } catch {
    // Quota or storage security block: fail quietly
  }
}

/**
 * Returns the cached response for `key` while it is fresh. Otherwise calls
 * `load`, stores the result, and returns it. Storage failures (blocked,
 * full, or corrupt entries) fall through to `load`, so search never breaks.
 */
export async function cachedLoad<T>(
  key: string,
  load: () => Promise<T>,
  opts: SearchCacheOptions = {}
): Promise<T> {
  const hit = readFresh<T>(key, opts);
  if (hit !== undefined) return hit;
  const data = await load();
  writeEntry(key, data, opts);
  return data;
}

function readFresh<T>(key: string, opts: SearchCacheOptions): T | undefined {
  try {
    const storage = opts.storage ?? sessionStorage;
    const raw = storage.getItem(key);
    if (!raw) return undefined;
    const { at, data } = JSON.parse(raw) as { at: number; data?: T };
    const now = (opts.now ?? Date.now)();
    return data !== undefined && now - at < (opts.ttlMs ?? SEARCH_CACHE_MS) ? data : undefined;
  } catch {
    return undefined;
  }
}

function writeEntry<T>(key: string, data: T, opts: SearchCacheOptions): void {
  try {
    const storage = opts.storage ?? sessionStorage;
    const now = opts.now ?? Date.now;
    const value = JSON.stringify({ at: now(), data });
    try {
      storage.setItem(key, value);
      return;
    } catch {
      // Full or blocked. If full, make room below; if blocked, there is nothing to remove.
    }
    // A page of results is about 90 KB, so about 55 different searches fill the store.
    // Drop the oldest entries (expired ones are always the oldest) until the write fits.
    for (const victim of oldestFirst(storage)) {
      try {
        storage.removeItem?.(victim);
        storage.setItem(key, value);
        return;
      } catch {
        // Still full: remove the next one.
      }
    }
  } catch {
    // Storage blocked: the search still works without the cache.
  }
}

/** Search cache keys in `storage`, oldest first. Unreadable entries count as oldest. */
function oldestFirst(storage: CacheStorage): string[] {
  const found: { key: string; at: number }[] = [];
  try {
    const count = storage.length;
    if (typeof count !== "number" || typeof storage.key !== "function") return [];
    for (let i = 0; i < count; i++) {
      const k = storage.key(i);
      if (typeof k !== "string" || !k.startsWith(SEARCH_CACHE_PREFIX)) continue;
      let at = -Infinity;
      try {
        const parsed = JSON.parse(storage.getItem(k) ?? "") as { at?: unknown };
        if (typeof parsed.at === "number") at = parsed.at;
      } catch {
        // Corrupt entry: leave it as the oldest.
      }
      found.push({ key: k, at });
    }
  } catch {
    return [];
  }
  return found.sort((a, b) => a.at - b.at).map((e) => e.key);
}
