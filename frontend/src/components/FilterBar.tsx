import { useState, type ReactNode } from "react";

import type { NameCount, StandardCount } from "../api/client";
import { SCOPE_LABELS, UDL_LABELS, UDL_PRINCIPLES } from "../api/client";
import {
  activeChips,
  EMPTY_FILTERS,
  groupStandardsByFramework,
  SORT_OPTIONS,
  type Filters,
  type SortOption,
} from "../api/filters";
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

// What size of thing to plan with: a single period, or a whole program.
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

/** One line of a filter checklist. */
function Option({
  checked,
  onClick,
  children,
}: {
  checked: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button type="button" className={`filter-option${checked ? " active" : ""}`} aria-pressed={checked} onClick={onClick}>
      <span className="filter-box" aria-hidden="true" />
      {children}
    </button>
  );
}

/**
 * The browse layout: search on top, filters in a left column (a "Filters"
 * button on narrow screens), results on the right as `children`.
 */
export default function FilterBar({
  filters,
  onChange,
  subjects,
  tags,
  standards = [],
  savedCount,
  status,
  actions,
  children,
}: {
  filters: Filters;
  onChange: (next: Filters) => void;
  subjects: NameCount[];
  tags: NameCount[];
  standards?: StandardCount[];
  savedCount?: number;
  /** The result count line. */
  status?: ReactNode;
  /** Controls beside the sort menu. */
  actions?: ReactNode;
  children?: ReactNode;
}) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [refineOpen, setRefineOpen] = useState(false);
  const countFor = (name: string) => subjects.find((s) => s.name === name)?.count ?? 0;
  const known = new Set(subjects.map((s) => s.name));
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  const lessonMode = filters.audience === "students";
  const chips = activeChips(filters, { scope: SCOPE_LABELS, udl: UDL_LABELS });

  return (
    <div className="browse-layout">
      <div className="filter-search">
        <input
          type="search"
          aria-label="Search resources"
          placeholder={lessonMode ? "Search: fractions, water cycle…" : "Search: UDL, IEPs, free CEUs…"}
          value={filters.q}
          onChange={(e) => set({ q: e.target.value })}
        />
        <button
          type="button"
          className="filters-toggle"
          aria-expanded={panelOpen}
          aria-controls="filter-panel"
          onClick={() => setPanelOpen((v) => !v)}
        >
          Filters{chips.length > 0 ? ` (${chips.length})` : ""}
        </button>
      </div>

      <aside id="filter-panel" className={`filter-bar${panelOpen ? " is-open" : ""}`} aria-label="Filters">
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
            Saved{savedCount != null && savedCount > 0 ? ` (${savedCount})` : ""}
          </button>
        </div>

        <div className="filter-group category-groups" role="group" aria-label="Filter by subject">
          <p className="filter-title">Subject</p>
          <Option checked={filters.subject === ""} onClick={() => set({ subject: "" })}>
            All subjects
          </Option>
          {SUBJECTS.filter((s) => known.has(s)).map((s) => (
            <Option key={s} checked={filters.subject === s} onClick={() => set({ subject: filters.subject === s ? "" : s })}>
              {s}
              <span className="filter-count">{countFor(s)}</span>
            </Option>
          ))}
        </div>

        <label className="filter-group">
          <span className="filter-title">Grade</span>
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
        </label>

        {/* Free or paid is the first cut a teacher makes. */}
        <div className="filter-group cost-toggle" role="group" aria-label="Cost">
          <p className="filter-title">Cost</p>
          {COST_OPTIONS.map((o) => (
            <Option key={o.value} checked={filters.cost === o.value} onClick={() => set({ cost: o.value })}>
              {o.label}
            </Option>
          ))}
        </div>

        <div className="refine-row">
          <button
            type="button"
            className="refine-toggle"
            aria-expanded={refineOpen}
            aria-controls="refine-panel"
            onClick={() => setRefineOpen((v) => !v)}
          >
            {refineOpen ? "Fewer filters" : "More filters"}
          </button>
        </div>

        <div id="refine-panel" className="refine-panel" hidden={!refineOpen}>
          {lessonMode && (
            <div className="filter-group udl-toggle" role="group" aria-label="UDL principle">
              <p className="filter-title">UDL principle</p>
              {UDL_PRINCIPLES.map((p) => (
                <Option key={p} checked={filters.udl === p} onClick={() => set({ udl: filters.udl === p ? "" : p })}>
                  {UDL_LABELS[p]}
                </Option>
              ))}
            </div>
          )}

          {lessonMode ? (
            <div className="filter-group" role="group" aria-label="Lesson vs. curriculum">
              <p className="filter-title">Size</p>
              {SCOPE_OPTIONS.map((o) => (
                <Option key={o.value} checked={filters.scope === o.value} onClick={() => set({ scope: o.value })}>
                  {o.label}
                </Option>
              ))}
            </div>
          ) : (
            <div className="filter-group" role="group" aria-label="Credit">
              <p className="filter-title">Credit</p>
              {CREDIT_OPTIONS.map((o) => (
                <Option key={o.value} checked={filters.credit_type === o.value} onClick={() => set({ credit_type: o.value })}>
                  {o.label}
                </Option>
              ))}
            </div>
          )}

          <div className="filter-group filter-row">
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
            {lessonMode && (
              <input
                className="age-input"
                type="number"
                inputMode="numeric"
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
            <select aria-label="Filter by theme" value={filters.tag} onChange={(e) => set({ tag: e.target.value })}>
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
            {lessonMode && (
              <label className="class-ready-toggle" title="Hide browse pages. Show only resources a class can use as is">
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
        </div>
      </aside>

      <div className="browse-results">
        {chips.length > 0 && (
          <div className="active-chips" role="group" aria-label="Active filters">
            {chips.map((c) => (
              <button
                key={c.key}
                type="button"
                className="active-chip"
                aria-label={`Remove filter: ${c.label}`}
                onClick={() => set(c.clear)}
              >
                {c.label} <span aria-hidden="true">✕</span>
              </button>
            ))}
            <button
              type="button"
              className="clear-all"
              onClick={() =>
                onChange({
                  ...EMPTY_FILTERS,
                  q: filters.q,
                  audience: filters.audience,
                  sort: filters.sort,
                  saved: filters.saved,
                })
              }
            >
              Clear all
            </button>
          </div>
        )}
        <div className="results-row">
          <p role="status">{status}</p>
          <div className="results-actions">
            <select aria-label="Sort resources" value={filters.sort} onChange={(e) => set({ sort: e.target.value as SortOption })}>
              {SORT_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
            {actions}
          </div>
        </div>
        {children}
      </div>
    </div>
  );
}
