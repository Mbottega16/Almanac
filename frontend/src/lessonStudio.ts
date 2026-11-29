import { UDL_OPTIONS } from "./udlOptions";

export const STORE_KEY = "almanac.studio";

export type UdlPrinciple = "engagement" | "representation" | "action_expression";

export const UDL_PRINCIPLES: readonly UdlPrinciple[] = [
  "engagement",
  "representation",
  "action_expression",
] as const;

export const UDL_LABELS: Record<UdlPrinciple, string> = {
  engagement: "Engagement",
  representation: "Representation",
  action_expression: "Action & Expression",
};

export interface Companion {
  id: number;
  title: string;
  link: string;
  principle: UdlPrinciple;
}

export interface MyLesson {
  id: string;
  title: string;
  subject: string;
  grade_band: string;
  minutes: number | null;
  goal: string;
  materials?: string;
  standards?: string;
  standard_codes?: string[];
  baseTitle: string;
  baseLink: string;
  tweaks: Record<UdlPrinciple, string[]>;
  notes: Record<UdlPrinciple, string>;
  companions: Companion[];
  updated: string;
}

export interface MinimalResource {
  id?: number;
  link: string;
  title?: string | null;
  description?: string | null;
  subject?: string;
  grade_band?: string | null;
  duration_minutes?: number | null;
  materials?: string | null;
  learning_outcomes?: string[] | null;
  udl_principles?: (UdlPrinciple | string)[] | null;
  udl_rationale?: string | null;
  standards?: string | null;
  standard_codes?: string[] | null;
}

export const emptyByPrinciple = <T,>(make: () => T): Record<UdlPrinciple, T> => ({
  engagement: make(),
  representation: make(),
  action_expression: make(),
});

export function blankLesson(): MyLesson {
  return {
    id: `l${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
    title: "",
    subject: "",
    grade_band: "",
    minutes: null,
    goal: "",
    materials: "",
    standards: "",
    standard_codes: [],
    baseTitle: "",
    baseLink: "",
    tweaks: emptyByPrinciple<string[]>(() => []),
    notes: emptyByPrinciple<string>(() => ""),
    companions: [],
    updated: new Date().toISOString(),
  };
}

export function normalizePrinciple(raw: string): UdlPrinciple | null {
  const norm = raw.trim().toLowerCase().replace(/[- &/]+/g, "_");
  if (norm === "engagement") return "engagement";
  if (norm === "representation") return "representation";
  if (
    norm === "action_expression" ||
    norm === "action_and_expression" ||
    norm === "action" ||
    norm === "expression"
  ) {
    return "action_expression";
  }
  return null;
}

export function parseUdlRationale(
  rationale?: string | null,
  principles?: (UdlPrinciple | string)[] | null
): Record<UdlPrinciple, string> {
  const notes = emptyByPrinciple<string>(() => "");
  if (!rationale || !rationale.trim()) return notes;
  const raw = rationale.trim();
  if (raw.toLowerCase() === "auto-tagged from format") return notes;

  const lines = raw.split(/[\n;]+/).map((s) => s.trim()).filter(Boolean);
  let matched = false;
  for (const line of lines) {
    let p: UdlPrinciple | null = null;
    let text = "";

    const colonIdx = line.indexOf(":");
    if (colonIdx !== -1) {
      const candidate = line.slice(0, colonIdx);
      const normalized = normalizePrinciple(candidate);
      if (normalized) {
        p = normalized;
        text = line.slice(colonIdx + 1).trim();
      }
    }

    if (!p) {
      const dashMatch = line.match(/^([a-z_ &/]+?)\s*-\s*(.+)$/i);
      if (dashMatch) {
        const normalized = normalizePrinciple(dashMatch[1]);
        if (normalized) {
          p = normalized;
          text = dashMatch[2].trim();
        }
      }
    }

    if (p && text) {
      notes[p] = notes[p] ? `${notes[p]}\n${text}` : text;
      matched = true;
    }
  }

  if (!matched && principles && principles.length > 0) {
    for (const pr of principles) {
      const p = normalizePrinciple(pr);
      if (p) {
        notes[p] = notes[p] ? `${notes[p]}\n${raw}` : raw;
      }
    }
  }

  return notes;
}

export function lessonFromResource(r: MinimalResource): MyLesson {
  const l = blankLesson();
  l.title = r.title || r.link;
  l.subject = r.subject || "";
  l.grade_band = r.grade_band || "";
  l.minutes = r.duration_minutes ?? null;
  l.materials = r.materials || "";
  if (r.standards) {
    l.standards = r.standards;
  }
  if (r.standard_codes && r.standard_codes.length > 0) {
    l.standard_codes = [...r.standard_codes];
  } else if (r.standards) {
    const parsed = r.standards
      .split(/[,;\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (parsed.length > 0) {
      l.standard_codes = parsed;
    }
  }
  if (!l.standards && l.standard_codes && l.standard_codes.length > 0) {
    l.standards = l.standard_codes.join(", ");
  }
  const outcomes = (r.learning_outcomes || [])
    .map((o) => (typeof o === "string" ? o.trim() : ""))
    .filter(Boolean);
  l.goal = outcomes.length > 0 ? outcomes.join("\n") : r.description || "";
  l.baseTitle = r.title || r.link;
  l.baseLink = r.link;
  l.notes = parseUdlRationale(r.udl_rationale, r.udl_principles);
  return l;
}

// Older or imported data may miss a field; fill it so the editor never crashes.
export function normalize(raw: Partial<MyLesson>): MyLesson {
  const base = blankLesson();
  const out: MyLesson = {
    ...base,
    ...raw,
    materials: typeof raw.materials === "string" ? raw.materials : "",
    standards: typeof raw.standards === "string" ? raw.standards : "",
    standard_codes: Array.isArray(raw.standard_codes)
      ? raw.standard_codes.filter((s) => typeof s === "string")
      : (typeof raw.standards === "string" && raw.standards.trim()
          ? raw.standards.split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean)
          : []),
    tweaks: { ...base.tweaks },
    notes: { ...base.notes },
  };
  for (const p of UDL_PRINCIPLES) {
    out.tweaks[p] = Array.isArray(raw.tweaks?.[p]) ? (raw.tweaks![p] as string[]) : [];
    out.notes[p] = typeof raw.notes?.[p] === "string" ? (raw.notes![p] as string) : "";
  }
  out.companions = Array.isArray(raw.companions) ? raw.companions : [];
  return out;
}

export function cloneLesson(lesson: MyLesson): MyLesson {
  const norm = normalize(lesson);
  let newId = `l${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  while (newId === lesson.id) {
    newId = `l${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  }

  const tweaks = emptyByPrinciple<string[]>(() => []);
  for (const p of UDL_PRINCIPLES) {
    tweaks[p] = Array.isArray(norm.tweaks?.[p]) ? [...norm.tweaks[p]] : [];
  }
  if (norm.tweaks) {
    for (const [key, val] of Object.entries(norm.tweaks)) {
      if (Array.isArray(val)) {
        (tweaks as Record<string, string[]>)[key] = [...val];
      }
    }
  }

  const notes = emptyByPrinciple<string>(() => "");
  for (const p of UDL_PRINCIPLES) {
    notes[p] = typeof norm.notes?.[p] === "string" ? norm.notes[p] : "";
  }
  if (norm.notes) {
    for (const [key, val] of Object.entries(norm.notes)) {
      if (typeof val === "string") {
        (notes as Record<string, string>)[key] = val;
      }
    }
  }

  const companions: Companion[] = Array.isArray(norm.companions)
    ? norm.companions.map((c) => ({ ...c }))
    : [];

  const standard_codes: string[] = Array.isArray(norm.standard_codes)
    ? [...norm.standard_codes]
    : [];

  return {
    ...norm,
    id: newId,
    title: `Copy of ${lesson.title || "Untitled lesson"}`,
    tweaks,
    notes,
    companions,
    standards: typeof norm.standards === "string" ? norm.standards : "",
    standard_codes,
    updated: new Date().toISOString(),
  };
}

export function toMarkdown(l: MyLesson): string {
  const lines = [`# ${l.title || "Untitled lesson"}`];
  const facts = [l.subject, l.grade_band, l.minutes ? `${l.minutes} min` : ""].filter(Boolean).join(" · ");
  if (facts) lines.push(facts);
  if (l.baseLink) lines.push(`Based on: ${l.baseTitle || l.baseLink} (${l.baseLink})`);
  const stdStr =
    l.standards?.trim() ||
    (l.standard_codes && l.standard_codes.length > 0 ? l.standard_codes.join(", ") : "");
  if (stdStr) lines.push("", `**Standards:** ${stdStr}`);
  if (l.goal) lines.push("", `**Goal:** ${l.goal}`);
  if (l.materials) lines.push("", `**Materials:** ${l.materials}`);
  for (const p of UDL_PRINCIPLES) {
    lines.push("", `## ${UDL_LABELS[p]}`);
    const options = UDL_OPTIONS[p] || [];
    for (const o of options) if (l.tweaks?.[p]?.includes(o.key)) lines.push(`- ${o.label}`);
    if (l.notes?.[p]?.trim()) lines.push("", l.notes[p].trim());
    const extra = l.companions?.filter((c) => c.principle === p) || [];
    if (extra.length) lines.push("", "Resources:", ...extra.map((c) => `- ${c.title} (${c.link})`));
  }
  return lines.join("\n");
}

export function loadLessons(storage?: Pick<Storage, "getItem">): MyLesson[] {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
    if (!s) return [];
    const parsed = JSON.parse(s.getItem(STORE_KEY) || "[]");
    return Array.isArray(parsed) ? parsed.map(normalize) : [];
  } catch {
    return [];
  }
}

export function saveLessons(items: MyLesson[], storage?: Pick<Storage, "setItem">): void {
  try {
    const s = storage ?? (typeof localStorage !== "undefined" ? localStorage : null);
    if (!s) return;
    s.setItem(STORE_KEY, JSON.stringify(items));
  } catch {
    // per-viewer convenience only
  }
}
