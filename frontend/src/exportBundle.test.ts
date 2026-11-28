import { test } from "node:test";
import assert from "node:assert/strict";
import {
  formatDuration,
  formatUdlPrinciples,
  serializeToMarkdown,
  serializeToCsv,
  generateExportFilename,
  escapeCsvCell,
  CSV_HEADERS,
} from "./exportBundle.ts";
import type { Resource } from "./api/client.ts";

function createMockResource(overrides: Partial<Resource> = {}): Resource {
  return {
    id: 1,
    link: "https://example.org/fractions-lesson",
    title: "Understanding Fractions with Visuals",
    description: "An interactive hands-on exploration of fractions using bars and circles.",
    description_source: "manual",
    subject: "Math",
    grade_band: "3-5",
    age_min: 8,
    age_max: 11,
    resource_type: "Activity",
    scope: "lesson",
    publisher: "OpenEd",
    granularity: "specific",
    duration_minutes: 45,
    materials: "Fraction strips, paper",
    learning_outcomes: ["Identify unit fractions", "Compare equivalent fractions"],
    cost: "free",
    price_note: null,
    source_site: "example.org",
    license: "CC-BY",
    standards: "CCSS.MATH.CONTENT.3.NF.A.1",
    standard_codes: ["CCSS.MATH.CONTENT.3.NF.A.1"],
    udl_rationale: "Provides dual visual/tactile representations of parts to a whole.",
    audience: "students",
    credit_type: null,
    credit_hours: null,
    credit_note: null,
    tags: ["fractions", "visuals"],
    udl_principles: ["representation", "engagement"],
    source: "seed",
    link_status: "ok",
    link_checked_at: "2026-11-01T00:00:00Z",
    visited_at: null,
    created_at: "2026-11-01T00:00:00Z",
    updated_at: "2026-11-01T00:00:00Z",
    ...overrides,
  };
}

test("formatDuration returns formatted minutes or 'Not specified'", () => {
  assert.equal(formatDuration(45), "45 min");
  assert.equal(formatDuration(120), "120 min");
  assert.equal(formatDuration(null), "Not specified");
  assert.equal(formatDuration(undefined), "Not specified");
  assert.equal(formatDuration(0), "Not specified");
  assert.equal(formatDuration(-5), "Not specified");
});

test("formatUdlPrinciples translates principles to labels or falls back", () => {
  assert.equal(
    formatUdlPrinciples(["engagement", "representation"]),
    "Engagement, Representation"
  );
  assert.equal(
    formatUdlPrinciples(["action_expression"]),
    "Action & Expression"
  );
  assert.equal(formatUdlPrinciples([]), "None specified");
  assert.equal(formatUdlPrinciples(null), "None specified");
});

test("serializeToMarkdown includes title, URL, duration, and UDL rationale", () => {
  const resource = createMockResource();
  const md = serializeToMarkdown([resource], { q: "fractions" });

  // Header and topic
  assert.ok(md.includes("# Lesson Bundle: fractions"));
  assert.ok(md.includes("Total resources: 1"));

  // Resource Title as a link
  assert.ok(md.includes("### 1. [Understanding Fractions with Visuals](https://example.org/fractions-lesson)"));

  // Explicit URL field
  assert.ok(md.includes("- **URL:** https://example.org/fractions-lesson"));

  // Duration
  assert.ok(md.includes("- **Duration:** 45 min"));

  // Materials
  assert.ok(md.includes("- **Materials:** Fraction strips, paper"));

  // UDL Rationale and Principles
  assert.ok(md.includes("- **UDL Rationale:** Provides dual visual/tactile representations of parts to a whole."));
  assert.ok(md.includes("- **UDL Principles:** Representation, Engagement"));

  // Additional helpful metadata
  assert.ok(md.includes("- **Subject & Level:** Math · Grade 3-5"));
  assert.ok(md.includes("- **Format:** Activity · Single lesson"));
  assert.ok(md.includes("- **Cost:** Free"));
  assert.ok(md.includes("An interactive hands-on exploration of fractions"));
});

test("serializeToMarkdown handles missing optional fields gracefully", () => {
  const resource = createMockResource({
    title: null,
    duration_minutes: null,
    materials: null,
    udl_rationale: null,
    udl_principles: [],
    grade_band: null,
    age_min: null,
    age_max: null,
    description: null,
  });

  const md = serializeToMarkdown([resource]);

  assert.ok(md.includes("# Lesson Bundle"));
  assert.ok(md.includes("### 1. [Untitled resource](https://example.org/fractions-lesson)"));
  assert.ok(md.includes("- **Duration:** Not specified"));
  assert.ok(!md.includes("- **Materials:**"));
  assert.ok(md.includes("- **UDL Rationale:** None recorded"));
  assert.ok(md.includes("- **UDL Principles:** None specified"));
});

test("serializeToMarkdown handles empty resource list", () => {
  const md = serializeToMarkdown([]);
  assert.ok(md.includes("# Lesson Bundle"));
  assert.ok(md.includes("Total resources: 0"));
  assert.ok(md.includes("No resources in this bundle."));
});

test("serializeToMarkdown includes active filters in header", () => {
  const md = serializeToMarkdown([createMockResource()], {
    subject: "Math",
    grade_band: "3-5",
    cost: "free",
    udl: "representation",
  });

  assert.ok(md.includes("Active filters:"));
  assert.ok(md.includes("Subject: Math"));
  assert.ok(md.includes("Grade: 3-5"));
  assert.ok(md.includes("Cost: Free"));
  assert.ok(md.includes("UDL: Representation"));
});

test("escapeCsvCell properly handles commas, quotes, newlines, and arrays", () => {
  assert.equal(escapeCsvCell(null), "");
  assert.equal(escapeCsvCell("simple"), "simple");
  assert.equal(escapeCsvCell("with, comma"), '"with, comma"');
  assert.equal(escapeCsvCell('with "quotes"'), '"with ""quotes"""');
  assert.equal(escapeCsvCell("with\nnewline"), '"with\nnewline"');
  assert.equal(escapeCsvCell(["item1", "item2"]), "item1; item2");
  assert.equal(escapeCsvCell(["item1, a", "item2"]), '"item1, a; item2"');
});

test("serializeToCsv outputs valid RFC 4180 CSV with UTF-8 BOM", () => {
  const r1 = createMockResource({
    title: 'Fractions: A "Hands-On" Guide',
    description: "Line 1\nLine 2 with, comma",
  });
  const r2 = createMockResource({
    id: 2,
    title: "Simple Math",
    duration_minutes: null,
    udl_rationale: null,
  });

  const csv = serializeToCsv([r1, r2]);

  // Starts with UTF-8 BOM
  assert.ok(csv.startsWith("\uFEFF"));

  // Check header row
  const lines = csv.slice(1).split("\r\n");
  assert.equal(lines[0], CSV_HEADERS.join(","));

  // Contains properly escaped content for r1
  assert.ok(csv.includes('"Fractions: A ""Hands-On"" Guide"'));
  assert.ok(csv.includes('"Line 1\nLine 2 with, comma"'));
  assert.ok(csv.includes("45"));
  assert.ok(csv.includes('"Fraction strips, paper"'));

  // Contains r2
  assert.ok(csv.includes("Simple Math"));
});

test("serializes materials in both CSV and Markdown bundle exports", () => {
  const resourceWithMaterials = createMockResource({
    materials: "Graph paper, colored pencils",
  });
  const md = serializeToMarkdown([resourceWithMaterials]);
  assert.ok(md.includes("- **Materials:** Graph paper, colored pencils"));

  const csv = serializeToCsv([resourceWithMaterials]);
  const lines = csv.slice(1).split("\r\n");
  assert.equal(lines[0], CSV_HEADERS.join(","));
  const materialsIndex = CSV_HEADERS.indexOf("Materials");
  assert.ok(materialsIndex !== -1, "Materials must be in CSV_HEADERS");
  assert.ok(csv.includes('"Graph paper, colored pencils"'));

  const resourceWithoutMaterials = createMockResource({
    materials: null,
  });
  const mdNoMat = serializeToMarkdown([resourceWithoutMaterials]);
  assert.ok(!mdNoMat.includes("- **Materials:**"));
});

test("generateExportFilename generates valid slugs and timestamps", () => {
  const fixedDate = new Date("2026-11-22T10:00:00Z");

  const mdFilename = generateExportFilename("lesson-bundle", "md", { q: "fractions & decimals" }, fixedDate);
  assert.equal(mdFilename, "lesson-bundle-fractions-decimals-2026-11-22.md");

  const csvFilename = generateExportFilename("lesson-bundle", "csv", { subject: "Social Studies" }, fixedDate);
  assert.equal(csvFilename, "lesson-bundle-social-studies-2026-11-22.csv");

  const defaultFilename = generateExportFilename("lesson-bundle", "md", {}, fixedDate);
  assert.equal(defaultFilename, "lesson-bundle-2026-11-22.md");
});
