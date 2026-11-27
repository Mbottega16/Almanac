import { test } from "node:test";
import assert from "node:assert/strict";

import {
  blankLesson,
  emptyByPrinciple,
  lessonFromResource,
  normalize,
  normalizePrinciple,
  parseUdlRationale,
} from "./lessonStudio.ts";
import type { MinimalResource, MyLesson, UdlPrinciple } from "./lessonStudio.ts";

test("MinimalResource accepts learning_outcomes, udl_principles, and udl_rationale", () => {
  const resource: MinimalResource = {
    id: 123,
    link: "https://example.org/lesson-1",
    title: "Intro to Fractions",
    description: "Visual fraction models.",
    subject: "Math",
    grade_band: "3-5",
    duration_minutes: 40,
    materials: "Fraction strips",
    learning_outcomes: [
      "Identify parts of a whole",
      "Represent unit fractions on a number line",
    ],
    udl_principles: ["representation", "engagement"],
    udl_rationale:
      "representation: visual fraction strips; engagement: interactive peer game",
  };

  assert.equal(resource.title, "Intro to Fractions");
  assert.equal(resource.learning_outcomes?.length, 2);
  assert.deepEqual(resource.udl_principles, ["representation", "engagement"]);
  assert.ok(resource.udl_rationale?.includes("visual fraction strips"));
});

test("lessonFromResource combines all learning outcomes into goal", () => {
  const resource: MinimalResource = {
    link: "https://example.org/fractions-deep",
    title: "Deep Dive into Fractions",
    learning_outcomes: [
      "Understand unit fractions as numbers on the line",
      "Compare two fractions with the same denominator",
      "Create equivalent fraction models",
    ],
    description: "Fallback description that should not be used when outcomes exist.",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.goal,
    "Understand unit fractions as numbers on the line\nCompare two fractions with the same denominator\nCreate equivalent fraction models",
    "All learning outcomes should be combined into goal with newline delimiters"
  );
});

test("lessonFromResource trims whitespace and filters blank lines in learning_outcomes", () => {
  const resource: MinimalResource = {
    link: "https://example.org/decimals",
    title: "Understanding Decimals",
    learning_outcomes: [
      "  Convert tenths to hundredths  ",
      "",
      "   ",
      "Model decimals using base-ten blocks",
    ],
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.goal,
    "Convert tenths to hundredths\nModel decimals using base-ten blocks"
  );
});

test("lessonFromResource uses single learning outcome directly without extra delimiters", () => {
  const resource: MinimalResource = {
    link: "https://example.org/single-outcome",
    title: "Single Outcome Lesson",
    learning_outcomes: ["Students will be able to balance simple chemical equations."],
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.goal,
    "Students will be able to balance simple chemical equations."
  );
});

test("lessonFromResource falls back to description when learning_outcomes is empty or null", () => {
  const withEmptyArray: MinimalResource = {
    link: "https://example.org/empty-outcomes",
    description: "Overview of early American history.",
    learning_outcomes: [],
  };
  assert.equal(
    lessonFromResource(withEmptyArray).goal,
    "Overview of early American history."
  );

  const withNullOutcomes: MinimalResource = {
    link: "https://example.org/null-outcomes",
    description: "Overview of ecosystems.",
    learning_outcomes: null,
  };
  assert.equal(
    lessonFromResource(withNullOutcomes).goal,
    "Overview of ecosystems."
  );

  const withUndefinedOutcomes: MinimalResource = {
    link: "https://example.org/undefined-outcomes",
    description: "Geometry fundamentals.",
  };
  assert.equal(
    lessonFromResource(withUndefinedOutcomes).goal,
    "Geometry fundamentals."
  );

  const withBlankDescriptionAndNoOutcomes: MinimalResource = {
    link: "https://example.org/blank",
  };
  assert.equal(lessonFromResource(withBlankDescriptionAndNoOutcomes).goal, "");
});

test("lessonFromResource parses semicolon-separated udl_rationale into notes[principle]", () => {
  const resource: MinimalResource = {
    link: "https://example.org/multimodal",
    title: "Multimodal Ecology",
    udl_rationale:
      "engagement: real conversational audio gives purpose beyond vocabulary drilling; representation: lessons pair audio with vocabulary lists and study notes",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.notes.engagement,
    "real conversational audio gives purpose beyond vocabulary drilling"
  );
  assert.equal(
    lesson.notes.representation,
    "lessons pair audio with vocabulary lists and study notes"
  );
  assert.equal(
    lesson.notes.action_expression,
    "",
    "Unspecified principle notes should remain empty string"
  );
});

test("lessonFromResource parses newline-separated udl_rationale across all 3 principles", () => {
  const resource: MinimalResource = {
    link: "https://example.org/full-udl",
    title: "Comprehensive Physics",
    udl_rationale: [
      "engagement: student choice of inquiry topic and interactive simulations",
      "representation: dual visual diagrams, audio captions, and glossary chips",
      "action_expression: multiple options for demonstrating mastery including lab report or video presentation",
    ].join("\n"),
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.notes.engagement,
    "student choice of inquiry topic and interactive simulations"
  );
  assert.equal(
    lesson.notes.representation,
    "dual visual diagrams, audio captions, and glossary chips"
  );
  assert.equal(
    lesson.notes.action_expression,
    "multiple options for demonstrating mastery including lab report or video presentation"
  );
});

test("lessonFromResource normalizes principle names with capital letters, spaces, ampersands, and dashes", () => {
  const resource: MinimalResource = {
    link: "https://example.org/varied-syntax",
    title: "Syntax Variations",
    udl_rationale:
      "Engagement - authentic real-world problem scenario; Representation: bilingual glossaries and transcripts; Action & Expression: hands-on clay modeling",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.notes.engagement,
    "authentic real-world problem scenario"
  );
  assert.equal(
    lesson.notes.representation,
    "bilingual glossaries and transcripts"
  );
  assert.equal(
    lesson.notes.action_expression,
    "hands-on clay modeling"
  );
});

test("lessonFromResource supports 'action and expression', 'action-expression', and 'action' / 'expression' aliases", () => {
  const r1: MinimalResource = {
    link: "https://example.org/alias-1",
    udl_rationale: "Action and Expression: oral presentation or infographic",
  };
  assert.equal(
    lessonFromResource(r1).notes.action_expression,
    "oral presentation or infographic"
  );

  const r2: MinimalResource = {
    link: "https://example.org/alias-2",
    udl_rationale: "action-expression: coding interactive sketch",
  };
  assert.equal(
    lessonFromResource(r2).notes.action_expression,
    "coding interactive sketch"
  );
});

test("lessonFromResource combines multiple rationale lines for the same principle with newline", () => {
  const resource: MinimalResource = {
    link: "https://example.org/multi-representation",
    udl_rationale:
      "representation: visual fraction bars\nrepresentation: audio read-aloud support",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.notes.representation,
    "visual fraction bars\naudio read-aloud support"
  );
});

test("lessonFromResource populates notes using udl_principles when rationale lacks principle prefix", () => {
  const resource: MinimalResource = {
    link: "https://example.org/unprefixed-rationale",
    udl_principles: ["representation"],
    udl_rationale: "Provides dual visual/tactile representations of parts to a whole.",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.notes.representation,
    "Provides dual visual/tactile representations of parts to a whole."
  );
  assert.equal(lesson.notes.engagement, "");
  assert.equal(lesson.notes.action_expression, "");
});

test("lessonFromResource ignores machine-tagged 'auto-tagged from format'", () => {
  const resource: MinimalResource = {
    link: "https://example.org/auto-tagged",
    udl_principles: ["representation", "engagement"],
    udl_rationale: "auto-tagged from format",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(lesson.notes.engagement, "");
  assert.equal(lesson.notes.representation, "");
  assert.equal(lesson.notes.action_expression, "");
});

test("lessonFromResource handles null, undefined, or empty udl_rationale gracefully", () => {
  const r1 = lessonFromResource({ link: "https://example.org/r1", udl_rationale: null });
  assert.deepEqual(r1.notes, { engagement: "", representation: "", action_expression: "" });

  const r2 = lessonFromResource({ link: "https://example.org/r2", udl_rationale: undefined });
  assert.deepEqual(r2.notes, { engagement: "", representation: "", action_expression: "" });

  const r3 = lessonFromResource({ link: "https://example.org/r3", udl_rationale: "   " });
  assert.deepEqual(r3.notes, { engagement: "", representation: "", action_expression: "" });
});

test("normalizePrinciple correctly identifies and canonicalizes valid UDL principle labels", () => {
  assert.equal(normalizePrinciple("engagement"), "engagement");
  assert.equal(normalizePrinciple("Engagement"), "engagement");
  assert.equal(normalizePrinciple("ENGAGEMENT"), "engagement");

  assert.equal(normalizePrinciple("representation"), "representation");
  assert.equal(normalizePrinciple("Representation"), "representation");

  assert.equal(normalizePrinciple("action_expression"), "action_expression");
  assert.equal(normalizePrinciple("action-expression"), "action_expression");
  assert.equal(normalizePrinciple("Action & Expression"), "action_expression");
  assert.equal(normalizePrinciple("Action and Expression"), "action_expression");
  assert.equal(normalizePrinciple("action/expression"), "action_expression");
  assert.equal(normalizePrinciple("action"), "action_expression");
  assert.equal(normalizePrinciple("expression"), "action_expression");

  assert.equal(normalizePrinciple("unknown_principle"), null);
  assert.equal(normalizePrinciple(""), null);
});

test("normalize preserves pre-populated notes and goal from imported lesson", () => {
  const imported = lessonFromResource({
    link: "https://example.org/import-test",
    title: "Photosynthesis Lab",
    learning_outcomes: ["Model the light-dependent reactions"],
    udl_rationale: "representation: color-coded molecular diagrams",
  });

  const normalized = normalize(imported);
  assert.equal(normalized.goal, "Model the light-dependent reactions");
  assert.equal(
    normalized.notes.representation,
    "color-coded molecular diagrams"
  );
  assert.equal(normalized.baseLink, "https://example.org/import-test");
});
