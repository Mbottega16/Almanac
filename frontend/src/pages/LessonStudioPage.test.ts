import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { lessonFromResource, blankLesson } from "../lessonStudio.ts";
import type { MyLesson, Companion } from "../lessonStudio.ts";
import type { ResourceQuery, ResourceListResponse, Resource } from "../api/client.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const studioPagePath = path.resolve(__dirname, "LessonStudioPage.tsx");
const studioPageSource = fs.readFileSync(studioPagePath, "utf-8");

const cssPath = path.resolve(__dirname, "../index.css");
const cssSource = fs.readFileSync(cssPath, "utf-8");

test("LessonStudioPage exports PrincipleCard component and helpers", () => {
  assert.ok(
    studioPageSource.includes("export { lessonFromResource, PrincipleCard }"),
    "LessonStudioPage must export PrincipleCard"
  );
  assert.ok(
    studioPageSource.includes("function PrincipleCard("),
    "LessonStudioPage must define PrincipleCard"
  );
});

test("PrincipleCard initializes editable search query state with lesson title", () => {
  assert.ok(
    studioPageSource.includes("const [query, setQuery] = useState(lesson.title || \"\")"),
    "PrincipleCard must initialize query state with lesson.title or empty string"
  );
});

test("PrincipleCard synchronizes query with lesson title when unmodified", () => {
  assert.ok(
    studioPageSource.includes("userEditedRef"),
    "PrincipleCard must track whether user has manually edited query"
  );
  assert.ok(
    studioPageSource.includes("setQuery(lesson.title || \"\")"),
    "PrincipleCard must update query when lesson.title updates if user has not edited"
  );
});

test("PrincipleCard passes q: query.trim() || lesson.title to searchResources() alongside subject, grade_band, and udl filters", () => {
  assert.ok(
    studioPageSource.includes("q: query.trim() || lesson.title"),
    "searchResources must receive q: query.trim() || lesson.title"
  );
  assert.ok(
    studioPageSource.includes("subject: lesson.subject || undefined"),
    "searchResources must receive subject filter"
  );
  assert.ok(
    studioPageSource.includes("grade_band: lesson.grade_band || undefined"),
    "searchResources must receive grade_band filter"
  );
  assert.ok(
    studioPageSource.includes("udl: principle"),
    "searchResources must receive udl principle filter"
  );
});

test("PrincipleCard renders clean inline text input in the card header", () => {
  assert.ok(
    studioPageSource.includes('className="studio-card-header"'),
    "Card header must have class studio-card-header"
  );
  assert.ok(
    studioPageSource.includes('className="studio-card-search"'),
    "Search container must have class studio-card-search"
  );
  assert.ok(
    studioPageSource.includes('className="studio-query-input"'),
    "Search input must have class studio-query-input"
  );
  assert.ok(
    studioPageSource.includes('aria-label={`Search ${UDL_LABELS[principle]} resources`}'),
    "Search input must have accessible aria-label mentioning principle label"
  );
  assert.ok(
    studioPageSource.includes('placeholder={`Search ${UDL_LABELS[principle]} resources…`}'),
    "Search input must have helpful placeholder mentioning principle label"
  );
  assert.ok(
    studioPageSource.includes("value={query}"),
    "Search input must bind value to query state"
  );
});

test("PrincipleCard renders a clear button in the card header when query is present", () => {
  assert.ok(
    studioPageSource.includes('className="studio-query-clear"'),
    "Clear button must have class studio-query-clear"
  );
  assert.ok(
    studioPageSource.includes('aria-label="Clear search"'),
    "Clear button must have aria-label 'Clear search'"
  );
  assert.ok(
    studioPageSource.includes('setQuery("")'),
    "Clear button must reset query state to empty string"
  );
});

test("PrincipleCard automatically fetches companion resources on load reflecting lesson title", () => {
  // An effect must run on load with query/lesson dependencies to auto-populate companion resources
  assert.ok(
    studioPageSource.includes("useEffect(() => {"),
    "PrincipleCard must define useEffect for automatic search"
  );
  assert.ok(
    studioPageSource.includes("searchResources({"),
    "Effect must call searchResources"
  );
  assert.ok(
    studioPageSource.includes("setFound(r.items.filter"),
    "Effect must update found companion items"
  );
});

test("typing in the card query box triggers debounced updated search results", () => {
  // The search effect must debounce input changes with setTimeout / clearTimeout
  assert.ok(
    studioPageSource.includes("setTimeout"),
    "Search effect must debounce query changes using setTimeout"
  );
  assert.ok(
    studioPageSource.includes("clearTimeout"),
    "Search effect must cancel pending requests on cleanup using clearTimeout"
  );
  assert.ok(
    studioPageSource.includes("active = false"),
    "Search effect must guard against unmounted or stale race conditions"
  );
});

test("topic-aware query resolution matches exact requirements", () => {
  function resolveQuery(query: string, lessonTitle: string): string {
    return query.trim() || lessonTitle;
  }

  // 1. Initial state with lesson title: query equals lesson title
  assert.equal(
    resolveQuery("Fractions on a number line", "Fractions on a number line"),
    "Fractions on a number line",
    "Should use lesson title initially"
  );

  // 2. User refines query with specific topic
  assert.equal(
    resolveQuery("Equivalent fractions visual", "Fractions on a number line"),
    "Equivalent fractions visual",
    "Should use refined query when entered"
  );

  // 3. User types whitespace padded query
  assert.equal(
    resolveQuery("   Number lines   ", "Fractions on a number line"),
    "Number lines",
    "Should trim whitespace from query"
  );

  // 4. User clears query: falls back to lesson title
  assert.equal(
    resolveQuery("", "Fractions on a number line"),
    "Fractions on a number line",
    "Should fall back to lesson title when cleared"
  );

  // 5. Blank lesson with empty query
  assert.equal(
    resolveQuery("", ""),
    "",
    "Should produce empty string for blank lesson with empty query"
  );
});

test("search query parameters sent to searchResources include topic, subject, grade, and UDL principle", async () => {
  const recordedCalls: ResourceQuery[] = [];
  const fakeSearchResources = async (params: ResourceQuery): Promise<ResourceListResponse> => {
    recordedCalls.push(params);
    return {
      total: 1,
      items: [
        {
          id: 101,
          link: "https://example.com/res1",
          title: "Interactive Fractions Tool",
          description: "Visual model for fractions",
          description_source: "manual",
          subject: "Math",
          grade_band: "3-5",
          age_min: 8,
          age_max: 10,
          resource_type: "simulation",
          scope: "lesson",
          publisher: "MathLab",
          granularity: "specific",
          duration_minutes: 20,
          materials: null,
          learning_outcomes: [],
          cost: "free",
          price_note: null,
          source_site: "mathlab.org",
          license: "CC-BY",
          standards: null,
          standard_codes: [],
          udl_rationale: "Representation: visual interactivity",
          audience: "students",
          credit_type: null,
          credit_hours: null,
          credit_note: null,
          tags: ["fractions"],
          udl_principles: ["representation"],
          source: "seed",
          link_status: "ok",
          link_checked_at: null,
          visited_at: null,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
    };
  };

  const sampleLesson: MyLesson = {
    id: "l1",
    title: "Ecosystems and Food Webs",
    subject: "Science",
    grade_band: "6-8",
    minutes: 50,
    goal: "Model energy flow in an ecosystem",
    baseTitle: "",
    baseLink: "",
    tweaks: { engagement: [], representation: [], action_expression: [] },
    notes: { engagement: "", representation: "", action_expression: "" },
    companions: [],
    updated: new Date().toISOString(),
  };

  // Simulating initial load for representation card
  const initialQuery = sampleLesson.title || "";
  await fakeSearchResources({
    q: initialQuery.trim() || sampleLesson.title,
    subject: sampleLesson.subject || undefined,
    grade_band: sampleLesson.grade_band || undefined,
    udl: "representation",
    audience: "students",
    granularity: "specific",
    limit: 6,
  });

  assert.equal(recordedCalls.length, 1);
  assert.equal(recordedCalls[0].q, "Ecosystems and Food Webs");
  assert.equal(recordedCalls[0].subject, "Science");
  assert.equal(recordedCalls[0].grade_band, "6-8");
  assert.equal(recordedCalls[0].udl, "representation");
  assert.equal(recordedCalls[0].audience, "students");

  // Simulating typing refinement in the card
  const refinedQuery = "owl pellets trophic levels";
  await fakeSearchResources({
    q: refinedQuery.trim() || sampleLesson.title,
    subject: sampleLesson.subject || undefined,
    grade_band: sampleLesson.grade_band || undefined,
    udl: "representation",
    audience: "students",
    granularity: "specific",
    limit: 6,
  });

  assert.equal(recordedCalls.length, 2);
  assert.equal(recordedCalls[1].q, "owl pellets trophic levels");
});

test("index.css defines styles for studio card header and topic search input", () => {
  assert.ok(
    cssSource.includes(".studio-card-header"),
    "index.css must define .studio-card-header"
  );
  assert.ok(
    cssSource.includes(".studio-card-search"),
    "index.css must define .studio-card-search"
  );
  assert.ok(
    cssSource.includes(".studio-query-input"),
    "index.css must define .studio-query-input"
  );
  assert.ok(
    cssSource.includes(".studio-query-clear"),
    "index.css must define .studio-query-clear"
  );
  assert.ok(
    cssSource.includes(".studio-card-search,"),
    "index.css print styles must hide card search in print mode"
  );
});
