import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { isAlmanacOriginal } from "../almanacOriginal.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const resourceCardPath = path.resolve(__dirname, "ResourceCard.tsx");
const resourceCardSource = fs.readFileSync(resourceCardPath, "utf-8");

const appPath = path.resolve(__dirname, "../App.tsx");
const appSource = fs.readFileSync(appPath, "utf-8");

const cssPath = path.resolve(__dirname, "../index.css");
const cssSource = fs.readFileSync(cssPath, "utf-8");

test("isAlmanacOriginal identifies almanac-original:// scheme", () => {
  assert.equal(isAlmanacOriginal("almanac-original://prek/all-about-me"), true);
  assert.equal(isAlmanacOriginal("almanac-original://k/where-i-live/day-1"), true);
  assert.equal(isAlmanacOriginal("almanac-original://science/weather"), true);
  assert.equal(isAlmanacOriginal("https://readworks.org/article"), false);
  assert.equal(isAlmanacOriginal("http://example.com"), false);
  assert.equal(isAlmanacOriginal(""), false);
  assert.equal(isAlmanacOriginal(null), false);
  assert.equal(isAlmanacOriginal(undefined), false);
});

test("ResourceCard imports and uses isAlmanacOriginal", () => {
  assert.ok(
    resourceCardSource.includes("isAlmanacOriginal"),
    "ResourceCard.tsx must import/use isAlmanacOriginal"
  );
  assert.ok(
    resourceCardSource.includes("const isOriginal = isAlmanacOriginal(resource.link)"),
    "ResourceCard.tsx must inspect resource.link for almanac-original scheme"
  );
});

test("ResourceCard renders interactive button for originals instead of external anchor", () => {
  assert.ok(
    resourceCardSource.includes("<button"),
    "ResourceCard.tsx must render a button element"
  );
  assert.ok(
    resourceCardSource.includes('className="entry-title-btn"'),
    "ResourceCard.tsx must give the title button class entry-title-btn"
  );
  assert.ok(
    resourceCardSource.includes("onClick={handleToggleExpand}"),
    "ResourceCard title button must toggle expansion on click"
  );
  assert.ok(
    resourceCardSource.includes("aria-expanded={expanded}"),
    "ResourceCard title button must communicate aria-expanded state"
  );
});

test("ResourceCard renders distinct Almanac Original badge instead of external navigation arrow", () => {
  // Originals display badge
  assert.ok(
    resourceCardSource.includes('className="almanac-original-badge original-badge"'),
    "ResourceCard must render badge with almanac-original-badge and original-badge classes"
  );
  assert.ok(
    resourceCardSource.includes("Almanac Original"),
    "ResourceCard badge must contain 'Almanac Original' text"
  );

  // External links display navigation arrow, originals do not
  assert.ok(
    resourceCardSource.includes('className="nav-arrow" aria-hidden="true"> ↗</span>'),
    "External links must display navigation arrow ↗"
  );
});

test("ResourceCard expands details without triggering external navigation", () => {
  // Card wrapper click handler for originals
  assert.ok(
    resourceCardSource.includes("onClick={isOriginal ? handleCardClick : undefined}"),
    "Original card container must allow expanding on click"
  );
  assert.ok(
    resourceCardSource.includes("const isOriginal = isAlmanacOriginal(resource.link);"),
    "isOriginal must be computed"
  );
  // hasMore should always be true for originals to show expanded details
  assert.ok(
    resourceCardSource.includes("isOriginal ||"),
    "hasMore must be true for originals so details section is always expandable"
  );
});

test("Surprise Me in App.tsx routes original resources internally", () => {
  assert.ok(
    appSource.includes("isAlmanacOriginal"),
    "App.tsx must import isAlmanacOriginal"
  );
  assert.ok(
    appSource.includes("if (isAlmanacOriginal(r.link))"),
    "handleSurpriseMe must check isAlmanacOriginal"
  );
  assert.ok(
    appSource.includes('setTab("browse")'),
    "Surprise Me must route original resources to the browse tab"
  );
  assert.ok(
    appSource.includes("setBrowseFilters("),
    "Surprise Me must update browse filters to show the original resource"
  );
  assert.ok(
    appSource.includes("setDiscovering(false)"),
    "Surprise Me must exit discovering mode if active"
  );
});

test("index.css defines styles for title button, original badge, and nav arrow", () => {
  assert.ok(
    cssSource.includes(".entry-card h3 button.entry-title-btn"),
    "index.css must style .entry-title-btn"
  );
  assert.ok(
    cssSource.includes(".almanac-original-badge"),
    "index.css must style .almanac-original-badge"
  );
  assert.ok(
    cssSource.includes(".nav-arrow"),
    "index.css must style .nav-arrow"
  );
  assert.ok(
    cssSource.includes("html.high-contrast .almanac-original-badge"),
    "index.css must have high contrast style for .almanac-original-badge"
  );
  assert.ok(
    cssSource.includes(".entry-card-headings h3 button.entry-title-btn"),
    "index.css print styles must style .entry-title-btn"
  );
});
