import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const cssPath = path.resolve(__dirname, "index.css");
const cssContent = fs.readFileSync(cssPath, "utf-8");

test("index.css contains @media print stylesheet", () => {
  assert.ok(cssContent.includes("@media print"), "Stylesheet must contain @media print block");
});

test("print stylesheet hides navigation bar and headers", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(printBlock.includes(".app-header"), "Hides .app-header");
  assert.ok(printBlock.includes(".app-nav"), "Hides .app-nav");
  assert.ok(printBlock.includes(".welcome-hero"), "Hides .welcome-hero");
  assert.ok(printBlock.includes("nav,"), "Hides nav element");
});

test("print stylesheet hides search inputs and filter controls", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(printBlock.includes(".filter-bar"), "Hides .filter-bar");
  assert.ok(printBlock.includes(".audience-switch"), "Hides .audience-switch");
  assert.ok(printBlock.includes(".refine-panel") || printBlock.includes(".refine-row"), "Hides refine controls");
});

test("print stylesheet hides pagination buttons", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(printBlock.includes(".load-more"), "Hides .load-more pagination button");
});

test("print stylesheet hides footers", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(printBlock.includes("footer,"), "Hides footer element");
  assert.ok(printBlock.includes(".app-footer"), "Hides .app-footer");
});

test("print stylesheet formats resource cards with clean margins and avoids page breaks inside", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(
    printBlock.includes("break-inside: avoid") || printBlock.includes("page-break-inside: avoid"),
    "Resource cards must avoid break inside in print"
  );
  assert.ok(printBlock.includes(".entries-grid"), "Entries grid is styled for print");
  assert.ok(printBlock.includes(".entry-card"), "Entry card is styled for print");
});

test("print stylesheet displays visible destination URLs and expanded details", () => {
  // On screen .entry-card-url is hidden
  assert.ok(
    cssContent.includes(".entry-card-url {\n  display: none;\n}"),
    ".entry-card-url must be hidden on screen"
  );

  // In print .entry-card-url is visible
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(
    printBlock.includes(".entry-card-url"),
    "Print block must style .entry-card-url"
  );
  assert.ok(
    printBlock.includes(".entry-details"),
    "Print block must style .entry-details for expanded printout"
  );
});

test("print stylesheet provides high-contrast text and borders", () => {
  const printBlock = cssContent.slice(cssContent.indexOf("@media print"));
  assert.ok(printBlock.includes("color: #000000") || printBlock.includes("color: #000"), "Uses high-contrast black text");
  assert.ok(printBlock.includes("background: #ffffff") || printBlock.includes("background: #fff"), "Uses clean white background");
});
