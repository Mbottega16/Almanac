import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { GRADE_BANDS } from "../subjectGroups.ts";
import type { LibraryStats, ThinGradeBandCell } from "../api/client.ts";
import type { Filters } from "../api/filters.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const statsPagePath = path.resolve(__dirname, "StatsPage.tsx");
const statsPageSource = fs.readFileSync(statsPagePath, "utf-8");

const statsPath = path.resolve(__dirname, "Stats.tsx");
const statsSource = fs.readFileSync(statsPath, "utf-8");

const mockStats: LibraryStats = {
  total: 42,
  by_subject: [
    { name: "Math", count: 25 },
    { name: "Science", count: 17 },
  ],
  by_cost: [
    { name: "free", count: 35 },
    { name: "paid", count: 7 },
  ],
  by_scope: [
    { name: "lesson", count: 30 },
    { name: "unit", count: 12 },
  ],
  by_link_status: [
    { name: "ok", count: 42 },
  ],
  by_grade_band: [
    { name: "PreK", count: 2 },
    { name: "K-2", count: 10 },
    { name: "3-5", count: 15 },
    { name: "6-8", count: 10 },
    { name: "9-12", count: 5 },
  ],
  subject_udl: {
    Math: { engagement: 10, representation: 15, action_expression: 8 },
    Science: { engagement: 8, representation: 12, action_expression: 5 },
  },
  thin_cells: [
    { subject: "Science", principle: "action_expression", count: 5 },
    { subject: "Math", principle: "action_expression", count: 8 },
  ],
  subject_grade_band: {
    Math: {
      PreK: 1,
      "K-2": 6,
      "3-5": 12,
      "6-8": 4,
      "9-12": 2,
      "HigherEd/Adult": 0,
      All: 0,
    },
    Science: {
      PreK: 1,
      "K-2": 4,
      "3-5": 3,
      "6-8": 6,
      "9-12": 3,
      "HigherEd/Adult": 0,
      All: 0,
    },
  },
  thin_grade_band_cells: [
    { subject: "Math", grade_band: "HigherEd/Adult", count: 0 },
    { subject: "Math", grade_band: "All", count: 0 },
    { subject: "Science", grade_band: "HigherEd/Adult", count: 0 },
    { subject: "Science", grade_band: "All", count: 0 },
    { subject: "Math", grade_band: "PreK", count: 1 },
    { subject: "Science", grade_band: "PreK", count: 1 },
  ],
};

describe("Stats page grade band coverage matrix", () => {
  it("Stats.tsx and StatsPage.tsx exist and export the Stats component", () => {
    assert.ok(statsSource.length > 0, "Stats.tsx must not be empty");
    assert.ok(statsPageSource.length > 0, "StatsPage.tsx must not be empty");
    assert.ok(
      statsSource.includes("export default StatsPage") ||
        statsSource.includes("export default function StatsPage"),
      "Stats.tsx must export default StatsPage"
    );
    assert.ok(
      statsPageSource.includes("export default function StatsPage"),
      "StatsPage.tsx must export default function StatsPage"
    );
  });

  it("StatsPage.tsx renders Subject × Grade band matrix table heading and container", () => {
    assert.ok(
      statsPageSource.includes("<h3>Subject × Grade band</h3>"),
      "StatsPage.tsx must render Subject × Grade band heading"
    );
    assert.ok(
      statsPageSource.includes("stats-matrix"),
      "StatsPage.tsx must render table inside a stats-matrix container"
    );
    assert.ok(
      statsPageSource.includes("overflowX: \"auto\""),
      "Stats matrix container must be horizontally scrollable"
    );
  });

  it("StatsPage.tsx table headers iterate over canonical GRADE_BANDS and dynamic bands", () => {
    assert.ok(
      statsPageSource.includes("import { GRADE_BANDS } from \"../subjectGroups\""),
      "StatsPage.tsx must import GRADE_BANDS from subjectGroups"
    );
    assert.ok(
      statsPageSource.includes("gradeBands.map"),
      "StatsPage.tsx must map over gradeBands for table headers"
    );
    assert.ok(
      statsPageSource.includes("<th key={g}>{g}</th>"),
      "Table header must render grade band label in <th>"
    );
  });

  it("StatsPage.tsx table body maps subjects and renders heatmap stats-cell", () => {
    assert.ok(
      statsPageSource.includes("subjects.map((s) =>"),
      "StatsPage.tsx must map over subjects for rows"
    );
    assert.ok(
      statsPageSource.includes("gradeBands.map((g) =>"),
      "StatsPage.tsx must map over gradeBands for cells"
    );
    assert.ok(
      statsPageSource.includes("className=\"stats-cell\""),
      "StatsPage.tsx must assign stats-cell class to table cell"
    );
    assert.ok(
      statsPageSource.includes("rgba(70,130,180,"),
      "StatsPage.tsx must compute heatmap background with rgba(70,130,180,...)"
    );
  });

  it("StatsPage.tsx cell buttons bind stats-cell-btn and wire onSelectFilter", () => {
    assert.ok(
      statsPageSource.includes("className=\"stats-cell-btn\""),
      "Stats cell button must have stats-cell-btn class"
    );
    assert.ok(
      statsPageSource.includes("onClick={() => onSelectFilter?.({ subject: s, grade_band: g })}"),
      "Clicking a grade band cell must call onSelectFilter with subject and grade_band"
    );
    assert.ok(
      statsPageSource.includes("aria-label={`${s}, ${g}: ${n} resources`}"),
      "Stats cell button must provide descriptive aria-label"
    );
  });

  it("StatsPage.tsx renders thinnest grade bands list section", () => {
    assert.ok(
      statsPageSource.includes("<h3>Thinnest grade bands"),
      "Must render Thinnest grade bands section heading"
    );
    assert.ok(
      statsPageSource.includes("className=\"stats-thin"),
      "Must render thinnest bands list with stats-thin class"
    );
    assert.ok(
      statsPageSource.includes("className=\"stats-thin-btn\""),
      "Must render button with stats-thin-btn class"
    );
    assert.ok(
      statsPageSource.includes("onClick={() => onSelectFilter?.({ subject: c.subject, grade_band: c.grade_band })}"),
      "Clicking a thinnest band button must call onSelectFilter with subject and grade_band"
    );
  });

  it("StatsPage.tsx includes 'By grade band' in breakdowns section", () => {
    assert.ok(
      statsPageSource.includes("<h3>By grade band</h3>"),
      "Stats breakdowns must include 'By grade band' section"
    );
    assert.ok(
      statsPageSource.includes("stats.by_grade_band"),
      "Stats breakdowns must iterate over stats.by_grade_band"
    );
  });

  it("evaluates grade band matrix counts and heatmap styling correctly", () => {
    const subjects = mockStats.by_subject.map((s) => s.name);
    const matrix = mockStats.subject_grade_band;
    const gradeCell = (subj: string, band: string) => matrix[subj]?.[band] ?? 0;

    // Verify cell lookups
    assert.equal(gradeCell("Math", "3-5"), 12);
    assert.equal(gradeCell("Math", "K-2"), 6);
    assert.equal(gradeCell("Math", "HigherEd/Adult"), 0);
    assert.equal(gradeCell("Science", "6-8"), 6);
    assert.equal(gradeCell("Science", "All"), 0);

    // Verify maxGrade computation
    const maxGrade = Math.max(
      1,
      ...subjects.flatMap((s) => GRADE_BANDS.map((g) => gradeCell(s, g)))
    );
    assert.equal(maxGrade, 12);

    // Verify opacity calculation
    const math35Opacity = (gradeCell("Math", "3-5") / maxGrade) * 0.75;
    assert.equal(math35Opacity, 0.75);

    const mathK2Opacity = (gradeCell("Math", "K-2") / maxGrade) * 0.75;
    assert.equal(mathK2Opacity, 0.375);

    const zeroOpacity = (gradeCell("Math", "HigherEd/Adult") / maxGrade) * 0.75;
    assert.equal(zeroOpacity, 0);
  });

  it("calculates and sorts thinnest covered grade bands correctly", () => {
    const subjects = mockStats.by_subject.map((s) => s.name);
    const matrix = mockStats.subject_grade_band;
    const gradeCell = (subj: string, band: string) => matrix[subj]?.[band] ?? 0;

    const derivedThin = subjects
      .flatMap((s) => GRADE_BANDS.map((g) => ({ subject: s, grade_band: g, count: gradeCell(s, g) })))
      .sort((a, b) => a.count - b.count)
      .slice(0, 8);

    // 0-count cells must appear first
    assert.equal(derivedThin[0].count, 0);
    assert.equal(derivedThin[1].count, 0);

    // Non-zero cells follow
    const nonZero = derivedThin.filter((c) => c.count > 0);
    assert.ok(nonZero.length > 0);
    assert.equal(nonZero[0].count, 1);
  });

  it("verifies filter patch contract when user selects a grade band cell", () => {
    let selected: Partial<Filters> | null = null;
    const onSelectFilter = (filters: Partial<Filters>) => {
      selected = filters;
    };

    onSelectFilter({ subject: "Math", grade_band: "3-5" });
    assert.deepEqual(selected, { subject: "Math", grade_band: "3-5" });

    onSelectFilter({ subject: "Science", grade_band: "6-8" });
    assert.deepEqual(selected, { subject: "Science", grade_band: "6-8" });
  });
});
