import { test } from "node:test";
import assert from "node:assert/strict";
import {
  cachedLoad,
  clearSearchCache,
  SEARCH_CACHE_MS,
  SEARCH_CACHE_PREFIX,
  type SearchCacheOptions,
} from "./searchCache.ts";

class MemoryStorage {
  items = new Map<string, string>();
  getItem(key: string): string | null {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.items.set(key, value);
  }
  removeItem(key: string): void {
    this.items.delete(key);
  }
  key(index: number): string | null {
    return Array.from(this.items.keys())[index] ?? null;
  }
  get length(): number {
    return this.items.size;
  }
}

function setup(start = 1_000) {
  let clock = start;
  const storage = new MemoryStorage();
  const opts: SearchCacheOptions = { storage, now: () => clock };
  return {
    storage,
    opts,
    advance: (ms: number) => (clock += ms),
  };
}

function counting<T>(value: T) {
  const calls = { n: 0 };
  const load = async () => {
    calls.n += 1;
    return value;
  };
  return { load, calls };
}

test("miss: first request calls the network and stores the result", async () => {
  const { opts, storage } = setup();
  const { load, calls } = counting({ total: 3, items: ["a"] });

  const got = await cachedLoad("almanac:search:q=fractions", load, opts);

  assert.deepEqual(got, { total: 3, items: ["a"] });
  assert.equal(calls.n, 1);
  assert.ok(storage.getItem("almanac:search:q=fractions"), "entry written");
});

test("hit: a repeat query inside the TTL returns from storage without loading", async () => {
  const { opts, advance } = setup();
  const { load, calls } = counting({ total: 3, items: ["a"] });

  await cachedLoad("almanac:search:q=fractions", load, opts);
  advance(SEARCH_CACHE_MS - 1);
  const again = await cachedLoad("almanac:search:q=fractions", load, opts);

  assert.deepEqual(again, { total: 3, items: ["a"] });
  assert.equal(calls.n, 1, "load ran only for the first request");
});

test("expiry: an entry older than the TTL is fetched again", async () => {
  const { opts, advance } = setup();
  const { load, calls } = counting({ total: 3, items: [] });

  await cachedLoad("almanac:search:q=fractions", load, opts);
  advance(SEARCH_CACHE_MS);
  await cachedLoad("almanac:search:q=fractions", load, opts);

  assert.equal(calls.n, 2);
});

test("keys are separate: a different query is a miss", async () => {
  const { opts } = setup();
  const { load, calls } = counting({ total: 0, items: [] });

  await cachedLoad("almanac:search:q=fractions", load, opts);
  await cachedLoad("almanac:search:q=photosynthesis", load, opts);

  assert.equal(calls.n, 2);
});

test("corrupt entry: treated as a miss and replaced", async () => {
  const { opts, storage } = setup();
  storage.setItem("almanac:search:q=x", "{not json");
  const { load, calls } = counting({ total: 1, items: [] });

  const got = await cachedLoad("almanac:search:q=x", load, opts);

  assert.deepEqual(got, { total: 1, items: [] });
  assert.equal(calls.n, 1);
  const again = await cachedLoad("almanac:search:q=x", load, opts);
  assert.deepEqual(again, { total: 1, items: [] });
  assert.equal(calls.n, 1, "replacement entry is a hit");
});

test("blocked storage: reads and writes fail quietly and the search still works", async () => {
  const broken = {
    getItem() {
      throw new Error("SecurityError");
    },
    setItem() {
      throw new Error("QuotaExceededError");
    },
  };
  const { load, calls } = counting({ total: 2, items: [] });

  const got = await cachedLoad("almanac:search:q=x", load, { storage: broken });

  assert.deepEqual(got, { total: 2, items: [] });
  assert.equal(calls.n, 1);
});

test("clearSearchCache purges all matching cache keys and keeps others", () => {
  const { opts, storage } = setup();
  storage.setItem("almanac:search:q=fractions", JSON.stringify({ at: 1000, data: { total: 1 } }));
  storage.setItem("almanac:search:q=photosynthesis", JSON.stringify({ at: 1000, data: { total: 2 } }));
  storage.setItem("almanac:search:subject=Math&grade=3-5", JSON.stringify({ at: 1000, data: { total: 5 } }));
  storage.setItem("almanac:sort", "newest");
  storage.setItem("other:key", "keep-me");

  clearSearchCache(opts);

  assert.equal(storage.getItem("almanac:search:q=fractions"), null);
  assert.equal(storage.getItem("almanac:search:q=photosynthesis"), null);
  assert.equal(storage.getItem("almanac:search:subject=Math&grade=3-5"), null);
  assert.equal(storage.getItem("almanac:sort"), "newest");
  assert.equal(storage.getItem("other:key"), "keep-me");
});

test("clearSearchCache invalidates search cache so subsequent cachedLoad fetches fresh data", async () => {
  const { opts } = setup();
  let counter = 0;
  const load = async () => ({ version: ++counter });

  const first = await cachedLoad("almanac:search:q=test", load, opts);
  assert.equal(first.version, 1);

  const cached = await cachedLoad("almanac:search:q=test", load, opts);
  assert.equal(cached.version, 1);

  clearSearchCache(opts);

  const fresh = await cachedLoad("almanac:search:q=test", load, opts);
  assert.equal(fresh.version, 2);
});

test("clearSearchCache accepts storage directly", () => {
  const storage = new MemoryStorage();
  storage.setItem("almanac:search:q=science", JSON.stringify({ at: 1000, data: { total: 3 } }));
  storage.setItem("almanac:filters", "preset");

  clearSearchCache(storage);

  assert.equal(storage.getItem("almanac:search:q=science"), null);
  assert.equal(storage.getItem("almanac:filters"), "preset");
});

test("clearSearchCache handles throwing or blocked storage quietly", () => {
  const throwingStorage = {
    get length(): number {
      throw new Error("SecurityError: blocked");
    },
    removeItem() {
      throw new Error("SecurityError: blocked");
    },
    getItem() {
      return null;
    },
    setItem() {},
  };

  assert.doesNotThrow(() => clearSearchCache({ storage: throwingStorage }));
  assert.doesNotThrow(() => clearSearchCache(throwingStorage));
});

test("clearSearchCache executes safely when invoked with no arguments in node environment", () => {
  assert.doesNotThrow(() => clearSearchCache());
});

// --- full storage -----------------------------------------------------------
// A browser's sessionStorage holds about 5 million characters and throws when a
// write would pass that. Expired entries are never read again, so they must not
// be what fills it.

class LimitedStorage extends MemoryStorage {
  maxChars: number;
  constructor(maxChars: number) {
    super();
    this.maxChars = maxChars;
  }
  size(): number {
    let n = 0;
    for (const [k, v] of this.items) n += k.length + v.length;
    return n;
  }
  setItem(key: string, value: string): void {
    const old = this.items.get(key);
    const after = this.size() - (old === undefined ? 0 : key.length + old.length) + key.length + value.length;
    if (after > this.maxChars) throw new Error("QuotaExceededError");
    super.setItem(key, value);
  }
}

function entry(at: number, pad: number) {
  return JSON.stringify({ at, data: { pad: "x".repeat(pad) } });
}

test("full storage: expired entries are cleared so the new result is cached", async () => {
  const storage = new LimitedStorage(1_000);
  let clock = 1_000;
  const opts: SearchCacheOptions = { storage, now: () => clock };
  storage.setItem("almanac:search:q=old1", entry(clock, 300));
  storage.setItem("almanac:search:q=old2", entry(clock, 300));
  clock += SEARCH_CACHE_MS + 1;
  const { load, calls } = counting({ pad: "y".repeat(300) });

  await cachedLoad("almanac:search:q=new", load, opts);
  const again = await cachedLoad("almanac:search:q=new", load, opts);

  assert.deepEqual(again, { pad: "y".repeat(300) });
  assert.equal(calls.n, 1, "the second request was a hit, so the write went through");
  assert.equal(storage.getItem("almanac:search:q=old1"), null, "oldest expired entry was dropped");
});

test("full storage of fresh entries: the oldest goes first and newer ones stay", async () => {
  const storage = new LimitedStorage(1_000);
  let clock = 1_000;
  const opts: SearchCacheOptions = { storage, now: () => clock };
  storage.setItem("almanac:search:q=a", entry(clock, 300));
  storage.setItem("almanac:search:q=b", entry(clock + 1, 300));
  storage.setItem("almanac:search:q=c", entry(clock + 2, 100));
  clock += 10;
  const { load, calls } = counting({ pad: "z".repeat(300) });

  await cachedLoad("almanac:search:q=d", load, opts);
  await cachedLoad("almanac:search:q=d", load, opts);

  assert.equal(calls.n, 1);
  assert.equal(storage.getItem("almanac:search:q=a"), null, "oldest entry evicted");
  assert.ok(storage.getItem("almanac:search:q=b"), "newer entry kept");
  assert.ok(storage.getItem("almanac:search:q=c"), "newest entry kept");
});

test("full storage: keys that are not search cache entries are never removed", async () => {
  const storage = new LimitedStorage(700);
  let clock = 1_000;
  const opts: SearchCacheOptions = { storage, now: () => clock };
  storage.setItem("almanac:filters", "x".repeat(300));
  storage.setItem("almanac:search:q=old", entry(clock, 200));
  clock += SEARCH_CACHE_MS + 1;
  const { load } = counting({ pad: "w".repeat(200) });

  await cachedLoad("almanac:search:q=new", load, opts);

  assert.equal(storage.getItem("almanac:filters"), "x".repeat(300));
  assert.equal(storage.getItem("almanac:search:q=old"), null);
  assert.ok(storage.getItem("almanac:search:q=new"));
});

test("full storage: an entry too big for the store still returns the result and does not throw", async () => {
  const storage = new LimitedStorage(100);
  const opts: SearchCacheOptions = { storage, now: () => 1_000 };
  const { load } = counting({ pad: "v".repeat(500) });

  const got = await cachedLoad("almanac:search:q=huge", load, opts);

  assert.deepEqual(got, { pad: "v".repeat(500) });
});
