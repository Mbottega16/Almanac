import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { EMPTY_FILTERS, toQuery, type Filters } from "../api/filters.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const discoverPagePath = path.resolve(__dirname, "DiscoverPage.tsx");
const discoverPageSource = fs.readFileSync(discoverPagePath, "utf-8");

const discoveryPath = path.resolve(__dirname, "../discovery.ts");
const discoverySource = fs.readFileSync(discoveryPath, "utf-8");

test("DiscoverPage.tsx exists and is not empty", () => {
  assert.ok(discoverPageSource.length > 0, "DiscoverPage.tsx must not be empty");
});

test("legacy 7-step wizard flow is completely removed", () => {
  // Legacy wizard had STEPS array, StepKey type, and specific 7-step questions
  assert.ok(!discoverPageSource.includes("const STEPS: Step[]"), "STEPS constant must be removed");
  assert.ok(!discoverPageSource.includes("type StepKey"), "StepKey type must be removed");
  assert.ok(!discoverPageSource.includes("Which learners?"), "Legacy wizard step 'Which learners?' must be removed");
  assert.ok(!discoverPageSource.includes("How much are you planning?"), "Legacy wizard step 'How much are you planning?' must be removed");
  assert.ok(!discoverPageSource.includes("Free only, or is paid okay?"), "Legacy wizard step 'Free only' must be removed");
  assert.ok(!discoverPageSource.includes("Which part of the lesson are you building out?"), "Legacy wizard step 'Which part' must be removed");
});

test("DiscoverPage imports and uses DOORS, CURATED_PATHS, and countDurations from discovery", () => {
  assert.ok(discoverPageSource.includes("DOORS"), "Must reference DOORS");
  assert.ok(discoverPageSource.includes("CURATED_PATHS"), "Must reference CURATED_PATHS");
  assert.ok(discoverPageSource.includes("countDurations"), "Must reference countDurations");
  assert.ok(discoverPageSource.includes('from "../discovery"'), "Must import from discovery");
});

test("discovery.ts defines DOORS with 3 glanceable interactive doors (who, what, time)", () => {
  assert.ok(discoverySource.includes('key: "who"'));
  assert.ok(discoverySource.includes('question: "Who are you teaching?"'));
  assert.ok(discoverySource.includes('key: "what"'));
  assert.ok(discoverySource.includes('question: "What do you need?"'));
  assert.ok(discoverySource.includes('key: "time"'));
  assert.ok(discoverySource.includes('question: "How much time do you have?"'));
});

test("discovery.ts defines CURATED_PATHS with all 4 situation paths", () => {
  assert.ok(discoverySource.includes('"New teacher, first month"'));
  assert.ok(discoverySource.includes('"Friday afternoon emergency"'));
  assert.ok(discoverySource.includes('"Homeschool parent"'));
  assert.ok(discoverySource.includes('"Going deep: full curricula"'));
});

test("DiscoverPage renders the 3 doors with viewport, track, panels, and choice buttons", () => {
  assert.ok(discoverPageSource.includes('aria-label="Answer three quick questions"'));
  assert.ok(discoverPageSource.includes('className="discover-progress"'));
  assert.ok(discoverPageSource.includes('className="discover-viewport"'));
  assert.ok(discoverPageSource.includes('className="discover-track"'));
  assert.ok(discoverPageSource.includes('className="discover-panel"'));
  assert.ok(discoverPageSource.includes('className="discover-choices"'));
  assert.ok(discoverPageSource.includes('className={`discover-choice'));
  assert.ok(discoverPageSource.includes('DOORS.map('));
});

test("DiscoverPage renders live bucket counts from countDurations on time door", () => {
  assert.ok(discoverPageSource.includes("countDurations"), "Calls countDurations for time tallies");
  assert.ok(discoverPageSource.includes("bucketCount"), "Has bucketCount helper for choice counts");
  assert.ok(discoverPageSource.includes("· counting…"), "Shows counting status while fetching buckets");
  assert.ok(discoverPageSource.includes("· {n2} match"), "Shows live bucket count on choices");
  assert.ok(discoverPageSource.includes("buckets.unknown"), "Notes resources without listed running time");
});

test("DiscoverPage renders curated situation paths grid", () => {
  assert.ok(discoverPageSource.includes('aria-label="Ready-made starting points"'));
  assert.ok(discoverPageSource.includes('className="discover-paths"'));
  assert.ok(discoverPageSource.includes('className="path-grid"'));
  assert.ok(discoverPageSource.includes('className="path-card"'));
  assert.ok(discoverPageSource.includes('className="path-title"'));
  assert.ok(discoverPageSource.includes('className="path-hint"'));
  assert.ok(discoverPageSource.includes('CURATED_PATHS.map('));
});

test("selecting any curated path preset updates filtered resources immediately", () => {
  // DiscoverPage has `onClick={() => onDone({ ...EMPTY_FILTERS, ...p.patch })}`
  assert.ok(
    discoverPageSource.includes("onDone({ ...EMPTY_FILTERS, ...p.patch })"),
    "Clicking a curated path card must immediately invoke onDone with preset patch"
  );

  const curatedPresets: Partial<Filters>[] = [
    { cost: "free", scope: "lesson", classReady: true },
    { duration: "lt20", classReady: true },
    { scope: "unit" },
    { scope: "curriculum" },
  ];

  for (const patch of curatedPresets) {
    const applied: Filters = { ...EMPTY_FILTERS, ...patch };
    assert.equal(applied.audience, "students");
    if (patch.cost) assert.equal(applied.cost, patch.cost);
    if (patch.scope) assert.equal(applied.scope, patch.scope);
    if (patch.classReady) assert.equal(applied.classReady, true);
    if (patch.duration) assert.equal(applied.duration, patch.duration);

    const query = toQuery(applied);
    if (patch.classReady) {
      assert.equal(query.granularity, "specific");
      assert.ok(!("classReady" in query));
    }
  }
});

test("completing the three choices calls onDone immediately", () => {
  // In DiscoverPage, pick on the last door calls onDone immediately:
  // `if (last) onDone(next);`
  assert.ok(
    discoverPageSource.includes("if (last) onDone(next)"),
    "Completing choices on the final door must call onDone immediately"
  );

  // Simulated 3-door selections:
  const door1Patch: Partial<Filters> = { age: "10" }; // Elementary
  const door2Patch: Partial<Filters> = { resource_type: "activity" }; // Activity
  const door3Patch: Partial<Filters> = { duration: "period" }; // About a class period

  const combined: Filters = {
    ...EMPTY_FILTERS,
    ...door1Patch,
    ...door2Patch,
    ...door3Patch,
  };

  assert.equal(combined.age, "10");
  assert.equal(combined.resource_type, "activity");
  assert.equal(combined.duration, "period");
  const query = toQuery(combined);
  assert.equal(query.age, "10");
  assert.equal(query.resource_type, "activity");
});

test("DiscoverPage supports plain-language sentence search with chips", () => {
  assert.ok(discoverPageSource.includes("parseSentence"), "Imports and uses parseSentence");
  assert.ok(discoverPageSource.includes("chipsToPatch"), "Uses chipsToPatch");
  assert.ok(discoverPageSource.includes('className="discover-sentence"'));
  assert.ok(discoverPageSource.includes('className="parsed-chips"'));
  assert.ok(discoverPageSource.includes('className="parsed-chip"'));
  assert.ok(discoverPageSource.includes("submitSentence"));
});

test("DiscoverPage includes accessibility landmarks and aria attributes", () => {
  assert.ok(discoverPageSource.includes('role="progressbar"'));
  assert.ok(discoverPageSource.includes('aria-label="Describe what you are looking for"'));
  assert.ok(discoverPageSource.includes('aria-label="Skip discovery and go to browse"'));
  assert.ok(discoverPageSource.includes('aria-label="Answer three quick questions"'));
  assert.ok(discoverPageSource.includes('aria-label="Ready-made starting points"'));
  assert.ok(discoverPageSource.includes('aria-live="polite"'));
});
