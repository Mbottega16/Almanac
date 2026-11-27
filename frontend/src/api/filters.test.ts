import { test } from "node:test";
import assert from "node:assert/strict";
import {
  EMPTY_FILTERS,
  groupStandardsByFramework,
  isSortOption,
  loadSavedSort,
  saveSort,
  SORT_STORAGE_KEY,
  switchAudience,
  toQuery,
  type Filters,
  type SortOption,
} from "./filters.ts";
import type { StandardCount } from "./client.ts";

function withFilters(patch: Partial<Filters>): Filters {
  return { ...EMPTY_FILTERS, ...patch };
}

test("classReady on maps to granularity=specific and is not sent as its own param", () => {
  const query = toQuery(withFilters({ classReady: true }));

  assert.equal(query.granularity, "specific");
  assert.ok(!("classReady" in query), "UI-only flag stays out of the query");
});

test("classReady off sends no granularity filter", () => {
  const query = toQuery(withFilters({ classReady: false }));

  assert.equal(query.granularity, "");
  assert.ok(!("classReady" in query));
});

test("saved on filters locally and is not sent to the backend query", () => {
  const query = toQuery(withFilters({ saved: true }));

  assert.ok(!("saved" in query), "UI-only saved flag stays out of backend query");
});

test("saved defaults to false in EMPTY_FILTERS and stays out of query", () => {
  assert.equal(EMPTY_FILTERS.saved, false);
  const query = toQuery(EMPTY_FILTERS);
  assert.ok(!("saved" in query));
});

test("other filters pass through to the query unchanged", () => {
  const query = toQuery(
    withFilters({ q: "fractions", subject: "Math", udl: "engagement", classReady: true })
  );

  assert.equal(query.q, "fractions");
  assert.equal(query.subject, "Math");
  assert.equal(query.udl, "engagement");
  assert.equal(query.audience, "students");
});

test("switching audience clears audience-specific filters", () => {
  const before = withFilters({
    audience: "students",
    scope: "unit",
    udl: "representation",
    age: "8",
    classReady: true,
    subject: "Math",
    grade_band: "3-5",
    resource_type: "video",
    tag: "fractions",
    standard: "CCSS.MATH.3.NF.A.1",
    cost: "free",
  });

  const after = switchAudience(before, "educators");

  assert.equal(after.audience, "educators");
  assert.equal(after.scope, "");
  assert.equal(after.udl, "");
  assert.equal(after.age, "");
  assert.equal(after.classReady, false);
  assert.equal(after.subject, "");
  assert.equal(after.grade_band, "");
  assert.equal(after.resource_type, "");
  assert.equal(after.tag, "");
  assert.equal(after.standard, "");
  assert.equal(after.cost, "");
});

test("switching audience clears credit_type when moving to lesson planning", () => {
  const after = switchAudience(withFilters({ audience: "educators", credit_type: "ceu" }), "students");

  assert.equal(after.audience, "students");
  assert.equal(after.credit_type, "");
});

test("switching audience keeps the search text", () => {
  const after = switchAudience(withFilters({ q: "cheetah pre-K movement", udl: "action" }), "educators");

  assert.equal(after.q, "cheetah pre-K movement");
});

test("switching audience does not mutate the previous filters", () => {
  const before = withFilters({ audience: "students", scope: "lesson", q: "x" });

  switchAudience(before, "educators");

  assert.equal(before.audience, "students");
  assert.equal(before.scope, "lesson");
});

test("the classReady flag does not survive an audience switch into a query", () => {
  const after = switchAudience(withFilters({ classReady: true }), "educators");
  const query = toQuery(after);

  assert.equal(query.granularity, "");
});

test("the saved flag resets on an audience switch", () => {
  const after = switchAudience(withFilters({ saved: true }), "educators");
  assert.equal(after.saved, false);
});

test("groupStandardsByFramework groups standards by framework using optgroup format", () => {
  const standards: StandardCount[] = [
    { name: "D2.CIV.1.K-2", code: "D2.CIV.1.K-2", framework: "C3", count: 1 },
    { name: "CCSS.MATH.3.NF.A.1", code: "CCSS.MATH.3.NF.A.1", framework: "CCSS", count: 2 },
    { name: "MS-LS1-1", code: "MS-LS1-1", framework: "NGSS", count: 3 },
  ];

  const grouped = groupStandardsByFramework(standards);
  assert.equal(grouped.length, 3);
  assert.equal(grouped[0].framework, "C3");
  assert.equal(grouped[0].items.length, 1);
  assert.equal(grouped[0].items[0].code, "D2.CIV.1.K-2");
  assert.equal(grouped[1].framework, "CCSS");
  assert.equal(grouped[1].items[0].code, "CCSS.MATH.3.NF.A.1");
  assert.equal(grouped[2].framework, "NGSS");
  assert.equal(grouped[2].items[0].code, "MS-LS1-1");
});

test("groupStandardsByFramework handles empty or missing framework gracefully", () => {
  assert.deepEqual(groupStandardsByFramework([]), []);

  const standards = [
    { name: "CUSTOM-1", code: "CUSTOM-1", framework: "", count: 1 },
  ] as StandardCount[];
  const grouped = groupStandardsByFramework(standards);
  assert.equal(grouped.length, 1);
  assert.equal(grouped[0].framework, "Other");
});

test("stats matrix filter patch produces valid query with subject and udl", () => {
  const statsFilter: Partial<Filters> = { subject: "Math", udl: "representation" };
  const combined: Filters = { ...EMPTY_FILTERS, ...statsFilter };
  const query = toQuery(combined);

  assert.equal(query.subject, "Math");
  assert.equal(query.udl, "representation");
  assert.equal(query.audience, "students");
  assert.equal(query.q, "");
});

test("theme filter updates query and explicitly clearing q resets query", () => {
  const withTheme = withFilters({ q: "fractions", subject: "Math" });
  assert.equal(toQuery(withTheme).q, "fractions");

  const cleared = { ...withTheme, q: "" };
  assert.equal(toQuery(cleared).q, "");
});

test("appending tag badge to active filter set preserves active filters and produces query with tag", () => {
  const active = withFilters({ subject: "Science", grade_band: "6-8", cost: "free" });
  const updated: Filters = { ...active, tag: "biology" };
  const query = toQuery(updated);

  assert.equal(query.subject, "Science");
  assert.equal(query.grade_band, "6-8");
  assert.equal(query.cost, "free");
  assert.equal(query.tag, "biology");
});

test("appending standard badge to active filter set preserves active filters and produces query with standard", () => {
  const active = withFilters({ subject: "Math", cost: "free", tag: "fractions" });
  const updated: Filters = { ...active, standard: "CCSS.MATH.CONTENT.6.RP.A.3" };
  const query = toQuery(updated);

  assert.equal(query.subject, "Math");
  assert.equal(query.cost, "free");
  assert.equal(query.tag, "fractions");
  assert.equal(query.standard, "CCSS.MATH.CONTENT.6.RP.A.3");
});

test("sort defaults to newest in EMPTY_FILTERS and passes through to query", () => {
  assert.equal(EMPTY_FILTERS.sort, "newest");
  const query = toQuery(EMPTY_FILTERS);
  assert.equal(query.sort, "newest");
});

test("custom sort option passes through to query", () => {
  const options: SortOption[] = ["age_asc", "age_desc", "duration_asc", "title_asc"];
  for (const opt of options) {
    const query = toQuery(withFilters({ sort: opt }));
    assert.equal(query.sort, opt);
  }
});

test("switching audience preserves sort selection", () => {
  const before = withFilters({ sort: "title_asc", subject: "Math", audience: "students" });
  const after = switchAudience(before, "educators");
  assert.equal(after.sort, "title_asc");
  assert.equal(after.audience, "educators");
  assert.equal(after.subject, "");
});

class MockStorage {
  private map = new Map<string, string>();
  getItem(k: string) {
    return this.map.get(k) ?? null;
  }
  setItem(k: string, v: string) {
    this.map.set(k, v);
  }
}

test("UI state persistence: loadSavedSort returns newest when storage is empty", () => {
  const storage = new MockStorage();
  assert.equal(loadSavedSort(storage), "newest");
});

test("UI state persistence: saveSort stores sort option and loadSavedSort retrieves it", () => {
  const storage = new MockStorage();
  saveSort("duration_asc", storage);
  assert.equal(storage.getItem(SORT_STORAGE_KEY), "duration_asc");
  assert.equal(loadSavedSort(storage), "duration_asc");

  saveSort("age_desc", storage);
  assert.equal(loadSavedSort(storage), "age_desc");
});

test("UI state persistence: loadSavedSort falls back to newest when stored value is invalid", () => {
  const storage = new MockStorage();
  storage.setItem(SORT_STORAGE_KEY, "invalid_sort_option");
  assert.equal(loadSavedSort(storage), "newest");
});

test("UI state persistence: loadSavedSort and saveSort handle throwing storage gracefully", () => {
  const throwingStorage = {
    getItem() {
      throw new Error("storage quota / blocked");
    },
    setItem() {
      throw new Error("storage quota / blocked");
    },
  };
  // Should not throw
  assert.equal(loadSavedSort(throwingStorage), "newest");
  assert.doesNotThrow(() => saveSort("title_asc", throwingStorage));
});

test("isSortOption correctly validates supported sort options", () => {
  assert.ok(isSortOption("newest"));
  assert.ok(isSortOption("age_asc"));
  assert.ok(isSortOption("age_desc"));
  assert.ok(isSortOption("duration_asc"));
  assert.ok(isSortOption("title_asc"));
  assert.ok(!isSortOption("oldest"));
  assert.ok(!isSortOption(""));
  assert.ok(!isSortOption(null));
  assert.ok(!isSortOption(undefined));
});

test("BrowsePage passes saved IDs directly to GET /api/resources when filters.saved is active and no duration constraint is set", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const { fileURLToPath } = await import("node:url");
  const dirname = path.dirname(fileURLToPath(import.meta.url));
  const browsePagePath = path.resolve(dirname, "../pages/BrowsePage.tsx");
  const browseSource = fs.readFileSync(browsePagePath, "utf-8");

  // Verify that when filters.saved is active without duration constraint,
  // idsParam is derived from savedIds and passed to searchResources
  assert.ok(
    browseSource.includes("const idsParam = filters.saved ? Array.from(savedIds).sort((a, b) => a - b).join(\",\") : undefined;"),
    "BrowsePage must format saved IDs as comma-separated string"
  );
  assert.ok(
    browseSource.includes("searchResources({ ...toQuery(filters), ids: idsParam, limit: PAGE_SIZE, offset: 0 })"),
    "BrowsePage must pass ids directly to searchResources"
  );
  // Verify that full library scan (looping up to 5000 offset) is guarded by filters.duration only
  assert.ok(browseSource.includes("if (filters.duration) {"), "Duration branch must only check filters.duration");
  assert.ok(!browseSource.includes("if (filters.duration || filters.saved) {"), "Must not scan full library for saved without duration");
});

test("explicit duration range values are forwarded to query", () => {
  const query = toQuery(withFilters({ duration_min: 10, duration_max: 30 }));
  assert.equal(query.duration_min, 10);
  assert.equal(query.duration_max, 30);
});

test("duration preset bucket lt20 maps to duration_max 20", () => {
  const query = toQuery(withFilters({ duration: "lt20" }));
  assert.equal(query.duration_max, 20);
  assert.equal(query.duration_min, undefined);
  assert.ok(!("duration" in query));
});

test("duration preset bucket period maps to duration_min 21 and duration_max 60", () => {
  const query = toQuery(withFilters({ duration: "period" }));
  assert.equal(query.duration_min, 21);
  assert.equal(query.duration_max, 60);
  assert.ok(!("duration" in query));
});

test("duration preset bucket long maps to duration_min 61", () => {
  const query = toQuery(withFilters({ duration: "long" }));
  assert.equal(query.duration_min, 61);
  assert.equal(query.duration_max, undefined);
  assert.ok(!("duration" in query));
});



