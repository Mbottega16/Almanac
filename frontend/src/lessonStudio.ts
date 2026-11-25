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
  learning_outcomes?: string[];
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
    baseTitle: "",
    baseLink: "",
    tweaks: emptyByPrinciple<string[]>(() => []),
    notes: emptyByPrinciple<string>(() => ""),
    companions: [],
    updated: new Date().toISOString(),
  };
}

export function lessonFromResource(r: MinimalResource): MyLesson {
  const l = blankLesson();
  l.title = r.title || r.link;
  l.subject = r.subject || "";
  l.grade_band = r.grade_band || "";
  l.minutes = r.duration_minutes ?? null;
  l.materials = r.materials || "";
  l.goal = (r.learning_outcomes && r.learning_outcomes[0]) || r.description || "";
  l.baseTitle = r.title || r.link;
  l.baseLink = r.link;
  return l;
}

// Older or imported data may miss a field; fill it so the editor never crashes.
export function normalize(raw: Partial<MyLesson>): MyLesson {
  const base = blankLesson();
  const out: MyLesson = {
    ...base,
    ...raw,
    materials: typeof raw.materials === "string" ? raw.materials : "",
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
