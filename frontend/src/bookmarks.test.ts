import { test } from "node:test";
import assert from "node:assert/strict";
import {
  BOOKMARKS_STORAGE_KEY,
  BOOKMARKS_FALLBACK_KEY,
  BOOKMARKS_CHANGED_EVENT,
  filterBySaved,
  isResourceSaved,
  loadSavedResourceIds,
  onBookmarksChange,
  saveSavedResourceIds,
  toggleSavedResourceId,
} from "./bookmarks.ts";

function createMemoryStorage(initial: Record<string, string> = {}) {
  const store = new Map<string, string>(Object.entries(initial));
  return {
    getItem(key: string) {
      return store.get(key) ?? null;
    },
    setItem(key: string, value: string) {
      store.set(key, value);
    },
    removeItem(key: string) {
      store.delete(key);
    },
    clear() {
      store.clear();
    },
    get size() {
      return store.size;
    },
  };
}

function createThrowingStorage() {
  return {
    getItem() {
      throw new Error("QuotaExceeded or SecurityError: storage blocked");
    },
    setItem() {
      throw new Error("QuotaExceeded or SecurityError: storage blocked");
    },
  };
}

// Minimal mock resources for testing filtering behavior
const mockResources = [
  { id: 10, title: "Fractions Intro", subject: "Math" },
  { id: 25, title: "Photosynthesis Sim", subject: "Science" },
  { id: 42, title: "Civil War Primary Sources", subject: "Social Studies" },
  { id: 99, title: "Python Basics", subject: "CS / STEM" },
];

test("loadSavedResourceIds returns empty array when storage is empty", () => {
  const storage = createMemoryStorage();
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, []);
});

test("loadSavedResourceIds loads and parses valid JSON array of numbers", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify([10, 42, 99]),
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, [10, 42, 99]);
});

test("loadSavedResourceIds deduplicates IDs and converts numeric strings", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify([10, "25", 10, "42", 25]),
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, [10, 25, 42]);
});

test("loadSavedResourceIds filters out non-integers, non-numbers, negative numbers, and zeros", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify([10, -5, 0, 3.14, "invalid", null, undefined, {}, []]),
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, [10]);
});

test("loadSavedResourceIds falls back to BOOKMARKS_FALLBACK_KEY if main key is absent", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_FALLBACK_KEY]: JSON.stringify([7, 14, 21]),
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, [7, 14, 21]);
});

test("loadSavedResourceIds handles corrupt JSON gracefully without throwing", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: "{not valid json",
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, []);
});

test("loadSavedResourceIds handles non-array JSON payload gracefully", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify({ id: 10 }),
  });
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, []);
});

test("loadSavedResourceIds handles throwing storage gracefully", () => {
  const storage = createThrowingStorage();
  const ids = loadSavedResourceIds(storage);
  assert.deepEqual(ids, []);
});

test("saveSavedResourceIds serializes unique positive integers to JSON", () => {
  const storage = createMemoryStorage();
  saveSavedResourceIds([10, 25, 10, 42], storage);
  assert.equal(
    storage.getItem(BOOKMARKS_STORAGE_KEY),
    JSON.stringify([10, 25, 42])
  );
});

test("saveSavedResourceIds filters out invalid values before serializing", () => {
  const storage = createMemoryStorage();
  saveSavedResourceIds([10, -1, 0, 4.5, NaN], storage);
  assert.equal(
    storage.getItem(BOOKMARKS_STORAGE_KEY),
    JSON.stringify([10])
  );
});

test("saveSavedResourceIds handles throwing storage gracefully without uncaught exceptions", () => {
  const storage = createThrowingStorage();
  assert.doesNotThrow(() => {
    saveSavedResourceIds([10, 20], storage);
  });
});

test("isResourceSaved checks presence in Set or Array correctly", () => {
  const savedSet = new Set([10, 25]);
  assert.equal(isResourceSaved(10, savedSet), true);
  assert.equal(isResourceSaved(25, savedSet), true);
  assert.equal(isResourceSaved(99, savedSet), false);

  const savedArray = [10, 25];
  assert.equal(isResourceSaved(10, savedArray), true);
  assert.equal(isResourceSaved(99, savedArray), false);
});

test("toggleSavedResourceId adds an unsaved resource ID", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify([10]),
  });
  const result = toggleSavedResourceId(25, storage as any);
  assert.equal(result.saved, true);
  assert.deepEqual(result.ids, [10, 25]);
  assert.equal(storage.getItem(BOOKMARKS_STORAGE_KEY), JSON.stringify([10, 25]));
});

test("toggleSavedResourceId removes an already saved resource ID", () => {
  const storage = createMemoryStorage({
    [BOOKMARKS_STORAGE_KEY]: JSON.stringify([10, 25]),
  });
  const result = toggleSavedResourceId(10, storage as any);
  assert.equal(result.saved, false);
  assert.deepEqual(result.ids, [25]);
  assert.equal(storage.getItem(BOOKMARKS_STORAGE_KEY), JSON.stringify([25]));
});

test("filterBySaved filters resources to only bookmarked items", () => {
  const savedIds = new Set([25, 99]);
  const filtered = filterBySaved(mockResources, savedIds);
  assert.equal(filtered.length, 2);
  assert.deepEqual(
    filtered.map((r) => r.id),
    [25, 99]
  );
  assert.equal(filtered[0].title, "Photosynthesis Sim");
  assert.equal(filtered[1].title, "Python Basics");
});

test("filterBySaved preserves original order of resources", () => {
  const savedIds = [99, 10];
  const filtered = filterBySaved(mockResources, savedIds);
  assert.deepEqual(
    filtered.map((r) => r.id),
    [10, 99]
  );
});

test("filterBySaved returns empty array when no resources match saved IDs", () => {
  const savedIds = new Set([999, 1000]);
  const filtered = filterBySaved(mockResources, savedIds);
  assert.deepEqual(filtered, []);
});

test("filterBySaved returns empty array when savedIds is empty", () => {
  const filtered = filterBySaved(mockResources, new Set<number>());
  assert.deepEqual(filtered, []);
});

test("filterBySaved returns empty array when resources array is empty", () => {
  const filtered = filterBySaved([], new Set([10, 25]));
  assert.deepEqual(filtered, []);
});

test("filterBySaved integrates with subject predicate filter", () => {
  const savedIds = new Set([10, 25, 42]);
  const bookmarked = filterBySaved(mockResources, savedIds);
  const mathOnly = bookmarked.filter((r) => r.subject === "Math");
  assert.equal(mathOnly.length, 1);
  assert.equal(mathOnly[0].id, 10);
});

test("toggleSavedResourceId handles multiple sequential toggles accurately", () => {
  const storage = createMemoryStorage();
  const step1 = toggleSavedResourceId(5, storage as any);
  assert.equal(step1.saved, true);
  assert.deepEqual(step1.ids, [5]);

  const step2 = toggleSavedResourceId(15, storage as any);
  assert.equal(step2.saved, true);
  assert.deepEqual(step2.ids, [5, 15]);

  const step3 = toggleSavedResourceId(5, storage as any);
  assert.equal(step3.saved, false);
  assert.deepEqual(step3.ids, [15]);

  const step4 = toggleSavedResourceId(15, storage as any);
  assert.equal(step4.saved, false);
  assert.deepEqual(step4.ids, []);
});

test("onBookmarksChange returns an unsubscribe function and does not throw outside browser", () => {
  let called = false;
  const unsubscribe = onBookmarksChange(() => {
    called = true;
  });
  assert.equal(typeof unsubscribe, "function");
  assert.doesNotThrow(() => unsubscribe());
  assert.equal(called, false);
});
