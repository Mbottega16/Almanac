import type { Resource, Scope, UdlPrinciple } from "./api/client";
import type { Filters } from "./api/filters";

export const UDL_DISPLAY_LABELS: Record<string, string> = {
  engagement: "Engagement",
  representation: "Representation",
  action_expression: "Action & Expression",
};

export const SCOPE_DISPLAY_LABELS: Record<string, string> = {
  lesson: "Single lesson",
  unit: "Unit",
  course: "Full course",
  curriculum: "Curriculum",
};

export function formatDuration(minutes: number | null | undefined): string {
  if (minutes == null || minutes <= 0) {
    return "Not specified";
  }
  return `${minutes} min`;
}

export function formatUdlPrinciples(principles: string[] | null | undefined): string {
  if (!principles || principles.length === 0) {
    return "None specified";
  }
  return principles
    .map((p) => (p in UDL_DISPLAY_LABELS ? UDL_DISPLAY_LABELS[p] : p))
    .join(", ");
}

export function serializeToMarkdown(
  resources: Resource[],
  filters?: Partial<Filters>
): string {
  const lines: string[] = [];
  const topic = filters?.q?.trim() || filters?.tag?.trim() || filters?.subject?.trim() || "";
  const headerTitle = topic ? `# Lesson Bundle: ${topic}` : "# Lesson Bundle";
  lines.push(headerTitle, "");

  const dateStr = new Date().toISOString().slice(0, 10);
  lines.push(`Exported from Almanac on ${dateStr}.`);
  lines.push(`Total resources: ${resources.length}`);

  const activeFilterDescriptions: string[] = [];
  if (filters?.subject) activeFilterDescriptions.push(`Subject: ${filters.subject}`);
  if (filters?.grade_band) activeFilterDescriptions.push(`Grade: ${filters.grade_band}`);
  if (filters?.cost) {
    activeFilterDescriptions.push(
      `Cost: ${filters.cost.charAt(0).toUpperCase() + filters.cost.slice(1)}`
    );
  }
  if (filters?.scope) {
    const scopeLabel =
      filters.scope in SCOPE_DISPLAY_LABELS
        ? SCOPE_DISPLAY_LABELS[filters.scope]
        : filters.scope;
    activeFilterDescriptions.push(`Scope: ${scopeLabel}`);
  }
  if (filters?.udl) {
    const udlLabel =
      filters.udl in UDL_DISPLAY_LABELS ? UDL_DISPLAY_LABELS[filters.udl] : filters.udl;
    activeFilterDescriptions.push(`UDL: ${udlLabel}`);
  }
  if (activeFilterDescriptions.length > 0) {
    lines.push(`Active filters: ${activeFilterDescriptions.join(" · ")}`);
  }

  lines.push("", "---", "");

  if (resources.length === 0) {
    lines.push("No resources in this bundle.", "");
    return lines.join("\n");
  }

  resources.forEach((r, idx) => {
    const title = r.title?.trim() || "Untitled resource";
    const link = r.link?.trim() || "";
    lines.push(`### ${idx + 1}. [${title}](${link})`);
    lines.push(`- **URL:** ${link}`);

    const facts: string[] = [];
    if (r.subject) facts.push(r.subject);
    if (r.grade_band) facts.push(`Grade ${r.grade_band}`);
    else if (r.age_min != null && r.age_max != null) facts.push(`Ages ${r.age_min}–${r.age_max}`);
    if (facts.length > 0) {
      lines.push(`- **Subject & Level:** ${facts.join(" · ")}`);
    }

    const typeScope: string[] = [];
    if (r.resource_type) typeScope.push(r.resource_type);
    if (r.scope) {
      const scopeLabel =
        r.scope in SCOPE_DISPLAY_LABELS ? SCOPE_DISPLAY_LABELS[r.scope] : r.scope;
      typeScope.push(scopeLabel);
    }
    if (typeScope.length > 0) {
      lines.push(`- **Format:** ${typeScope.join(" · ")}`);
    }

    // Required by brief: duration
    lines.push(`- **Duration:** ${formatDuration(r.duration_minutes)}`);

    if (r.materials) {
      lines.push(`- **Materials:** ${r.materials}`);
    }

    if (r.cost) {
      const costStr = r.cost.charAt(0).toUpperCase() + r.cost.slice(1);
      lines.push(`- **Cost:** ${costStr}${r.price_note ? ` (${r.price_note})` : ""}`);
    }

    // Required by brief: UDL rationale and principles
    lines.push(`- **UDL Principles:** ${formatUdlPrinciples(r.udl_principles)}`);
    lines.push(`- **UDL Rationale:** ${r.udl_rationale?.trim() || "None recorded"}`);

    if (r.standards || (r.standard_codes && r.standard_codes.length > 0)) {
      const stdStr = r.standards || r.standard_codes.join(", ");
      lines.push(`- **Standards:** ${stdStr}`);
    }

    if (r.description?.trim()) {
      lines.push("", r.description.trim());
    }

    lines.push("", "---", "");
  });

  return lines.join("\n");
}

export function escapeCsvCell(val: unknown): string {
  if (val == null) return "";
  let str = String(val);
  if (Array.isArray(val)) {
    str = val.join("; ");
  }
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export const CSV_HEADERS = [
  "Title",
  "URL",
  "Subject",
  "Grade Band",
  "Age Min",
  "Age Max",
  "Resource Type",
  "Scope",
  "Duration (minutes)",
  "Materials",
  "Cost",
  "Price Note",
  "UDL Principles",
  "UDL Rationale",
  "Standards",
  "Publisher",
  "Description",
  "Audience",
] as const;

export function serializeToCsv(resources: Resource[]): string {
  const rows: string[] = [];
  rows.push(CSV_HEADERS.map(escapeCsvCell).join(","));

  for (const r of resources) {
    const row = [
      r.title ?? "",
      r.link ?? "",
      r.subject ?? "",
      r.grade_band ?? "",
      r.age_min != null ? String(r.age_min) : "",
      r.age_max != null ? String(r.age_max) : "",
      r.resource_type ?? "",
      r.scope ? (r.scope in SCOPE_DISPLAY_LABELS ? SCOPE_DISPLAY_LABELS[r.scope] : r.scope) : "",
      r.duration_minutes != null ? String(r.duration_minutes) : "",
      r.materials ?? "",
      r.cost ?? "",
      r.price_note ?? "",
      (r.udl_principles ?? [])
        .map((p) => (p in UDL_DISPLAY_LABELS ? UDL_DISPLAY_LABELS[p] : p))
        .join("; "),
      r.udl_rationale ?? "",
      r.standards || (r.standard_codes ?? []).join("; "),
      r.publisher ?? "",
      r.description ?? "",
      r.audience ?? "",
    ];
    rows.push(row.map(escapeCsvCell).join(","));
  }

  // Prepend UTF-8 BOM so spreadsheet apps (Excel, etc.) render special characters properly
  return "\uFEFF" + rows.join("\r\n");
}

export function generateExportFilename(
  prefix: string,
  extension: "md" | "csv",
  filters?: Partial<Filters>,
  date: Date = new Date()
): string {
  const dateStr = date.toISOString().slice(0, 10);
  const rawTopic = filters?.q?.trim() || filters?.tag?.trim() || filters?.subject?.trim() || "";
  const slug = rawTopic
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 30);

  if (slug) {
    return `${prefix}-${slug}-${dateStr}.${extension}`;
  }
  return `${prefix}-${dateStr}.${extension}`;
}

export function downloadFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export async function copyToClipboard(text: string): Promise<boolean> {
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to fallback
    }
  }
  if (typeof document !== "undefined") {
    try {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.style.position = "fixed";
      textarea.style.left = "-9999px";
      textarea.style.top = "0";
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      const successful = document.execCommand("copy");
      document.body.removeChild(textarea);
      return successful;
    } catch {
      return false;
    }
  }
  return false;
}
