import type { NameCount, StandardCount } from "../api/client";
import { UDL_LABELS, UDL_PRINCIPLES } from "../api/client";
import { groupStandardsByFramework, SORT_OPTIONS, type Filters, type SortOption } from "../api/filters";
import { GRADE_BANDS, PD_RESOURCE_TYPES, RESOURCE_TYPES, SUBJECTS } from "../subjectGroups";

const COST_OPTIONS = [
  { value: "", label: "All" },
  { value: "free", label: "Free" },
  { value: "freemium", label: "Freemium" },
  { value: "paid", label: "Paid" },
];

const CREDIT_OPTIONS = [
  { value: "", label: "Any" },
  { value: "any", label: "Offers credit" },
  { value: "ceu", label: "CEUs" },
  { value: "pd_hours", label: "PD hours" },
  { value: "certificate", label: "Certificate" },
];

// What size of thing to plan with — a single period, or a whole program.
const SCOPE_OPTIONS = [
  { value: "", label: "Anything" },
  { value: "lesson", label: "Single lessons" },
  { value: "unit", label: "Units" },
  { value: "course", label: "Full courses" },
  { value: "curriculum", label: "Curricula" },
];

export const DURATION_OPTIONS = [
  { value: "", label: "Any duration" },
  { value: "lt20", label: "Under 20 min" },
  { value: "period", label: "Class period (21–60 min)" },
  { value: "long", label: "Over 1 hour" },
];

export default function FilterBar({
  filters,
  onChange,
  subjects,
  tags,
  standards = [],
  savedCount,
}: {
  filters: Filters;
  onChange: (next: Filters) => void;
  subjects: NameCount[];
  tags: NameCount[];
  standards?: StandardCount[];
  savedCount?: number;
}) {
  const countFor = (name: string) => subjects.find((s) => s.name === name)?.count ?? 0;
  const known = new Set(subjects.map((s) => s.name));
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  const lessonMode = filters.audience === "students";

  return (
    <div className="filter-bar">
      <input
        type="text"
        aria-label="Search resources"
        placeholder={
          lessonMode
            ? "Search anything — 'fractions', 'cheetah pre-K movement', 'Civil Rights primary sources'…"
            : "Search professional learning — 'UDL', 'IEPs', 'science of reading', 'free CEUs'…"
        }
        value={filters.q}
        onChange={(e) => set({ q: e.target.value })}
      />

      {/* Quick filter tabs: All vs Saved */}
      <div className="quick-filter-tabs" role="tablist" aria-label="Browse filter controls">
        <button
          type="button"
          role="tab"
          aria-selected={!filters.saved}
          className={`quick-tab${!filters.saved ? " active" : ""}`}
          onClick={() => set({ saved: false })}
        >
          All
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={!!filters.saved}
          className={`quick-tab saved-tab${filters.saved ? " active" : ""}`}
          onClick={() => set({ saved: !filters.saved })}
          aria-label={savedCount != null ? `Saved resources (${savedCount})` : "Saved resources"}
        >
          <span className="star-icon" aria-hidden="true">★</span> Saved{savedCount != null && savedCount > 0 ? ` (${savedCount})` : ""}
        </button>
      </div>

      {/* Free / Paid is the first cut a teacher makes. */}
      <div className="cost-toggle" role="group" aria-label="Cost">
        {COST_OPTIONS.map((o) => (
          <button
            key={o.value}
            className={filters.cost === o.value ? "active" : ""}
            onClick={() => set({ cost: o.value })}
          >
            {o.label}
          </button>
        ))}
      </div>

      {lessonMode ? (
        /* Scope — one-off lesson vs. a full commercial curriculum. */
        <div className="cost-toggle" role="group" aria-label="Lesson vs. curriculum">
          {SCOPE_OPTIONS.map((o) => (
            <button
              key={o.value}
              className={filters.scope === o.value ? "active" : ""}
              onClick={() => set({ scope: o.value })}
            >
              {o.label}
            </button>
          ))}
        </div>
      ) : (
        <div className="cost-toggle" role="group" aria-label="Credit">
          {CREDIT_OPTIONS.map((o) => (
            <button
              key={o.value}
              className={filters.credit_type === o.value ? "active" : ""}
              onClick={() => set({ credit_type: o.value })}
            >
              {o.label}
            </button>
          ))}
        </div>
      )}

      {/* Subject chips — jump straight to a subject instead of a dropdown scan. */}
      <div className="category-groups" role="group" aria-label="Filter by subject">
        <button
          className={filters.subject === "" ? "active" : ""}
          onClick={() => set({ subject: "" })}
        >
          All subjects
        </button>
        {SUBJECTS.filter((s) => known.has(s)).map((s) => (
          <button
            key={s}
            className={filters.subject === s ? "active" : ""}
            onClick={() => set({ subject: filters.subject === s ? "" : s })}
          >
            {s}
          </button>
        ))}
      </div>

      {/* UDL principle — the point of the tool: cover all three. */}
      {lessonMode && (
        <div className="udl-toggle" role="group" aria-label="UDL principle">
          <span className="udl-toggle-label">UDL:</span>
          {UDL_PRINCIPLES.map((p) => (
            <button
              key={p}
              className={`udl-${p}${filters.udl === p ? " active" : ""}`}
              onClick={() => set({ udl: filters.udl === p ? "" : p })}
            >
              {UDL_LABELS[p]}
            </button>
          ))}
        </div>
      )}

      <div className="filter-row">
        <select
          aria-label="Filter by grade band"
          value={filters.grade_band}
          onChange={(e) => set({ grade_band: e.target.value })}
        >
          <option value="">{lessonMode ? "All grades" : "Grades you teach: all"}</option>
          {GRADE_BANDS.map((g) => (
            <option key={g} value={g}>
              {g}
            </option>
          ))}
        </select>
        {lessonMode && (
          <input
            className="age-input"
            type="number"
            min={2}
            max={99}
            aria-label="Filter by age"
            placeholder="Age"
            value={filters.age}
            onChange={(e) => set({ age: e.target.value })}
          />
        )}
        <select
          aria-label="Filter by format"
          value={filters.resource_type}
          onChange={(e) => set({ resource_type: e.target.value })}
        >
          <option value="">All formats</option>
          {(lessonMode ? RESOURCE_TYPES : PD_RESOURCE_TYPES).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by theme"
          value={filters.tag}
          onChange={(e) => set({ tag: e.target.value })}
        >
          <option value="">All themes</option>
          {tags.map((t) => (
            <option key={t.name} value={t.name}>
              {t.name} ({t.count})
            </option>
          ))}
        </select>
        {standards.length > 0 && (
          <select
            aria-label="Filter by standard"
            value={filters.standard}
            onChange={(e) => set({ standard: e.target.value })}
            title="Filter to resources aligned to a specific standard"
          >
            <option value="">Any standard</option>
            {groupStandardsByFramework(standards).map(({ framework, items }) => (
              <optgroup key={framework} label={framework}>
                {items.map((s) => {
                  const code = s.code || s.name;
                  return (
                    <option key={code} value={code}>
                      {code} ({s.count})
                    </option>
                  );
                })}
              </optgroup>
            ))}
          </select>
        )}
        <select
          aria-label="Filter by duration"
          value={filters.duration}
          onChange={(e) => set({ duration: e.target.value })}
        >
          {DURATION_OPTIONS.map((d) => (
            <option key={d.value} value={d.value}>
              {d.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Sort resources"
          value={filters.sort}
          onChange={(e) => set({ sort: e.target.value as SortOption })}
        >
          {SORT_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        {lessonMode && (
          <label
            className="class-ready-toggle"
            title="Hide browse / portal pages — show only resources a class can use as-is"
          >
            <input
              type="checkbox"
              aria-label="Class-ready only"
              checked={filters.classReady}
              onChange={(e) => set({ classReady: e.target.checked })}
            />
            Class-ready only
          </label>
        )}
      </div>
      {filters.subject && (
        <p className="filter-hint">
          {countFor(filters.subject)} in "{filters.subject}"
        </p>
      )}
    </div>
  );
}
