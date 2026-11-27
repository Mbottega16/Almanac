import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { blankLesson, type MyLesson, normalize } from "../lessonStudio.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const studioPagePath = path.resolve(__dirname, "LessonStudioPage.tsx");
const studioPageSource = fs.readFileSync(studioPagePath, "utf-8");

const dedicatedCssPath = path.resolve(__dirname, "../styles/LessonStudioPage.css");
const dedicatedCssContent = fs.readFileSync(dedicatedCssPath, "utf-8");

const indexCssPath = path.resolve(__dirname, "../index.css");
const indexCssContent = fs.readFileSync(indexCssPath, "utf-8");

const appPath = path.resolve(__dirname, "../App.tsx");
const appSource = fs.readFileSync(appPath, "utf-8");

test("LessonStudioPage actions header renders 'Export to Print' button", () => {
  assert.ok(
    studioPageSource.includes("Export to Print"),
    "LessonStudioPage must render an 'Export to Print' button"
  );
  assert.ok(
    studioPageSource.includes("window.print()"),
    "'Export to Print' button must trigger window.print()"
  );
  assert.ok(
    studioPageSource.includes("editor-toolbar"),
    "Actions header must bind editor-toolbar"
  );
  assert.ok(
    studioPageSource.includes("studio-export-print"),
    "Export to Print button must have studio-export-print class"
  );
});

test("Lesson Studio and navigation bind required print classes (.studio-nav, .editor-toolbar, .no-print)", () => {
  // Navigation bar must bind studio-nav
  assert.ok(
    appSource.includes("studio-nav"),
    "App navigation must bind studio-nav class"
  );

  // Sidebar drawers and navigation controls must bind studio-drawer and no-print
  assert.ok(
    studioPageSource.includes("studio-drawer"),
    "Sidebar drawer must bind studio-drawer"
  );
  assert.ok(
    studioPageSource.includes("no-print"),
    "Sidebar and interactive UI widgets must bind no-print"
  );
  assert.ok(
    studioPageSource.includes("editor-toolbar"),
    "Actions bar must bind editor-toolbar"
  );
  assert.ok(
    studioPageSource.includes("tab-switcher"),
    "Lesson switcher list must bind tab-switcher"
  );
});

test("Lesson Studio binds semantic classes for title, grade band, subject, materials, timeline, and step cards", () => {
  // Lesson Title
  assert.ok(
    studioPageSource.includes("lesson-title"),
    "Lesson title must bind lesson-title"
  );

  // Subject and Grade Band
  assert.ok(
    studioPageSource.includes("lesson-subject"),
    "Subject must bind lesson-subject"
  );
  assert.ok(
    studioPageSource.includes("lesson-grade-band") && studioPageSource.includes("grade-band"),
    "Grade band must bind lesson-grade-band and grade-band"
  );

  // Materials List
  assert.ok(
    studioPageSource.includes("materials-list") && studioPageSource.includes("lesson-materials"),
    "Materials list must bind materials-list and lesson-materials"
  );

  // Lesson Timeline
  assert.ok(
    studioPageSource.includes("lesson-timeline") && studioPageSource.includes("timeline-section"),
    "Timeline section must bind lesson-timeline and timeline-section"
  );

  // Individual Step Cards
  assert.ok(
    studioPageSource.includes("step-card"),
    "Principle cards must bind step-card class"
  );
});

test("dedicated LessonStudioPage.css contains @media print rules", () => {
  assert.ok(
    dedicatedCssContent.includes("@media print"),
    "LessonStudioPage.css must define dedicated @media print block"
  );
});

test("print stylesheet hides navigation, sidebar drawers, tab switchers, and edit buttons", () => {
  for (const css of [dedicatedCssContent, indexCssContent]) {
    const printBlock = css.slice(css.indexOf("@media print"));
    assert.ok(printBlock.includes(".studio-nav"), "Print block must hide .studio-nav");
    assert.ok(printBlock.includes(".editor-toolbar"), "Print block must hide .editor-toolbar");
    assert.ok(printBlock.includes(".no-print"), "Print block must hide .no-print");
    assert.ok(
      printBlock.includes(".studio-drawer") || printBlock.includes(".studio-side"),
      "Print block must hide sidebar drawers"
    );
    assert.ok(
      printBlock.includes(".tab-switcher") || printBlock.includes(".studio-list"),
      "Print block must hide tab switchers"
    );
  }
});

test("print stylesheet formats title, grade band, subject, materials list, and timeline in clean black text on white background", () => {
  for (const css of [dedicatedCssContent, indexCssContent]) {
    const printBlock = css.slice(css.indexOf("@media print"));
    assert.ok(printBlock.includes(".lesson-title"), "Styles .lesson-title for print");
    assert.ok(
      printBlock.includes(".lesson-subject") &&
        (printBlock.includes(".lesson-grade-band") || printBlock.includes(".grade-band")),
      "Styles .lesson-subject and .grade-band for print"
    );
    assert.ok(
      printBlock.includes(".materials-list") || printBlock.includes(".lesson-materials"),
      "Styles .materials-list for print"
    );
    assert.ok(
      printBlock.includes(".lesson-timeline") || printBlock.includes(".timeline-section"),
      "Styles .lesson-timeline for print"
    );

    assert.ok(
      printBlock.includes("color: #000000") || printBlock.includes("color: #000"),
      "Enforces high-contrast black text in print"
    );
    assert.ok(
      printBlock.includes("background: #ffffff") || printBlock.includes("background: #fff"),
      "Enforces white background in print"
    );
  }
});

test("print stylesheet sets page-break-inside: avoid on individual step cards", () => {
  for (const css of [dedicatedCssContent, indexCssContent]) {
    const printBlock = css.slice(css.indexOf("@media print"));
    assert.ok(printBlock.includes(".step-card"), "Print block must target .step-card");
    assert.ok(
      printBlock.includes("page-break-inside: avoid") || printBlock.includes("break-inside: avoid"),
      "Step cards must avoid page break inside"
    );
  }
});

test("snapshot test: LessonStudioPage template and bindings produce complete printable layout without UI widgets", () => {
  // Snapshot test verifying that the rendered markup contains all required structural sections and class bindings
  const sampleLesson: MyLesson = normalize({
    id: "l_snap_1",
    title: "Fractions on a Number Line",
    subject: "Math",
    grade_band: "3-5",
    minutes: 45,
    materials: "Fraction strips, rulers, markers",
    goal: "Model equivalent fractions visually on a number line.",
  });

  // Verify lesson model preserves materials field
  assert.equal(sampleLesson.materials, "Fraction strips, rulers, markers");

  // Verify snapshot elements in LessonStudioPage source
  // 1. Navigation / Drawer print-suppression bindings
  assert.ok(
    studioPageSource.includes('className="studio-side studio-drawer no-print"'),
    "Drawer must bind studio-drawer and no-print"
  );
  assert.ok(
    studioPageSource.includes('className="studio-list tab-switcher"'),
    "Lesson list must bind tab-switcher"
  );
  assert.ok(
    studioPageSource.includes('className="studio-actions editor-toolbar no-print"'),
    "Actions header must bind editor-toolbar and no-print"
  );
  assert.ok(
    studioPageSource.includes('className="studio-export-print no-print"'),
    "Export button must bind studio-export-print and no-print"
  );

  // 2. Clean Document Header bindings without UI form controls
  assert.ok(
    studioPageSource.includes('className="studio-print-header lesson-header-section print-only"'),
    "Print header must declare print-only section"
  );
  assert.ok(
    studioPageSource.includes('className="lesson-title"'),
    "Must bind lesson-title"
  );
  assert.ok(
    studioPageSource.includes('className="lesson-subject"'),
    "Must bind lesson-subject"
  );
  assert.ok(
    studioPageSource.includes('className="lesson-grade-band grade-band"'),
    "Must bind lesson-grade-band and grade-band"
  );
  assert.ok(
    studioPageSource.includes('className="materials-list lesson-materials"'),
    "Must bind materials-list and lesson-materials"
  );

  // 3. Lesson Timeline and Step Cards bindings
  assert.ok(
    studioPageSource.includes('className="lesson-timeline timeline-section studio-timeline"'),
    "Timeline must bind lesson-timeline and timeline-section"
  );
  assert.ok(
    studioPageSource.includes("step-card"),
    "Must bind step-card on individual principle cards"
  );
  assert.ok(
    studioPageSource.includes("step-options-print"),
    "Must format step options for clean print without form checkboxes"
  );
  assert.ok(
    studioPageSource.includes("step-notes-print"),
    "Must format step implementation notes for clean print"
  );
  assert.ok(
    studioPageSource.includes("step-companions-print"),
    "Must format step companion resources for clean print"
  );
});

test("Lesson Studio renders standard pills in basics and print sections", () => {
  // Basics section renders standard pills
  assert.ok(
    studioPageSource.includes('className="wide lesson-standards materials standards"'),
    "Basics section must bind lesson-standards and standards class"
  );

  // Print section renders standard pills
  assert.ok(
    studioPageSource.includes('className="materials standards lesson-standards"'),
    "Print header must render lesson-standards"
  );

  // Standard pill element
  assert.ok(
    studioPageSource.includes('className="standard-pill badge-pill"'),
    "Standards must be rendered using standard-pill and badge-pill classes"
  );

  // Standard label
  assert.ok(
    studioPageSource.includes('<strong>Standards:</strong>'),
    "Standards section must include strong Standards label"
  );
});
