import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { isAlmanacOriginal } from "../almanacOriginal.ts";
import { lessonFromResource, normalize, loadLessons, saveLessons } from "../lessonStudio.ts";
import type { Resource } from "../api/client.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const resourceCardPath = path.resolve(__dirname, "ResourceCard.tsx");
const resourceCardSource = fs.readFileSync(resourceCardPath, "utf-8");

const browsePagePath = path.resolve(__dirname, "../pages/BrowsePage.tsx");
const browsePageSource = fs.readFileSync(browsePagePath, "utf-8");

const studioPagePath = path.resolve(__dirname, "../pages/LessonStudioPage.tsx");
const studioPageSource = fs.readFileSync(studioPagePath, "utf-8");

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

test("ResourceCard keeps Adapt in Studio under Details, not on the row face", () => {
  // One main action per row (owner, 2026-12-02): Adapt moved under Details.
  assert.ok(
    !resourceCardSource.includes('className="adapt-btn"'),
    "The row must not show a second Adapt button beside the main action"
  );
  const actions = resourceCardSource.slice(resourceCardSource.indexOf('className="entry-card-actions"'));
  assert.ok(actions.length > 0, "ResourceCard.tsx must have an entry-card-actions container");
  assert.ok(!actions.includes("Adapt in Studio"), "Row actions must not include Adapt");
  assert.ok(
    resourceCardSource.indexOf("Adapt in Studio") > resourceCardSource.indexOf('className={`entry-details'),
    "Adapt in Studio must sit inside the details block"
  );
  assert.ok(
    resourceCardSource.includes("onClick={handleAdapt}"),
    "The Adapt button must trigger handleAdapt"
  );
});

test("ResourceCard renders Adapt in Studio button in expanded details view", () => {
  assert.ok(
    resourceCardSource.includes('className="adapt-btn-detail"'),
    "ResourceCard.tsx must render button with class adapt-btn-detail"
  );
  assert.ok(
    resourceCardSource.includes('className="entry-detail-actions"'),
    "ResourceCard.tsx must have entry-detail-actions in expanded details view"
  );
  assert.ok(
    resourceCardSource.includes("Adapt in Studio"),
    "ResourceCard.tsx details button must display 'Adapt in Studio'"
  );
});

test("ResourceCard declares onAdapt callback prop and triggers it with resource", () => {
  assert.ok(
    resourceCardSource.includes("onAdapt?: (resource: Resource) => void"),
    "ResourceCardProps must declare onAdapt callback"
  );
  assert.ok(
    resourceCardSource.includes("onAdapt?.(resource)"),
    "handleAdapt in ResourceCard must pass the resource to onAdapt callback"
  );
});

test("BrowsePage accepts onAdapt prop and forwards it to ResourceCard", () => {
  assert.ok(
    browsePageSource.includes("onAdapt?: (resource: Resource) => void"),
    "BrowsePage props must declare onAdapt callback"
  );
  assert.ok(
    browsePageSource.includes("onAdapt={onAdapt}"),
    "BrowsePage must pass onAdapt to ResourceCard"
  );
});

test("App.tsx defines handleAdapt switching active tab to studio and preloading resource", () => {
  assert.ok(
    appSource.includes("const [studioResource, setStudioResource] = useState<Resource | null>(null);"),
    "App.tsx must maintain studioResource state"
  );
  assert.ok(
    appSource.includes('setTab("studio")'),
    "handleAdapt in App.tsx must switch active tab to studio"
  );
  assert.ok(
    appSource.includes("setStudioResource(resource)"),
    "handleAdapt in App.tsx must preload selected resource into studioResource"
  );
  assert.ok(
    appSource.includes("<BrowsePage"),
    "App.tsx must render BrowsePage"
  );
  assert.ok(
    appSource.includes("onAdapt={handleAdapt}"),
    "App.tsx must pass handleAdapt to BrowsePage"
  );
  assert.ok(
    appSource.includes("initialResource={studioResource}"),
    "App.tsx must pass initialResource to LessonStudioPage"
  );
});

test("lessonFromResource preloads resource metadata into editor lesson structure", () => {
  const mockResource: Resource = {
    id: 42,
    link: "https://example.com/fractions",
    title: "Fractions on a Number Line",
    description: "Interactive visual lesson for teaching 3rd grade fraction concepts.",
    description_source: "manual",
    subject: "Math",
    grade_band: "3-5",
    age_min: 8,
    age_max: 10,
    resource_type: "lesson plan",
    scope: "lesson",
    publisher: "Math Standards Org",
    granularity: "specific",
    duration_minutes: 45,
    materials: "Number lines, fraction tiles",
    learning_outcomes: ["Understand fraction as a number on the number line"],
    cost: "free",
    price_note: null,
    source_site: "Example Math",
    license: "CC-BY",
    standards: "CCSS.MATH.3.NF.A.2",
    standard_codes: ["CCSS.MATH.3.NF.A.2"],
    udl_rationale: "representation: visual fraction bars",
    audience: "students",
    credit_type: null,
    credit_hours: null,
    credit_note: null,
    tags: ["fractions", "visual"],
    udl_principles: ["representation"],
    source: "seed",
    link_status: "ok",
    link_checked_at: null,
    visited_at: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  const lesson = lessonFromResource(mockResource);
  assert.equal(lesson.title, "Fractions on a Number Line");
  assert.equal(lesson.subject, "Math");
  assert.equal(lesson.grade_band, "3-5");
  assert.equal(lesson.minutes, 45);
  assert.equal(lesson.goal, "Understand fraction as a number on the number line");
  assert.equal(lesson.baseTitle, "Fractions on a Number Line");
  assert.equal(lesson.baseLink, "https://example.com/fractions");
  assert.ok(lesson.id.startsWith("l"), "Lesson should have generated ID");
});

test("lessonFromResource falls back to description when learning_outcomes is empty", () => {
  const mockResource: Resource = {
    id: 99,
    link: "almanac-original://prek/all-about-me",
    title: null,
    description: "Self-expression and identity exploration activities for early learners.",
    description_source: "manual",
    subject: "Social Emotional",
    grade_band: "PreK",
    age_min: 3,
    age_max: 5,
    resource_type: "lesson",
    scope: "lesson",
    publisher: null,
    granularity: "specific",
    duration_minutes: null,
    materials: null,
    learning_outcomes: [],
    cost: "free",
    price_note: null,
    source_site: null,
    license: null,
    standards: null,
    standard_codes: [],
    udl_rationale: null,
    audience: "students",
    credit_type: null,
    credit_hours: null,
    credit_note: null,
    tags: ["sel"],
    udl_principles: ["engagement"],
    source: "seed",
    link_status: "ok",
    link_checked_at: null,
    visited_at: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  const lesson = lessonFromResource(mockResource);
  assert.equal(lesson.title, "almanac-original://prek/all-about-me");
  assert.equal(lesson.goal, "Self-expression and identity exploration activities for early learners.");
  assert.equal(lesson.minutes, null);
  assert.equal(lesson.baseLink, "almanac-original://prek/all-about-me");
});

test("LessonStudioPage accepts initialResource and initializes editor state with preloaded lesson", () => {
  assert.ok(
    studioPageSource.includes("initialResource?: Resource | null"),
    "LessonStudioPage must declare initialResource prop"
  );
  assert.ok(
    studioPageSource.includes("lessonFromResource(initialResource)"),
    "LessonStudioPage must convert initialResource via lessonFromResource"
  );
  assert.ok(
    studioPageSource.includes("onClearInitialResource?.()"),
    "LessonStudioPage must notify parent to clear initialResource once preloaded"
  );
});

test("loadLessons and saveLessons persist and normalize lessons properly", () => {
  const mockStorage: Record<string, string> = {};
  const fakeStorage = {
    getItem: (k: string) => mockStorage[k] ?? null,
    setItem: (k: string, v: string) => {
      mockStorage[k] = v;
    },
  };

  const empty = loadLessons(fakeStorage);
  assert.deepEqual(empty, []);

  const lesson = normalize({
    title: "Test Lesson",
    subject: "Science",
  });
  assert.equal(lesson.title, "Test Lesson");
  assert.equal(lesson.subject, "Science");
  assert.deepEqual(lesson.tweaks.engagement, []);

  saveLessons([lesson], fakeStorage);
  const reloaded = loadLessons(fakeStorage);
  assert.equal(reloaded.length, 1);
  assert.equal(reloaded[0].title, "Test Lesson");
});

test("index.css defines styles for adapt-btn, adapt-btn-detail, high-contrast and print mode", () => {
  assert.ok(
    cssSource.includes(".adapt-btn"),
    "index.css must define .adapt-btn"
  );
  assert.ok(
    cssSource.includes(".adapt-btn-detail"),
    "index.css must define .adapt-btn-detail"
  );
  assert.ok(
    cssSource.includes(".entry-card-actions"),
    "index.css must define .entry-card-actions"
  );
  assert.ok(
    cssSource.includes("html.high-contrast .adapt-btn"),
    "index.css must define high contrast styles for adapt button"
  );
  assert.ok(
    cssSource.includes(".adapt-btn,") && cssSource.includes(".adapt-btn-detail,"),
    "index.css print styles must hide adapt buttons in print mode"
  );
});
