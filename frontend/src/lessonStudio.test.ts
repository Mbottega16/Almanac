import { test } from "node:test";
import assert from "node:assert/strict";

import {
  blankLesson,
  cloneLesson,
  emptyByPrinciple,
  lessonFromResource,
  normalize,
  normalizePrinciple,
  parseUdlRationale,
  toMarkdown,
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

test("MinimalResource accepts standards string and standard_codes array", () => {
  const resource: MinimalResource = {
    link: "https://example.org/fractions-std",
    title: "Fractions on a Number Line",
    standards: "CCSS.MATH.CONTENT.3.NF.A.2",
    standard_codes: ["CCSS.MATH.CONTENT.3.NF.A.2", "CCSS.MATH.CONTENT.3.NF.A.2.A"],
  };

  assert.equal(resource.standards, "CCSS.MATH.CONTENT.3.NF.A.2");
  assert.deepEqual(resource.standard_codes, [
    "CCSS.MATH.CONTENT.3.NF.A.2",
    "CCSS.MATH.CONTENT.3.NF.A.2.A",
  ]);
});

test("lessonFromResource populates standards and standard_codes from resource", () => {
  const resource: MinimalResource = {
    link: "https://example.org/fractions-std",
    title: "Fractions on a Number Line",
    subject: "Math",
    grade_band: "3-5",
    standards: "CCSS.MATH.CONTENT.3.NF.A.2",
    standard_codes: ["CCSS.MATH.CONTENT.3.NF.A.2", "CCSS.MATH.CONTENT.3.NF.A.2.A"],
  };

  const lesson = lessonFromResource(resource);
  assert.equal(lesson.standards, "CCSS.MATH.CONTENT.3.NF.A.2");
  assert.deepEqual(lesson.standard_codes, [
    "CCSS.MATH.CONTENT.3.NF.A.2",
    "CCSS.MATH.CONTENT.3.NF.A.2.A",
  ]);
});

test("lessonFromResource derives standard_codes when only standards string is given", () => {
  const resource: MinimalResource = {
    link: "https://example.org/science-ngss",
    title: "Ecosystems and Food Webs",
    standards: "MS-LS2-1, MS-LS2-3",
  };

  const lesson = lessonFromResource(resource);
  assert.equal(lesson.standards, "MS-LS2-1, MS-LS2-3");
  assert.deepEqual(lesson.standard_codes, ["MS-LS2-1", "MS-LS2-3"]);
});

test("lessonFromResource derives standards string when only standard_codes is given", () => {
  const resource: MinimalResource = {
    link: "https://example.org/ela-standards",
    title: "Reading Comprehension",
    standard_codes: ["CCSS.ELA-LITERACY.RI.4.1", "CCSS.ELA-LITERACY.RI.4.2"],
  };

  const lesson = lessonFromResource(resource);
  assert.equal(
    lesson.standards,
    "CCSS.ELA-LITERACY.RI.4.1, CCSS.ELA-LITERACY.RI.4.2"
  );
  assert.deepEqual(lesson.standard_codes, [
    "CCSS.ELA-LITERACY.RI.4.1",
    "CCSS.ELA-LITERACY.RI.4.2",
  ]);
});

test("blankLesson initializes empty standards and standard_codes array", () => {
  const lesson = blankLesson();
  assert.equal(lesson.standards, "");
  assert.deepEqual(lesson.standard_codes, []);
});

test("normalize preserves standards and standard_codes", () => {
  const lesson = normalize({
    id: "l_test_norm",
    title: "Geometry Proofs",
    standards: "HSG-CO.C.9",
    standard_codes: ["HSG-CO.C.9"],
  });

  assert.equal(lesson.standards, "HSG-CO.C.9");
  assert.deepEqual(lesson.standard_codes, ["HSG-CO.C.9"]);
});

test("normalize safely defaults standards and standard_codes when missing", () => {
  const lesson = normalize({
    id: "l_test_missing",
    title: "Art History",
  });

  assert.equal(lesson.standards, "");
  assert.deepEqual(lesson.standard_codes, []);
});

test("toMarkdown includes **Standards:** when standards or standard_codes is present", () => {
  const lesson: MyLesson = {
    id: "l_md_1",
    title: "Fractions on a Number Line",
    subject: "Math",
    grade_band: "3-5",
    minutes: 45,
    goal: "Represent fractions on a number line diagram.",
    materials: "Fraction strips and number lines",
    standards: "CCSS.MATH.CONTENT.3.NF.A.2",
    standard_codes: ["CCSS.MATH.CONTENT.3.NF.A.2"],
    baseTitle: "Visual Fractions",
    baseLink: "https://example.org/visual-fractions",
    tweaks: {
      engagement: ["choice"],
      representation: ["visual"],
      action_expression: ["tools"],
    },
    notes: {
      engagement: "Students select problem context",
      representation: "Visual number lines",
      action_expression: "Manipulative strips",
    },
    companions: [
      {
        id: 99,
        title: "Fraction Strips Printable",
        link: "https://example.org/strips",
        principle: "representation",
      },
    ],
    updated: new Date().toISOString(),
  };

  const md = toMarkdown(lesson);
  assert.ok(
    md.includes("**Standards:** CCSS.MATH.CONTENT.3.NF.A.2"),
    "Markdown must include **Standards:** CCSS.MATH.CONTENT.3.NF.A.2"
  );
  assert.ok(md.includes("# Fractions on a Number Line"));
  assert.ok(md.includes("Math · 3-5 · 45 min"));
  assert.ok(md.includes("Based on: Visual Fractions (https://example.org/visual-fractions)"));
  assert.ok(md.includes("**Goal:** Represent fractions on a number line diagram."));
  assert.ok(md.includes("**Materials:** Fraction strips and number lines"));
  assert.ok(md.includes("## Representation"));
  assert.ok(md.includes("- Add visuals"));
  assert.ok(md.includes("Visual number lines"));
  assert.ok(md.includes("- Fraction Strips Printable (https://example.org/strips)"));
});

test("toMarkdown joins standard_codes when standards string is empty", () => {
  const lesson: MyLesson = {
    id: "l_md_codes",
    title: "Matter and Interactions",
    subject: "Science",
    grade_band: "5",
    minutes: 30,
    goal: "Develop a model to describe that matter is made of particles.",
    standards: "",
    standard_codes: ["5-PS1-1", "5-PS1-2"],
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [],
    updated: new Date().toISOString(),
  };

  const md = toMarkdown(lesson);
  assert.ok(
    md.includes("**Standards:** 5-PS1-1, 5-PS1-2"),
    "Markdown must format standard_codes as comma-separated under **Standards:**"
  );
});

test("toMarkdown omits **Standards:** when neither standards nor standard_codes is present", () => {
  const lesson: MyLesson = {
    id: "l_md_no_std",
    title: "Free Inquiry",
    subject: "General",
    grade_band: "All",
    minutes: 20,
    goal: "Explore personal interests.",
    standards: "",
    standard_codes: [],
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [],
    updated: new Date().toISOString(),
  };

  const md = toMarkdown(lesson);
  assert.equal(
    md.includes("**Standards:**"),
    false,
    "Markdown must not include **Standards:** when empty"
  );
});

test("Creating a lesson from a resource retains standards tags in UI model and markdown export", () => {
  const resource: MinimalResource = {
    id: 42,
    link: "https://example.org/ocean-ecosystems",
    title: "Ocean Ecosystems",
    description: "Marine biology unit for middle grades.",
    subject: "Science",
    grade_band: "6-8",
    duration_minutes: 50,
    materials: "Lab sheets, water samples",
    standards: "MS-LS2-1, MS-LS2-2",
    standard_codes: ["MS-LS2-1", "MS-LS2-2"],
    learning_outcomes: ["Analyze resource availability effects on organisms"],
    udl_principles: ["representation"],
    udl_rationale: "representation: visual food web diagrams",
  };

  // 1. Create lesson from resource
  const lesson = lessonFromResource(resource);

  // 2. Retains standards tags in MyLesson model
  assert.equal(lesson.standards, "MS-LS2-1, MS-LS2-2");
  assert.deepEqual(lesson.standard_codes, ["MS-LS2-1", "MS-LS2-2"]);

  // 3. Serialized markdown export contains **Standards:**
  const md = toMarkdown(lesson);
  assert.ok(
    md.includes("**Standards:** MS-LS2-1, MS-LS2-2"),
    "Markdown export must contain standards from original resource"
  );
  assert.ok(md.includes("# Ocean Ecosystems"));
  assert.ok(md.includes("Science · 6-8 · 50 min"));
  assert.ok(md.includes("**Goal:** Analyze resource availability effects on organisms"));
  assert.ok(md.includes("## Representation"));
  assert.ok(md.includes("visual food web diagrams"));
});

test("cloneLesson generates a new unique lesson ID different from original ID and distinct on repeat calls", () => {
  const original = normalize({
    id: "l_original_123",
    title: "Geometry Proofs",
  });

  const clone1 = cloneLesson(original);
  const clone2 = cloneLesson(original);

  assert.ok(clone1.id, "Clone must have an ID");
  assert.ok(clone2.id, "Clone must have an ID");
  assert.notEqual(clone1.id, original.id, "Clone ID must differ from original ID");
  assert.notEqual(clone2.id, original.id, "Repeat clone ID must differ from original ID");
  assert.notEqual(clone1.id, clone2.id, "Subsequent clones must receive distinct IDs");
  assert.ok(clone1.id.startsWith("l"), "Clone ID should follow standard 'l' prefix format");
});

test("cloneLesson formats title as 'Copy of ${lesson.title || \"Untitled lesson\"}'", () => {
  const titledLesson = normalize({
    id: "l_titled",
    title: "Intro to Photosynthesis",
  });
  const clonedTitled = cloneLesson(titledLesson);
  assert.equal(
    clonedTitled.title,
    "Copy of Intro to Photosynthesis",
    "Should prepend 'Copy of ' to original title"
  );

  const untitledLesson = normalize({
    id: "l_untitled",
    title: "",
  });
  const clonedUntitled = cloneLesson(untitledLesson);
  assert.equal(
    clonedUntitled.title,
    "Copy of Untitled lesson",
    "Should use 'Copy of Untitled lesson' when original title is empty"
  );

  // Deep clone of an already cloned lesson
  const clonedTwice = cloneLesson(clonedTitled);
  assert.equal(
    clonedTwice.title,
    "Copy of Copy of Intro to Photosynthesis",
    "Should prepend 'Copy of ' again when cloning a clone"
  );
});

test("cloneLesson updates updated timestamp to fresh ISO timestamp", () => {
  const pastTimestamp = "2024-01-01T12:00:00.000Z";
  const original = normalize({
    id: "l_time_test",
    title: "Solar System Unit",
    updated: pastTimestamp,
  });

  const clone = cloneLesson(original);
  assert.notEqual(clone.updated, pastTimestamp, "Clone updated timestamp must be updated");
  assert.ok(
    !isNaN(Date.parse(clone.updated)),
    "Clone updated must be a valid ISO date string"
  );
  assert.ok(
    new Date(clone.updated).getTime() >= new Date(pastTimestamp).getTime(),
    "Clone timestamp must be >= original timestamp"
  );
});

test("cloneLesson deeply clones tweaks with complete isolation", () => {
  const original: MyLesson = {
    id: "l_tweaks_orig",
    title: "Fraction Strips",
    subject: "Math",
    grade_band: "3-5",
    minutes: 40,
    goal: "Model fractions",
    baseTitle: "",
    baseLink: "",
    tweaks: {
      engagement: ["choice-context", "collaboration"],
      representation: ["visual-diagrams"],
      action_expression: ["manipulatives"],
    },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [],
    updated: new Date().toISOString(),
  };

  const clone = cloneLesson(original);

  // 1. Structure equality
  assert.deepEqual(clone.tweaks, original.tweaks);

  // 2. Reference isolation on outer object and per-principle arrays
  assert.notEqual(clone.tweaks, original.tweaks, "Tweaks object reference must differ");
  assert.notEqual(
    clone.tweaks.engagement,
    original.tweaks.engagement,
    "engagement tweaks array reference must differ"
  );
  assert.notEqual(
    clone.tweaks.representation,
    original.tweaks.representation,
    "representation tweaks array reference must differ"
  );
  assert.notEqual(
    clone.tweaks.action_expression,
    original.tweaks.action_expression,
    "action_expression tweaks array reference must differ"
  );

  // 3. Mutating clone tweaks must not affect original
  clone.tweaks.engagement.push("gamification");
  assert.equal(
    original.tweaks.engagement.includes("gamification"),
    false,
    "Mutating clone tweaks must not affect original tweaks"
  );

  // 4. Mutating original tweaks must not affect clone
  original.tweaks.representation.push("closed-captions");
  assert.equal(
    clone.tweaks.representation.includes("closed-captions"),
    false,
    "Mutating original tweaks must not affect clone tweaks"
  );
});

test("cloneLesson deeply clones notes with complete isolation", () => {
  const original: MyLesson = {
    id: "l_notes_orig",
    title: "Civics Discussion",
    subject: "Social Studies",
    grade_band: "9-12",
    minutes: 45,
    goal: "Debate public policies",
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: {
      engagement: "Provide student debate role options",
      representation: "Bilingual vocabulary glossaries",
      action_expression: "Written or oral defense options",
    },
    companions: [],
    updated: new Date().toISOString(),
  };

  const clone = cloneLesson(original);

  // 1. Value equality
  assert.deepEqual(clone.notes, original.notes);

  // 2. Reference isolation
  assert.notEqual(clone.notes, original.notes, "Notes object reference must differ");

  // 3. Mutating clone notes does not affect original notes
  clone.notes.engagement = "Modified clone notes";
  assert.equal(
    original.notes.engagement,
    "Provide student debate role options",
    "Mutating clone notes must not affect original notes"
  );

  // 4. Mutating original notes does not affect clone notes
  original.notes.representation = "Modified original notes";
  assert.equal(
    clone.notes.representation,
    "Bilingual vocabulary glossaries",
    "Mutating original notes must not affect clone notes"
  );
});

test("cloneLesson deeply clones companions array and companion items with complete isolation", () => {
  const original: MyLesson = {
    id: "l_comp_orig",
    title: "Genetics Lab",
    subject: "Science",
    grade_band: "9-12",
    minutes: 60,
    goal: "Model Mendelian inheritance",
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [
      {
        id: 101,
        title: "Punnett Square Interactive",
        link: "https://example.org/punnett",
        principle: "representation",
      },
      {
        id: 102,
        title: "Genetics Simulator",
        link: "https://example.org/sim",
        principle: "action_expression",
      },
    ],
    updated: new Date().toISOString(),
  };

  const clone = cloneLesson(original);

  // 1. Structure equality
  assert.deepEqual(clone.companions, original.companions);

  // 2. Array reference isolation
  assert.notEqual(
    clone.companions,
    original.companions,
    "Companions array reference must differ"
  );

  // 3. Item object reference isolation
  assert.notEqual(
    clone.companions[0],
    original.companions[0],
    "Companion item 0 object reference must differ"
  );
  assert.notEqual(
    clone.companions[1],
    original.companions[1],
    "Companion item 1 object reference must differ"
  );

  // 4. Modifying item properties in clone does not affect original item
  clone.companions[0].title = "Altered Title in Clone";
  assert.equal(
    original.companions[0].title,
    "Punnett Square Interactive",
    "Modifying clone companion property must not alter original companion"
  );

  // 5. Adding new companion to clone does not affect original array
  clone.companions.push({
    id: 103,
    title: "Phenotype Cards",
    link: "https://example.org/cards",
    principle: "engagement",
  });
  assert.equal(
    original.companions.length,
    2,
    "Adding item to clone companions must not affect original companions length"
  );
  assert.equal(clone.companions.length, 3);
});

test("cloneLesson deeply clones standards and standard_codes array with complete isolation", () => {
  const original: MyLesson = {
    id: "l_std_orig",
    title: "Matter and Energy",
    subject: "Science",
    grade_band: "5",
    minutes: 30,
    goal: "Particle nature of matter",
    materials: "Beakers and food coloring",
    standards: "5-PS1-1, 5-PS1-2",
    standard_codes: ["5-PS1-1", "5-PS1-2"],
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [],
    updated: new Date().toISOString(),
  };

  const clone = cloneLesson(original);

  // 1. Value equality
  assert.equal(clone.standards, original.standards);
  assert.deepEqual(clone.standard_codes, original.standard_codes);

  // 2. Reference isolation on standard_codes array
  assert.notEqual(
    clone.standard_codes,
    original.standard_codes,
    "standard_codes array reference must differ"
  );

  // 3. Mutating clone standard_codes array does not affect original
  clone.standard_codes?.push("5-PS1-3");
  assert.equal(
    original.standard_codes?.includes("5-PS1-3"),
    false,
    "Mutating clone standard_codes must not affect original standard_codes"
  );
  assert.equal(original.standard_codes?.length, 2);
  assert.equal(clone.standard_codes?.length, 3);
});

test("cloneLesson preserves all core metadata and formats cleanly in toMarkdown", () => {
  const original: MyLesson = {
    id: "l_full_lesson",
    title: "Ancient Egypt Civilizations",
    subject: "Social Studies",
    grade_band: "6-8",
    minutes: 50,
    goal: "Explain the role of the Nile in agricultural surplus.",
    materials: "Papyrus paper, reed stylus replicas, maps",
    standards: "C3.D2.His.1.6-8",
    standard_codes: ["C3.D2.His.1.6-8"],
    baseTitle: "Nile River Valley",
    baseLink: "https://example.org/nile",
    tweaks: {
      engagement: ["choice"],
      representation: ["visual"],
      action_expression: [],
    },
    notes: {
      engagement: "Student choice of artifact study",
      representation: "Visual topographic maps",
      action_expression: "",
    },
    companions: [
      {
        id: 77,
        title: "Nile Map Interactive",
        link: "https://example.org/nile-map",
        principle: "representation",
      },
    ],
    updated: "2024-05-01T00:00:00.000Z",
  };

  const clone = cloneLesson(original);

  // Preserved fields
  assert.equal(clone.subject, "Social Studies");
  assert.equal(clone.grade_band, "6-8");
  assert.equal(clone.minutes, 50);
  assert.equal(clone.goal, "Explain the role of the Nile in agricultural surplus.");
  assert.equal(clone.materials, "Papyrus paper, reed stylus replicas, maps");
  assert.equal(clone.baseTitle, "Nile River Valley");
  assert.equal(clone.baseLink, "https://example.org/nile");

  // Title transformed
  assert.equal(clone.title, "Copy of Ancient Egypt Civilizations");

  // toMarkdown verification
  const md = toMarkdown(clone);
  assert.ok(md.includes("# Copy of Ancient Egypt Civilizations"));
  assert.ok(md.includes("Social Studies · 6-8 · 50 min"));
  assert.ok(md.includes("Based on: Nile River Valley (https://example.org/nile)"));
  assert.ok(md.includes("**Standards:** C3.D2.His.1.6-8"));
  assert.ok(md.includes("**Goal:** Explain the role of the Nile in agricultural surplus."));
  assert.ok(md.includes("**Materials:** Papyrus paper, reed stylus replicas, maps"));
  assert.ok(md.includes("Visual topographic maps"));
  assert.ok(md.includes("- Nile Map Interactive (https://example.org/nile-map)"));
});
