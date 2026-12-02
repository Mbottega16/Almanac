import { test } from "node:test";
import assert from "node:assert/strict";

import {
  gradesLine,
  leadSentences,
  planOpening,
  previewChecklist,
  previewKind,
  splitMaterials,
  udlChecklist,
} from "./preview.ts";

const PRINCIPLES = ["engagement", "representation", "action_expression"] as const;

test("materials split on semicolons, keeping commas inside an item", () => {
  assert.deepEqual(splitMaterials("Jump ropes, basketballs; a digital device."), [
    "Jump ropes, basketballs",
    "A digital device",
  ]);
});

test("materials split on commas outside parentheses only", () => {
  assert.deepEqual(splitMaterials("Four balls (e.g. tennis, golf), stopwatch, worksheets"), [
    "Four balls (e.g. tennis, golf)",
    "Stopwatch",
    "Worksheets",
  ]);
});

test("a sentence about materials stays one line", () => {
  assert.deepEqual(splitMaterials("Varies by lesson, typically paper and manipulatives"), [
    "Varies by lesson, typically paper and manipulatives",
  ]);
  assert.deepEqual(splitMaterials("Paper, usually in colors"), ["Paper, usually in colors"]);
});

test("empty materials give no items, and repeats are dropped", () => {
  assert.deepEqual(splitMaterials(null), []);
  assert.deepEqual(splitMaterials("  "), []);
  assert.deepEqual(splitMaterials("glue; Glue; tape"), ["Glue", "Tape"]);
});

test("the checklist prefers materials, then outcomes, then nothing", () => {
  const withBoth = previewChecklist({
    materials: "a; b; c; d; e; f",
    learning_outcomes: ["learn"],
    audience: "students",
  });
  assert.equal(withBoth?.title, "What you need");
  assert.equal(withBoth?.items.length, 4);
  assert.equal(withBoth?.more, 2);

  const outcomes = previewChecklist({ materials: null, learning_outcomes: ["Count to ten"], audience: "students" });
  assert.deepEqual(outcomes, { title: "Students will", items: ["Count to ten"], more: 0 });

  const pd = previewChecklist({ materials: null, learning_outcomes: ["Plan with UDL"], audience: "educators" });
  assert.equal(pd?.title, "You will");

  assert.equal(previewChecklist({ materials: null, learning_outcomes: [], audience: "students" }), null);
});

test("the box heading says what size of thing this is", () => {
  const labels = { unit: "Unit" };
  const base = { granularity: "specific", scope: "lesson", audience: "students" as const, resource_type: "video" };
  assert.equal(previewKind(base, labels), "Video");
  assert.equal(previewKind({ ...base, resource_type: "article/text" }, labels), "Article / text");
  assert.equal(previewKind({ ...base, scope: "unit" }, labels), "Unit");
  assert.equal(previewKind({ ...base, granularity: "collection" }, labels), "Browse page");
  assert.equal(previewKind({ ...base, resource_type: null }, labels), "Resource");
});

test("grades and ages read as one line", () => {
  assert.equal(gradesLine({ grade_band: "3-5", age_min: 8, age_max: 11 }), "Grades 3-5, ages 8–11");
  assert.equal(gradesLine({ grade_band: "All", age_min: 4, age_max: 18 }), "All grades");
  assert.equal(gradesLine({ grade_band: null, age_min: null, age_max: null }), null);
});

test("a summary is the first sentence, or two when the first says little", () => {
  const long = "A visual model that builds fraction sense through play.";
  assert.equal(leadSentences(`${long} More follows.`), long);
  assert.equal(leadSentences("What are fractions? Parts of a whole. Third."), "What are fractions? Parts of a whole.");
  assert.equal(leadSentences("No full stop"), "No full stop");
  assert.equal(leadSentences("Version 2.5 of the kit adds a sorting game for pairs. Next."), "Version 2.5 of the kit adds a sorting game for pairs.");
  assert.ok(leadSentences("word ".repeat(80)).endsWith("…"));
});

test("the plan preview takes the first non-blank lines", () => {
  assert.deepEqual(planOpening("One\n\nTwo\nThree\nFour\nFive", 3), ["One", "Two", "Three"]);
  assert.deepEqual(planOpening(null), []);
});

test("an untagged record has no UDL checklist, so no false dashes", () => {
  assert.equal(udlChecklist([], PRINCIPLES), null);
  assert.equal(udlChecklist(undefined, PRINCIPLES), null);
  assert.deepEqual(
    udlChecklist(["representation"], PRINCIPLES)?.map((r) => r.supported),
    [false, true, false]
  );
});
