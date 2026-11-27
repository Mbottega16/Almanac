import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const filterBarPath = path.resolve(__dirname, "FilterBar.tsx");
const filterBarSource = fs.readFileSync(filterBarPath, "utf-8");

test("FilterBar.tsx exists and is readable", () => {
  assert.ok(filterBarSource.length > 0, "FilterBar.tsx must not be empty");
});

test("every <input> element has an explicit aria-label attribute", () => {
  // Find all <input ... /> blocks (multiline or single line)
  const inputMatches = filterBarSource.match(/<input\b[^>]*>/g) || [];
  assert.ok(inputMatches.length >= 3, `Expected at least 3 <input> elements, found ${inputMatches.length}`);

  for (const inputTag of inputMatches) {
    const hasAriaLabel = /\baria-label=(?:"[^"]+"|'[^']+'|{[^}]+})/.test(inputTag);
    assert.ok(
      hasAriaLabel,
      `<input> element is missing explicit aria-label: ${inputTag}`
    );
  }
});

test("every <select> element has an explicit aria-label attribute", () => {
  // Find all <select ...> tags
  const selectMatches = filterBarSource.match(/<select\b[^>]*>/g) || [];
  assert.ok(selectMatches.length >= 5, `Expected at least 5 <select> elements, found ${selectMatches.length}`);

  for (const selectTag of selectMatches) {
    const hasAriaLabel = /\baria-label=(?:"[^"]+"|'[^']+'|{[^}]+})/.test(selectTag);
    assert.ok(
      hasAriaLabel,
      `<select> element is missing explicit aria-label: ${selectTag}`
    );
  }
});

test("search input has aria-label='Search resources'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Search resources"'),
    "Search input must have aria-label='Search resources'"
  );
});

test("grade band select has aria-label='Filter by grade band'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by grade band"'),
    "Grade band select must have aria-label='Filter by grade band'"
  );
});

test("age input has aria-label='Filter by age'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by age"'),
    "Age input must have aria-label='Filter by age'"
  );
});

test("format select has aria-label='Filter by format'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by format"'),
    "Format select must have aria-label='Filter by format'"
  );
});

test("theme select has aria-label='Filter by theme'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by theme"'),
    "Theme select must have aria-label='Filter by theme'"
  );
});

test("standards select has aria-label='Filter by standard'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by standard"'),
    "Standard select must have aria-label='Filter by standard'"
  );
});

test("duration select has aria-label='Filter by duration'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by duration"'),
    "Duration select must have aria-label='Filter by duration'"
  );
});

test("sort select has aria-label='Sort resources'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Sort resources"'),
    "Sort select must have aria-label='Sort resources'"
  );
});

test("class-ready checkbox has aria-label='Class-ready only'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Class-ready only"'),
    "Class-ready checkbox must have aria-label='Class-ready only'"
  );
});

test("subject control group has aria-label='Filter by subject'", () => {
  assert.ok(
    filterBarSource.includes('aria-label="Filter by subject"'),
    "Subject control group must have aria-label='Filter by subject'"
  );
});
