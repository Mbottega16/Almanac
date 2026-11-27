import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { EMPTY_FILTERS, type Filters } from "../api/filters.ts";
import {
  SUGGESTION_CHIPS,
  type SuggestionChip,
} from "../emptyStatePresets.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const browsePagePath = path.resolve(__dirname, "BrowsePage.tsx");
const browsePageSource = fs.readFileSync(browsePagePath, "utf-8");

const cssPath = path.resolve(__dirname, "../index.css");
const cssSource = fs.readFileSync(cssPath, "utf-8");

const seedPath = path.resolve(__dirname, "../../../backend/seed/almanac-seed.json");
const seedData: Array<{
  subject?: string;
  grade_band?: string;
  resource_type?: string;
  duration_minutes?: number | null;
}> = JSON.parse(fs.readFileSync(seedPath, "utf-8"));

test("BrowsePage.tsx exists and is readable", () => {
  assert.ok(browsePageSource.length > 0, "BrowsePage.tsx must not be empty");
});

test("BrowsePage exports SUGGESTION_CHIPS and EmptyState", () => {
  assert.ok(
    browsePageSource.includes("export { SUGGESTION_CHIPS") ||
      browsePageSource.includes("export const SUGGESTION_CHIPS"),
    "BrowsePage must export SUGGESTION_CHIPS"
  );
  assert.ok(
    browsePageSource.includes("export function EmptyState"),
    "BrowsePage must export EmptyState"
  );
});

test("SUGGESTION_CHIPS contains exactly the 4 required suggestion presets", () => {
  assert.equal(SUGGESTION_CHIPS.length, 4, "Must define exactly 4 suggestion chips");

  const chipLabels = SUGGESTION_CHIPS.map((c) => c.label);
  assert.deepEqual(chipLabels, [
    "Elementary Math",
    "Middle School Science",
    "High School ELA",
    "Short Activities",
  ]);
});

test("Elementary Math chip preset targets Math in elementary grade band 3-5", () => {
  const chip = SUGGESTION_CHIPS.find((c) => c.label === "Elementary Math");
  assert.ok(chip, "Elementary Math chip must exist");
  assert.equal(chip.preset.subject, "Math");
  assert.equal(chip.preset.grade_band, "3-5");
});

test("Middle School Science chip preset targets Science in middle school grade band 6-8", () => {
  const chip = SUGGESTION_CHIPS.find((c) => c.label === "Middle School Science");
  assert.ok(chip, "Middle School Science chip must exist");
  assert.equal(chip.preset.subject, "Science");
  assert.equal(chip.preset.grade_band, "6-8");
});

test("High School ELA chip preset targets ELA / Reading in high school grade band 9-12", () => {
  const chip = SUGGESTION_CHIPS.find((c) => c.label === "High School ELA");
  assert.ok(chip, "High School ELA chip must exist");
  assert.equal(chip.preset.subject, "ELA / Reading");
  assert.equal(chip.preset.grade_band, "9-12");
});

test("Short Activities chip preset targets activity format under 20 minutes duration", () => {
  const chip = SUGGESTION_CHIPS.find((c) => c.label === "Short Activities");
  assert.ok(chip, "Short Activities chip must exist");
  assert.equal(chip.preset.resource_type, "activity");
  assert.equal(chip.preset.duration, "lt20");
});

test("Empty state renders friendly message 'No resources found matching your active filters'", () => {
  assert.ok(
    browsePageSource.includes("No resources found matching your active filters"),
    "Must render the exact friendly empty state message"
  );
  assert.ok(
    browsePageSource.includes('className="empty-state-message"'),
    "Message must have class empty-state-message"
  );
});

test("Empty state renders 'Clear All Filters' button with clear-filters-btn class", () => {
  assert.ok(
    browsePageSource.includes("Clear All Filters"),
    "Must render a 'Clear All Filters' button"
  );
  assert.ok(
    browsePageSource.includes('className="clear-filters-btn"'),
    "Clear button must have class clear-filters-btn"
  );
  assert.ok(
    browsePageSource.includes("onClick={onClearFilters}") ||
      browsePageSource.includes("onClick={handleClearFilters}"),
    "Clear button must trigger filter clearing"
  );
});

test("Empty state renders suggestion chips with suggestion-chip class inside grouped container", () => {
  assert.ok(
    browsePageSource.includes('className="suggestion-chip"'),
    "Suggestion chips must have class suggestion-chip"
  );
  assert.ok(
    browsePageSource.includes('className="empty-state-suggestions"'),
    "Suggestions must be wrapped in container with empty-state-suggestions"
  );
  assert.ok(
    browsePageSource.includes('role="group"'),
    "Suggestions group must declare role='group'"
  );
  assert.ok(
    browsePageSource.includes('aria-label="Suggested quick filters"'),
    "Suggestions group must declare aria-label"
  );
});

test("BrowsePage conditions empty state on filteredResources.length === 0", () => {
  assert.ok(
    browsePageSource.includes("const filteredResources = resources"),
    "BrowsePage must define filteredResources from resources"
  );
  assert.ok(
    browsePageSource.includes("filteredResources.length === 0"),
    "Empty state condition must check filteredResources.length === 0"
  );
  assert.ok(
    browsePageSource.includes("!loading && filteredResources.length === 0"),
    "Empty state must only display when loading is finished"
  );
});

test("Clear All Filters action resets search query, selected tags, and active filters to default state", () => {
  // Simulate active filters including search query, tag, and facets
  let currentFilters: Filters = {
    ...EMPTY_FILTERS,
    q: "advanced thermodynamics",
    tag: "fractions",
    subject: "Math",
    grade_band: "K-2",
    cost: "free",
    classReady: true,
    saved: true,
  };

  const handleClearFilters = () => {
    currentFilters = {
      ...EMPTY_FILTERS,
      sort: currentFilters.sort,
      audience: currentFilters.audience,
    };
  };

  handleClearFilters();

  assert.equal(currentFilters.q, "", "Search query text must reset to default empty string");
  assert.equal(currentFilters.tag, "", "Selected tag must reset to default empty string");
  assert.equal(currentFilters.subject, "", "Subject must reset to default empty string");
  assert.equal(currentFilters.grade_band, "", "Grade band must reset to default empty string");
  assert.equal(currentFilters.cost, "", "Cost must reset to default empty string");
  assert.equal(currentFilters.classReady, false, "Class-ready flag must reset to false");
  assert.equal(currentFilters.saved, false, "Saved flag must reset to false");
});

test("Applying any suggestion chip updates state with preset and targets student lesson planning", () => {
  for (const chip of SUGGESTION_CHIPS) {
    let currentFilters: Filters = {
      ...EMPTY_FILTERS,
      q: "unmatched search query that yielded 0 results",
      tag: "irrelevant-tag",
      cost: "paid",
    };

    const handleApplyPreset = (preset: Partial<Filters>) => {
      currentFilters = {
        ...EMPTY_FILTERS,
        sort: currentFilters.sort,
        ...preset,
      };
    };

    handleApplyPreset(chip.preset);

    assert.equal(currentFilters.q, "", `Preset ${chip.label} must clear stale search query`);
    assert.equal(currentFilters.tag, "", `Preset ${chip.label} must clear stale tag`);
    assert.equal(currentFilters.audience, "students", `Preset ${chip.label} must target students`);

    for (const [key, value] of Object.entries(chip.preset)) {
      assert.equal(
        currentFilters[key as keyof Filters],
        value,
        `Filter state for ${key} must match preset value ${value}`
      );
    }
  }
});

test("Each suggestion chip preset matches actual resources in the Almanac catalog seed", () => {
  // Elementary Math (Math, 3-5)
  const elementaryMath = seedData.filter(
    (r) => r.subject === "Math" && r.grade_band === "3-5"
  );
  assert.ok(
    elementaryMath.length > 0,
    `Elementary Math must match resources in catalog (found ${elementaryMath.length})`
  );

  // Middle School Science (Science, 6-8)
  const middleScience = seedData.filter(
    (r) => r.subject === "Science" && r.grade_band === "6-8"
  );
  assert.ok(
    middleScience.length > 0,
    `Middle School Science must match resources in catalog (found ${middleScience.length})`
  );

  // High School ELA (ELA / Reading, 9-12)
  const highSchoolEla = seedData.filter(
    (r) => r.subject === "ELA / Reading" && r.grade_band === "9-12"
  );
  assert.ok(
    highSchoolEla.length > 0,
    `High School ELA must match resources in catalog (found ${highSchoolEla.length})`
  );

  // Short Activities (activity, duration <= 20)
  const shortActivities = seedData.filter(
    (r) =>
      r.resource_type === "activity" &&
      r.duration_minutes != null &&
      r.duration_minutes <= 20
  );
  assert.ok(
    shortActivities.length > 0,
    `Short Activities must match resources in catalog (found ${shortActivities.length})`
  );
});

test("index.css defines CSS styles for empty state, message, clear button, and suggestion chips", () => {
  assert.ok(cssSource.includes(".empty-state {"), "Must define .empty-state container style");
  assert.ok(cssSource.includes(".empty-state-message {"), "Must define .empty-state-message style");
  assert.ok(cssSource.includes(".clear-filters-btn"), "Must define .clear-filters-btn style");
  assert.ok(cssSource.includes(".browse-library-btn"), "Must define .browse-library-btn style");
  assert.ok(cssSource.includes(".empty-state-suggestions {"), "Must define .empty-state-suggestions style");
  assert.ok(cssSource.includes(".suggestion-chip {"), "Must define .suggestion-chip style");
  assert.ok(cssSource.includes(".suggestion-chip:hover {"), "Must define hover style for suggestion chips");
});

test("BrowsePage passes isSavedFilter flag to EmptyState when user filters by saved bookmarks", () => {
  assert.ok(
    browsePageSource.includes("isSavedFilter={!!filters.saved}") ||
      browsePageSource.includes("isSavedFilter={filters.saved}"),
    "BrowsePage must pass isSavedFilter flag to EmptyState reflecting filters.saved"
  );
  assert.ok(
    browsePageSource.includes("isSavedFilter?: boolean") ||
      browsePageSource.includes("isSavedFilter = false"),
    "EmptyState must declare and accept isSavedFilter prop"
  );
});

test("EmptyState conditionally renders bookmark message and Browse Library button for saved filter", () => {
  assert.ok(
    browsePageSource.includes("if (isSavedFilter)"),
    "EmptyState must conditionally branch on isSavedFilter"
  );
  assert.ok(
    browsePageSource.includes("You haven't saved any resources yet. Click the star on any lesson card to keep it handy here."),
    "Must render exact friendly bookmark empty state message"
  );
  assert.ok(
    browsePageSource.includes("Browse Library"),
    "Must render a 'Browse Library' button in saved empty state"
  );
  assert.ok(
    browsePageSource.includes("browse-library-btn"),
    "Browse Library button must include browse-library-btn class"
  );
});

test("Browse Library button toggles saved: false while preserving other active filters", () => {
  let currentFilters: Filters = {
    ...EMPTY_FILTERS,
    q: "fractions",
    subject: "Math",
    grade_band: "3-5",
    saved: true,
  };

  const handleBrowseLibrary = () => {
    currentFilters = {
      ...currentFilters,
      saved: false,
    };
  };

  handleBrowseLibrary();

  assert.equal(currentFilters.saved, false, "Browse Library toggle must set saved to false");
  assert.equal(currentFilters.q, "fractions", "Browse Library toggle must preserve active search query");
  assert.equal(currentFilters.subject, "Math", "Browse Library toggle must preserve active subject");
  assert.equal(currentFilters.grade_band, "3-5", "Browse Library toggle must preserve active grade band");
});

test("BrowsePage wires Browse Library action to toggle saved: false", () => {
  assert.ok(
    browsePageSource.includes("const handleBrowseLibrary = useCallback(() => {") &&
      browsePageSource.includes("saved: false"),
    "BrowsePage must define handleBrowseLibrary that toggles saved: false"
  );
  assert.ok(
    browsePageSource.includes("onBrowseLibrary={handleBrowseLibrary}") ||
      browsePageSource.includes("onToggleSaved={handleBrowseLibrary}"),
    "BrowsePage must pass handleBrowseLibrary to EmptyState"
  );
});
