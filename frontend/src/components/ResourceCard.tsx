import { useEffect, useState } from "react";

import {
  Resource,
  SCOPE_LABELS,
  UDL_LABELS,
  UDL_PRINCIPLES,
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
import {
  gradesLine,
  leadSentences,
  planOpening,
  previewChecklist,
  previewKind,
  udlChecklist,
} from "../preview";

export { isAlmanacOriginal };

const COST_LABEL: Record<string, string> = {
  free: "Free",
  paid: "Paid",
  freemium: "Freemium",
};

export interface ResourceCardProps {
  resource: Resource;
  onSelectTag?: (tag: string) => void;
  onSelectStandard?: (standard: string) => void;
  isSaved?: boolean;
  onToggleSave?: (id: number) => void;
  onAdapt?: (resource: Resource) => void;
}

/** One search result as a row: preview box, text, UDL checklist and actions. */
export default function ResourceCard({
  resource,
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
    // The read-only public build refuses writes, so a failed mark is fine.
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
    if (target.closest("button, a, input, select, .entry-plan, .entry-details")) {
      return;
    }
    handleToggleExpand(e);
  };

  // The full plan text comes back on the resource (`plan_text`); "Read the plan"
  // opens it right in the row.
  const handleOpenPlan = () => {
    handleOpen();
    setPlanOpen((v) => !v);
  };

  const title = resource.title || resource.link;
  const checklist = previewChecklist(resource);
  const opening = isOriginal ? planOpening(resource.plan_text) : [];
  const grades = gradesLine(resource);
  const cost = `${COST_LABEL[resource.cost] ?? resource.cost}${
    resource.price_note ? ` · ${resource.price_note}` : ""
  }`;
  const source = resource.publisher || (isOriginal ? null : resource.source_site);
  const udl = udlChecklist(resource.udl_principles, UDL_PRINCIPLES);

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
  const reasons = resource.udl_principles.filter((p) => rationale[p]);

  const description = resource.description || "";
  const summary = description ? leadSentences(description) : "";
  const tags = resource.tags || [];
  const hasMore =
    isOriginal ||
    Boolean(onAdapt) ||
    description.length > summary.length ||
    resource.learning_outcomes.length > 0 ||
    !!resource.materials ||
    !!resource.credit_note ||
    tags.length > 0 ||
    reasons.length > 0 ||
    (resource.standard_codes && resource.standard_codes.length > 0);

  return (
    <article
      className={`entry-card${visited ? " visited" : ""}${isOriginal ? " is-original" : ""}`}
      onClick={isOriginal ? handleCardClick : undefined}
    >
      <div className="entry-preview">
        <p className="preview-kind">{previewKind(resource, SCOPE_LABELS)}</p>
        <dl className="preview-facts">
          {resource.duration_minutes != null && (
            <div>
              <dt>Time</dt>
              <dd>{resource.duration_minutes} min</dd>
            </div>
          )}
          {grades && (
            <div>
              <dt>For</dt>
              <dd>{grades}</dd>
            </div>
          )}
          <div>
            <dt>Cost</dt>
            <dd className="preview-cost">{cost}</dd>
          </div>
        </dl>
        {opening.length > 0 ? (
          <div className="preview-sheet" aria-label="Opening lines of the plan">
            {opening.map((line, i) => (
              <p key={i}>{line}</p>
            ))}
          </div>
        ) : (
          checklist && (
            <>
              <p className="preview-list-title">{checklist.title}</p>
              <ul className="preview-checklist">
                {checklist.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              {checklist.more > 0 && <p className="preview-more">and {checklist.more} more</p>}
            </>
          )
        )}
      </div>

      <div className="entry-main">
        <div className="entry-card-headings">
          <h3>
            {isOriginal ? (
              <button
                type="button"
                className="entry-title-btn"
                onClick={handleToggleExpand}
                aria-expanded={expanded}
              >
                {title}
              </button>
            ) : (
              <a href={resource.link} target="_blank" rel="noreferrer" onClick={handleOpen}>
                {title}
                <span className="nav-arrow" aria-hidden="true"> ↗</span>
              </a>
            )}
          </h3>
          <span className="entry-card-url">{resource.link}</span>
          <p className="meta">
            <span>{resource.subject}</span>
            {source && <span>{source}</span>}
            {resource.credit_type && (
              <span className="credit-badge" title={resource.credit_note || "Credit granted on completion"}>
                {creditLabel(resource.credit_type, resource.credit_hours)}
              </span>
            )}
            {isOriginal && (
              <span className="almanac-original-badge original-badge" title="Almanac Original resource">
                Almanac Original
              </span>
            )}
            {visited && <span className="sr-only">Opened before</span>}
          </p>
          {resource.link_status === "dead" && (
            <p className="link-warn-badge">
              Link may be broken. Our last check could not reach this page.
            </p>
          )}
        </div>

        <div className="entry-card-body">
          {/* The full text starts with the summary, so show one or the other. */}
          {summary && !(expanded && description !== summary) && (
            <p className={`entry-summary${description !== summary ? " has-full-desc" : ""}`}>{summary}</p>
          )}
          {hasMore && (
            <div id={`details-${resource.id}`} className={`entry-details${expanded ? " is-expanded" : ""}`}>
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
              {reasons.map((p) => (
                <p className="materials" key={p}>
                  <strong>Why {UDL_LABELS[p as UdlPrinciple] ?? p}:</strong> {rationale[p]}
                </p>
              ))}
              {resource.standard_codes && resource.standard_codes.length > 0 && (
                <p className="materials standards">
                  <strong>Standards:</strong>{" "}
                  {resource.standard_codes.map((code) => (
                    <button
                      key={code}
                      type="button"
                      className="standard-pill"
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
              {tags.length > 0 && (
                <p className="materials tag-row">
                  <strong>Themes:</strong>{" "}
                  {tags.map((t) => (
                    <button
                      key={t}
                      type="button"
                      className="tag-pill"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectTag?.(t);
                      }}
                      title={`Filter by theme: ${t}`}
                    >
                      {t}
                    </button>
                  ))}
                </p>
              )}
              {onAdapt && (
                <div className="entry-detail-actions">
                  <button type="button" className="adapt-btn-detail" onClick={handleAdapt}>
                    Adapt in Studio
                  </button>
                </div>
              )}
            </div>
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
          {hasMore && (
            <button
              type="button"
              className="entry-more"
              onClick={() => setExpanded((v) => !v)}
              aria-expanded={expanded}
              aria-controls={`details-${resource.id}`}
            >
              {expanded ? "Hide details" : "Details"}
            </button>
          )}
        </div>
      </div>

      <div className="entry-aside">
        {udl ? (
          <ul className="udl-list" aria-label="UDL principles">
            {udl.map(({ principle, supported }) => (
              <li key={principle} className={supported ? "is-supported" : "is-missing"}>
                <span className="udl-mark" aria-hidden="true">
                  {supported ? "✓" : "–"}
                </span>
                {UDL_LABELS[principle]}
                <span className="sr-only">{supported ? ": yes" : ": not tagged"}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="udl-untagged">UDL not tagged yet</p>
        )}
        <div className="entry-card-actions">
          {!isOriginal ? (
            <a
              className="entry-open"
              href={resource.link}
              target="_blank"
              rel="noreferrer"
              onClick={handleOpen}
              aria-label={`Open resource: ${title}`}
            >
              Open resource
            </a>
          ) : resource.plan_text ? (
            <button type="button" className="entry-open" onClick={handleOpenPlan} aria-expanded={planOpen}>
              {planOpen ? "Close the plan" : "Read the plan"}
            </button>
          ) : null}
          <button
            type="button"
            className={`bookmark-btn${saved ? " saved" : ""}`}
            onClick={handleToggleBookmark}
            aria-pressed={saved}
          >
            {saved ? "Saved" : "Save"}
          </button>
        </div>
      </div>
    </article>
  );
}
