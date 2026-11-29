import { CSSProperties, useEffect, useState } from "react";

import {
  Resource,
  SCOPE_LABELS,
  Scope,
  UDL_LABELS,
  UdlPrinciple,
  creditLabel,
  isAlmanacOriginal,
  markVisited,
} from "../api/client";
import {
  isResourceSaved,
  loadSavedResourceIds,
  onBookmarksChange,
  toggleSavedResourceId,
} from "../bookmarks";
import { tintFor } from "../palette";

export { isAlmanacOriginal };

function faviconUrl(link: string): string | null {
  if (isAlmanacOriginal(link)) return null;
  try {
    const { hostname } = new URL(link);
    return `https://www.google.com/s2/favicons?sz=128&domain=${hostname}`;
  } catch {
    return null;
  }
}

// Cards showed the full description everywhere, which turned a grid into a
// wall of text. Lead with the first sentence — these descriptions are written
// claim-first, so it carries the point — and keep the rest behind "Details".
function firstSentence(text: string, max = 140): string {
  const trimmed = text.trim();
  const match = trimmed.match(/^.*?[.!?](?=\s|$)/);
  const lead = match ? match[0] : trimmed;
  if (lead.length <= max) return lead;
  return `${lead.slice(0, max).replace(/\s+\S*$/, "")}…`;
}

const COST_LABEL: Record<string, string> = {
  free: "Free",
  paid: "Paid",
  freemium: "Freemium",
};

export interface ResourceCardProps {
  resource: Resource;
  view?: "grid" | "list" | "large";
  onSelectTag?: (tag: string) => void;
  onSelectStandard?: (standard: string) => void;
  isSaved?: boolean;
  onToggleSave?: (id: number) => void;
  onAdapt?: (resource: Resource) => void;
}

export default function ResourceCard({
  resource,
  view = "grid",
  onSelectTag,
  onSelectStandard,
  isSaved: isSavedProp,
  onToggleSave,
  onAdapt,
}: ResourceCardProps) {
  const [visited, setVisited] = useState(!!resource.visited_at);
  const [expanded, setExpanded] = useState(false);
  const [planOpen, setPlanOpen] = useState(false);
  const [localSaved, setLocalSaved] = useState(() =>
    isSavedProp !== undefined ? isSavedProp : isResourceSaved(resource.id, loadSavedResourceIds())
  );

  useEffect(() => {
    if (isSavedProp !== undefined) return;
    return onBookmarksChange((ids) => {
      setLocalSaved(ids.includes(resource.id));
    });
  }, [resource.id, isSavedProp]);

  const saved = isSavedProp !== undefined ? isSavedProp : localSaved;

  const handleToggleBookmark = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    if (onToggleSave) {
      onToggleSave(resource.id);
    } else {
      const res = toggleSavedResourceId(resource.id);
      setLocalSaved(res.saved);
    }
  };

  const handleAdapt = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    onAdapt?.(resource);
  };

  const isOriginal = isAlmanacOriginal(resource.link);

  const handleOpen = () => {
    markVisited(resource.id).catch(() => {});
    setVisited(true);
  };

  const handleToggleExpand = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    handleOpen();
    setExpanded(!expanded);
    setPlanOpen(!expanded);
  };

  const handleCardClick = (e: React.MouseEvent) => {
    if (!isOriginal) return;
    const target = e.target as HTMLElement;
    if (
      target.closest("button") ||
      target.closest("a") ||
      target.closest("input") ||
      target.closest("select")
    ) {
      return;
    }
    handleToggleExpand(e);
  };

  // The full plan text comes back on the resource (`plan_text`); "Read the plan"
  // opens it right on the card.
  const handleOpenPlan = () => {
    handleOpen();
    setPlanOpen((v) => !v);
  };

  const favicon = faviconUrl(resource.link);
  const tint = tintFor(resource.link);
  const ageLabel =
    resource.age_min != null && resource.age_max != null
      ? `ages ${resource.age_min}–${resource.age_max}`
      : null;
  const durationLabel =
    resource.duration_minutes != null ? `${resource.duration_minutes} min` : null;
  const meta = [resource.subject, resource.resource_type].filter(Boolean).join(" · ");

  // The glanceable facts a teacher scans for — time, who it's for, and what
  // they'll need — up front on the card, not buried in Details. Only the
  // facts a resource actually lists get a pill.
  const gradesLabel =
    resource.grade_band === "All"
      ? "All grades"
      : resource.grade_band
        ? `Grades ${resource.grade_band}`
        : null;
  const whoLabel = [gradesLabel, ageLabel].filter(Boolean).join(" · ");
  const facts: { icon: string; text: string; long?: boolean }[] = [];
  if (durationLabel) facts.push({ icon: "⏱", text: durationLabel });
  if (whoLabel) facts.push({ icon: "🎂", text: whoLabel });
  if (resource.materials)
    facts.push({
      icon: "🧰",
      text:
        resource.materials.length > 72
          ? `${resource.materials.slice(0, 72).replace(/\s+\S*$/, "")}…`
          : resource.materials,
      long: true,
    });

  // Only worth calling out when it's bigger than a single lesson.
  const scopeLabel =
    resource.scope && resource.scope !== "lesson"
      ? SCOPE_LABELS[resource.scope as Scope] ?? resource.scope
      : null;

  // Per-principle "why this applies", parsed from the newline/`;`-separated
  // udl_rationale string -> { principle: reason }.
  const rationale: Record<string, string> = {};
  (resource.udl_rationale || "")
    .split(/[\n;]+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .forEach((line) => {
      const m = line.match(/^([a-z_ &]+?)\s*[:\-]\s*(.+)$/i);
      if (m) rationale[m[1].trim().toLowerCase().replace(/[ &]+/g, "_")] = m[2].trim();
    });

  const description = resource.description || "";
  const summary = description ? firstSentence(description) : "";
  const hasMore =
    isOriginal ||
    description.length > summary.length ||
    resource.learning_outcomes.length > 0 ||
    !!resource.materials ||
    !!resource.credit_note ||
    (resource.standard_codes && resource.standard_codes.length > 0);

  const tintStyle = {
    "--card-accent": tint.accent,
    "--card-wash": tint.wash,
  } as CSSProperties;

  return (
    <div
      className={`entry-card view-${view}${visited ? " visited" : ""}${isOriginal ? " is-original" : ""}`}
      style={tintStyle}
      onClick={isOriginal ? handleCardClick : undefined}
    >
      <div className="entry-card-accent" aria-hidden="true" />
      <div className="entry-card-head">
        <div className="entry-card-logo">
          {favicon ? (
            <img src={favicon} alt="" loading="lazy" />
          ) : (
            <span className="entry-card-logo-fallback">
              {(resource.title || resource.link)[0]?.toUpperCase()}
            </span>
          )}
        </div>
        <div className="entry-card-headings">
          <h3>
            {isOriginal ? (
              <>
                <button
                  type="button"
                  className="entry-title-btn"
                  onClick={handleToggleExpand}
                  aria-expanded={expanded}
                >
                  {resource.title || resource.link}
                </button>
                <span
                  className="almanac-original-badge original-badge"
                  title="Almanac Original resource"
                >
                  Almanac Original
                </span>
              </>
            ) : (
              <a href={resource.link} target="_blank" rel="noreferrer" onClick={handleOpen}>
                {resource.title || resource.link}
                <span className="nav-arrow" aria-hidden="true"> ↗</span>
              </a>
            )}
          </h3>
          <span className="entry-card-url">{resource.link}</span>
          <div className="meta">
            {meta}
            {resource.publisher
              ? ` — ${resource.publisher}`
              : resource.source_site
                ? ` — ${resource.source_site}`
                : ""}
          </div>
          <div className="badge-row">
            <span className={`cost-badge cost-${resource.cost}`}>
              {COST_LABEL[resource.cost] ?? resource.cost}
              {resource.price_note ? ` · ${resource.price_note}` : ""}
            </span>
            {resource.credit_type && (
              <span
                className="credit-badge"
                title={resource.credit_note || "Credit granted on completion"}
              >
                {creditLabel(resource.credit_type, resource.credit_hours)}
              </span>
            )}
            {scopeLabel && resource.audience === "students" && (
              <span className={`scope-badge scope-${resource.scope}`}>{scopeLabel}</span>
            )}
            {resource.granularity === "collection" && (
              <span
                className="scope-badge"
                title="Links a browse / portal page, not one class-ready resource"
              >
                Browse page
              </span>
            )}
            {resource.link_status === "dead" && (
              <span
                className="link-warn-badge"
                title="Our last check couldn't reach this page — it may have moved or been removed"
              >
                ⚠ link may be broken
              </span>
            )}
            {visited && (
              <span className="visited-badge" title="You've opened this before">
                ✓ visited
              </span>
            )}
          </div>
        </div>
        <div className="entry-card-actions">
          <button
            type="button"
            className="adapt-btn"
            onClick={handleAdapt}
            aria-label="Adapt in Studio"
            title="Adapt this lesson in Lesson Studio"
          >
            Adapt in Studio
          </button>
          <button
            type="button"
            className={`bookmark-btn${saved ? " saved" : ""}`}
            onClick={handleToggleBookmark}
            aria-label={saved ? "Remove bookmark" : "Bookmark resource"}
            aria-pressed={saved}
            title={saved ? "Remove bookmark" : "Bookmark resource"}
          >
            {saved ? "★" : "☆"}
          </button>
        </div>
      </div>

      <div className="entry-card-body">
        {facts.length > 0 && (
          <div className="fact-row" aria-label="Lesson facts">
            {facts.map((f, i) => (
              <span key={i} className={`fact${f.long ? " fact-long" : ""}`} title={f.long ? resource.materials ?? undefined : undefined}>
                <span aria-hidden="true">{f.icon}</span> {f.text}
              </span>
            ))}
          </div>
        )}
        {summary && (
          <p className={`entry-summary${description && description !== summary ? " has-full-desc" : ""}`}>
            {summary}
          </p>
        )}
        {hasMore && (
          <div className={`entry-details${expanded ? " is-expanded" : ""}`}>
            {description && description !== summary && (
              <p className="entry-description-full">{description}</p>
            )}
            {resource.learning_outcomes.length > 0 && (
              <ul className="outcomes">
                {resource.learning_outcomes.map((o, i) => (
                  <li key={i}>{o}</li>
                ))}
              </ul>
            )}
            {resource.materials && (
              <p className="materials">
                <strong>Materials:</strong> {resource.materials}
              </p>
            )}
            {resource.credit_note && (
              <p className="materials">
                <strong>Credit:</strong> {resource.credit_note}
              </p>
            )}
            {resource.standard_codes && resource.standard_codes.length > 0 && (
              <p className="materials standards">
                <strong>Standards:</strong>{" "}
                {resource.standard_codes.map((code) => (
                  <button
                    key={code}
                    type="button"
                    className="standard-pill badge-pill"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectStandard?.(code);
                    }}
                    title={`Filter by standard: ${code}`}
                  >
                    {code}
                  </button>
                ))}
              </p>
            )}
            <div className="entry-detail-actions">
              <button
                type="button"
                className="adapt-btn-detail"
                onClick={handleAdapt}
                aria-label="Adapt in Studio"
                title="Adapt this lesson in Lesson Studio"
              >
                Adapt in Studio
              </button>
              <button
                type="button"
                className={`bookmark-toggle-detail${saved ? " saved" : ""}`}
                onClick={handleToggleBookmark}
                aria-pressed={saved}
                aria-label={saved ? "Remove bookmark" : "Bookmark resource"}
              >
                <span aria-hidden="true">{saved ? "★" : "☆"}</span> {saved ? "Saved in bookmarks" : "Save to bookmarks"}
              </button>
            </div>
          </div>
        )}
        {hasMore && (
          <button
            className="entry-more"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
          >
            {expanded ? "Less" : "Details"}
          </button>
        )}
        {isOriginal && resource.plan_text && (
          <button
            className="entry-more"
            onClick={handleOpenPlan}
            aria-expanded={planOpen}
          >
            {planOpen ? "Close the plan" : "Read the plan"}
          </button>
        )}
        {isOriginal && planOpen && resource.plan_text && (
          <div className="entry-plan">
            {resource.plan_text
              .split(/\n{2,}/)
              .map((para) => para.trim())
              .filter(Boolean)
              .map((para, i) => (
                <p key={i}>{para}</p>
              ))}
          </div>
        )}
        <div className="udl-row">
          {resource.udl_principles.map((p) => (
            <span
              key={p}
              className={`udl-pill udl-${p}${rationale[p] ? " has-why" : ""}`}
              title={
                rationale[p]
                  ? `Why ${UDL_LABELS[p as UdlPrinciple] ?? p}: ${rationale[p]}`
                  : undefined
              }
            >
              {UDL_LABELS[p as UdlPrinciple] ?? p}
              {rationale[p] ? " ⓘ" : ""}
            </span>
          ))}
        </div>
        <div className="tag-row">
          {(resource.tags || []).map((t) => (
            <button
              key={t}
              type="button"
              className="tag-pill badge-pill"
              onClick={(e) => {
                e.stopPropagation();
                onSelectTag?.(t);
              }}
              title={`Filter by theme: ${t}`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
