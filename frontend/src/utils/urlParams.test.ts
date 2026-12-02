import { test } from "node:test";
import assert from "node:assert/strict";

import { EMPTY_FILTERS, activeChips, type Filters } from "../api/filters.ts";
import {
  buildSearch,
  hasUrlState,
  onlyTypingChanged,
  parseFiltersFromUrl,
  parseTabFromUrl,
} from "./urlParams.ts";

const filters = (patch: Partial<Filters>): Filters => ({ ...EMPTY_FILTERS, ...patch });

test("the plain library has no query string", () => {
  assert.equal(buildSearch("browse", EMPTY_FILTERS), "");
  assert.equal(hasUrlState(""), false);
});

test("a filtered search survives the round trip through the address", () => {
  const before = filters({
    q: "water cycle",
    audience: "students",
    subject: "Science",
    grade_band: "3-5",
    cost: "free",
    udl: "representation",
    duration: "period",
    classReady: true,
    sort: "title_asc",
  });
  const search = buildSearch("browse", before);
  assert.equal(hasUrlState(search), true);
  assert.deepEqual(parseFiltersFromUrl(search), before);
});

test("other tabs keep only their name in the address", () => {
  assert.equal(buildSearch("stats", filters({ subject: "Math" })), "?tab=stats");
  assert.equal(parseTabFromUrl("?tab=studio"), "studio");
  assert.equal(parseTabFromUrl("?tab=nonsense"), "browse");
});

test("bookmarks stay out of shared links", () => {
  assert.equal(buildSearch("browse", filters({ saved: true })), "");
});

test("hand-edited values fall back to safe ones", () => {
  const parsed = parseFiltersFromUrl("?duration=forever&age=<script>&sort=random&audience=robots", "age_asc");
  assert.equal(parsed.duration, "");
  assert.equal(parsed.age, "");
  assert.equal(parsed.sort, "age_asc");
  assert.equal(parsed.audience, "students");
});

test("Back undoes one choice: only continued typing replaces the history entry", () => {
  assert.equal(onlyTypingChanged(filters({ q: "wat" }), filters({ q: "wate" })), true);
  assert.equal(onlyTypingChanged(filters({ q: "" }), filters({ q: "w" })), false);
  assert.equal(onlyTypingChanged(filters({ q: "wat" }), filters({ q: "wat", cost: "free" })), false);
  assert.equal(onlyTypingChanged(filters({}), filters({})), false);
});

test("active filters become removable chips", () => {
  const labels = { scope: { unit: "Unit" }, udl: { engagement: "Engagement" } };
  const chips = activeChips(
    filters({ subject: "Math", scope: "unit", udl: "engagement", classReady: true, q: "x", saved: true }),
    labels
  );
  assert.deepEqual(chips.map((c) => c.label), ["Math", "Unit", "Engagement", "Class-ready only"]);
  assert.deepEqual(chips[3].clear, { classReady: false });
  assert.deepEqual(activeChips(EMPTY_FILTERS, labels), []);
});
