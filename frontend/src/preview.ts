// What a result row's preview box and UDL checklist show. Pure functions over a
// resource record: no React and no value imports, so `node --test` can run it.
//
// Almanac is a pointer index. The preview box is built only from the record's own
// fields (or, for Almanac Originals, our own plan text), never from a copy or a
// screenshot of another site.

import type { Resource, UdlPrinciple } from "./api/client";

export const PREVIEW_ITEM_LIMIT = 4;

const QUALIFIER = /^(typically|usually|e\.g|etc|and |or |such as|including|plus )/i;

/** Split on commas that are not inside parentheses. */
function splitTopLevelCommas(text: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const ch of text) {
    if (ch === "(") depth += 1;
    if (ch === ")") depth = Math.max(0, depth - 1);
    if (ch === "," && depth === 0) {
      parts.push(current);
      current = "";
    } else {
      current += ch;
    }
  }
  parts.push(current);
  return parts;
}

function capitalize(text: string): string {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}

/**
 * A free-text materials string as checklist items. Semicolons are a reliable
 * list marker. Commas are used only when every piece reads as its own item:
 * "Varies by lesson, typically paper" stays one line.
 */
export function splitMaterials(materials: string | null | undefined): string[] {
  const text = (materials || "").trim().replace(/[.;]+$/, "");
  if (!text) return [];
  let parts: string[];
  if (text.includes(";")) {
    parts = text.split(";");
  } else {
    parts = splitTopLevelCommas(text);
    const prose = /^(varies|none)\b/i.test(text) || parts.some((p) => QUALIFIER.test(p.trim()));
    if (prose) parts = [text];
  }
  const seen = new Set<string>();
  return parts
    .map((p) => p.trim())
    .filter((p) => {
      const key = p.toLowerCase();
      if (!p || seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .map(capitalize);
}

export interface PreviewChecklist {
  title: string;
  items: string[];
  /** How many items did not fit in the box. */
  more: number;
}

/** Materials first, because they decide whether a lesson is possible today. */
export function previewChecklist(
  resource: Pick<Resource, "materials" | "learning_outcomes" | "audience">,
  limit = PREVIEW_ITEM_LIMIT
): PreviewChecklist | null {
  const materials = splitMaterials(resource.materials);
  const outcomes = (resource.learning_outcomes || []).filter((o) => o.trim());
  const items = materials.length ? materials : outcomes;
  if (!items.length) return null;
  const title = materials.length
    ? "What you need"
    : resource.audience === "educators"
      ? "You will"
      : "Students will";
  return { title, items: items.slice(0, limit), more: Math.max(0, items.length - limit) };
}

/**
 * The row's summary: the first sentence, because these descriptions are written
 * claim-first. A very short opener ("What are fractions?") takes the next one too.
 */
export function leadSentences(text: string, max = 180): string {
  const sentences = text.trim().match(/.+?(?:[.!?](?=\s|$)|$)/gs) ?? [];
  let lead = (sentences[0] ?? "").trim();
  if (lead.length < 40 && sentences.length > 1) lead = `${lead} ${sentences[1].trim()}`;
  if (lead.length <= max) return lead;
  return `${lead.slice(0, max).replace(/\s+\S*$/, "")}…`;
}

/** The label at the top of the box: how big it is, or what format it is. */
export function previewKind(
  resource: Pick<Resource, "granularity" | "scope" | "audience" | "resource_type">,
  scopeLabels: Record<string, string>
): string {
  if (resource.granularity === "collection") return "Browse page";
  if (resource.audience !== "educators" && resource.scope && resource.scope !== "lesson") {
    return scopeLabels[resource.scope] ?? capitalize(resource.scope);
  }
  // "article/text" gets spaces so a narrow box can wrap it between words.
  return capitalize((resource.resource_type || "Resource").replace(/\//g, " / "));
}

export function gradesLine(
  resource: Pick<Resource, "grade_band" | "age_min" | "age_max">
): string | null {
  const grades =
    resource.grade_band === "All"
      ? "All grades"
      : resource.grade_band === "PreK"
        ? "PreK"
        : resource.grade_band
          ? resource.grade_band === "HigherEd/Adult"
            ? "Higher ed and adult"
            : `Grades ${resource.grade_band}`
          : null;
  const ages =
    resource.age_min != null && resource.age_max != null && resource.grade_band !== "All"
      ? `ages ${resource.age_min}–${resource.age_max}`
      : null;
  return [grades, ages].filter(Boolean).join(", ") || null;
}

/** The opening lines of an Almanac Original's plan, for the page preview. */
export function planOpening(planText: string | null | undefined, lines = 4): string[] {
  return (planText || "")
    .split(/\n+/)
    .map((l) => l.trim())
    .filter(Boolean)
    .slice(0, lines);
}

export interface UdlCheck {
  principle: UdlPrinciple;
  supported: boolean;
}

/**
 * One row per principle, or null when the record has no UDL tags at all.
 * Untagged is not the same as "supports none", so it gets no dashes.
 */
export function udlChecklist(
  tagged: string[] | undefined,
  principles: readonly UdlPrinciple[]
): UdlCheck[] | null {
  if (!tagged || tagged.length === 0) return null;
  return principles.map((principle) => ({ principle, supported: tagged.includes(principle) }));
}
