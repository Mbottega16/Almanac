import { useCallback, useEffect, useRef, useState } from "react";

import {
  NameCount,
  Resource,
  StandardCount,
  UdlCoverage,
  fetchAudiences,
  fetchStandards,
  fetchSubjects,
  fetchTags,
  fetchUdlCoverage,
  searchResources,
} from "../api/client";
import FilterBar from "../components/FilterBar";
import { EMPTY_FILTERS, Filters, loadSavedSort, saveSort, switchAudience, toQuery } from "../api/filters";
import ExportDropdown from "../components/ExportDropdown";
import ResourceCard from "../components/ResourceCard";
import UdlCoverageStrip from "../components/UdlCoverageStrip";
import { durationInBucket, SUGGESTION_CHIPS, type SuggestionChip } from "../discovery";
import {
  loadSavedResourceIds,
  onBookmarksChange,
  toggleSavedResourceId,
} from "../bookmarks";

export { SUGGESTION_CHIPS, type SuggestionChip };

export function EmptyState({
  onClearFilters,
  onApplyPreset,
  suggestionChips = SUGGESTION_CHIPS,
  isSavedFilter = false,
  onBrowseLibrary,
  onToggleSaved,
}: {
  onClearFilters: () => void;
  onApplyPreset?: (preset: Partial<Filters>) => void;
  suggestionChips?: SuggestionChip[];
  isSavedFilter?: boolean;
  onBrowseLibrary?: () => void;
  onToggleSaved?: () => void;
}) {
  const handleBrowseLibrary = onBrowseLibrary ?? onToggleSaved ?? (() => onClearFilters());

  if (isSavedFilter) {
    return (
      <div className="empty-state empty-state-saved" role="status">
        <p className="empty-state-message">
          You haven't saved any resources yet. Click the star on any lesson card to keep it handy here.
        </p>
        <div className="empty-state-actions">
          <button
            type="button"
            className="clear-filters-btn browse-library-btn"
            onClick={handleBrowseLibrary}
          >
            Browse Library
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="empty-state" role="status">
      <p className="empty-state-message">No resources found matching your active filters</p>
      <div className="empty-state-actions">
        <button
          type="button"
          className="clear-filters-btn"
          onClick={onClearFilters}
        >
          Clear All Filters
        </button>
      </div>
      <div className="empty-state-suggestions" role="group" aria-label="Suggested quick filters">
        <span className="empty-state-suggestions-label">Try one of these quick filters:</span>
        <div className="empty-state-chips">
          {suggestionChips.map((chip) => (
            <button
              key={chip.label}
              type="button"
              className="suggestion-chip"
              onClick={() => onApplyPreset?.(chip.preset)}
            >
              {chip.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

type ViewMode = "grid" | "list" | "large";
const VIEW_STORAGE_KEY = "almanac.viewMode";
// Results arrive a page at a time as the user scrolls. The API used to hand
// back a silent 50 and stop, so "385 results" rendered 50 cards.
const PAGE_SIZE = 60;

function loadViewMode(): ViewMode {
  try {
    const stored = localStorage.getItem(VIEW_STORAGE_KEY);
    if (stored === "grid" || stored === "list" || stored === "large") return stored;
  } catch {
    // ignore — falls through to default
  }
  return "grid";
}

export default function BrowsePage({
  initialFilters,
  onAdapt,
}: {
  initialFilters?: Filters;
  onAdapt?: (resource: Resource) => void;
}) {
  const [filters, setFilters] = useState<Filters>(() => ({
    ...EMPTY_FILTERS,
    sort: initialFilters?.sort ?? loadSavedSort(),
    ...initialFilters,
  }));
  const [resources, setResources] = useState<Resource[]>([]);
  const [total, setTotal] = useState(0);
  const [unmatched, setUnmatched] = useState<string[]>([]);
  const [subjects, setSubjects] = useState<NameCount[]>([]);
  const [tags, setTags] = useState<NameCount[]>([]);
  const [standards, setStandards] = useState<StandardCount[]>([]);
  const [audiences, setAudiences] = useState<NameCount[]>([]);
  const [coverage, setCoverage] = useState<UdlCoverage | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<ViewMode>(loadViewMode);
  // Duration-filter mode: when a client-side duration bucket constraint is set we
  // fetch candidate resources and filter/page them client-side.
  const [localPool, setLocalPool] = useState<Resource[] | null>(null);
  const [savedIds, setSavedIds] = useState<Set<number>>(() => new Set(loadSavedResourceIds()));
  // Bumped on every new search so a slow page from the previous search can't
  // land on top of the new results.
  const generation = useRef(0);
  const sentinel = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    return onBookmarksChange((ids) => {
      setSavedIds(new Set(ids));
    });
  }, []);

  const handleToggleSave = useCallback((id: number) => {
    const next = toggleSavedResourceId(id);
    setSavedIds(new Set(next.ids));
  }, []);

  const changeView = (next: ViewMode) => {
    setView(next);
    try {
      localStorage.setItem(VIEW_STORAGE_KEY, next);
    } catch {
      // ignore — per-viewer convenience only
    }
  };

  useEffect(() => {
    fetchSubjects().then(setSubjects).catch(() => {});
    fetchTags().then(setTags).catch(() => {});
    fetchStandards().then(setStandards).catch(() => {});
    fetchAudiences().then(setAudiences).catch(() => {});
  }, []);

  useEffect(() => {
    if (filters.sort) {
      saveSort(filters.sort);
    }
  }, [filters.sort]);

  const lessonMode = filters.audience === "students";
  // A "theme search" is any query or theme filter — that's when the UDL
  // coverage strip is meaningful. It's a lesson-planning readout, so it
  // stays off in professional learning.
  const themeActive = lessonMode && (filters.q.trim() !== "" || filters.tag !== "");
  const savedKey = filters.saved ? Array.from(savedIds).sort().join(",") : "";

  useEffect(() => {
    const mine = ++generation.current;
    setLoading(true);
    setError(null);
    const handle = setTimeout(() => {
      if (filters.duration) {
        if (filters.saved && savedIds.size === 0) {
          setLocalPool([]);
          setResources([]);
          setTotal(0);
          setUnmatched([]);
          setLoading(false);
          setCoverage(null);
          return;
        }

        // Fetch candidate resources page by page, then filter client-side.
        (async () => {
          const all: Resource[] = [];
          let apiTotal = Infinity;
          let unmatchedTerms: string[] = [];
          const idsParam = filters.saved ? Array.from(savedIds).sort((a, b) => a - b).join(",") : undefined;
          for (let offset = 0; offset < apiTotal && offset < 5000; offset += 200) {
            const res = await searchResources({
              ...toQuery(filters),
              ids: idsParam,
              limit: 200,
              offset,
            });
            apiTotal = res.total;
            unmatchedTerms = res.unmatched_terms ?? unmatchedTerms;
            all.push(...res.items);
            if (res.items.length === 0) break;
          }
          return { all, unmatchedTerms };
        })()
          .then(({ all, unmatchedTerms }) => {
            if (mine !== generation.current) return;
            let pool = all;
            if (filters.duration) {
              pool = pool.filter((r) =>
                durationInBucket(r.duration_minutes, filters.duration)
              );
            }
            if (filters.saved) {
              pool = pool.filter((r) => savedIds.has(r.id));
            }
            setLocalPool(pool);
            setResources(pool.slice(0, PAGE_SIZE));
            setTotal(pool.length);
            setUnmatched(unmatchedTerms);
          })
          .catch(() => {
            if (mine === generation.current) {
              setError("Couldn't reach the Almanac backend — is it running?");
            }
          })
          .finally(() => {
            if (mine === generation.current) setLoading(false);
          });
      } else {
        if (filters.saved && savedIds.size === 0) {
          setLocalPool([]);
          setResources([]);
          setTotal(0);
          setUnmatched([]);
          setLoading(false);
          setCoverage(null);
          return;
        }

        setLocalPool(null);
        const idsParam = filters.saved ? Array.from(savedIds).sort((a, b) => a - b).join(",") : undefined;
        searchResources({ ...toQuery(filters), ids: idsParam, limit: PAGE_SIZE, offset: 0 })
          .then((res) => {
            if (mine !== generation.current) return;
            setResources(res.items);
            setTotal(res.total);
            setUnmatched(res.unmatched_terms ?? []);
          })
          .catch(() => {
            if (mine === generation.current) {
              setError("Couldn't reach the Almanac backend — is it running?");
            }
          })
          .finally(() => {
            if (mine === generation.current) setLoading(false);
          });
      }

      if (themeActive) {
        const { udl: _udl, ...coverageFilters } = toQuery(filters);
        const idsParam = filters.saved ? Array.from(savedIds).sort((a, b) => a - b).join(",") : undefined;
        fetchUdlCoverage({ ...coverageFilters, ids: idsParam })
          .then((c) => mine === generation.current && setCoverage(c))
          .catch(() => setCoverage(null));
      } else {
        setCoverage(null);
      }
    }, 200); // debounce typing in the search box
    return () => clearTimeout(handle);
  }, [filters, themeActive, savedKey]);

  const hasMore = !loading && resources.length < total;

  const loadMore = useCallback(() => {
    if (!hasMore || loadingMore) return;
    if (localPool) {
      // Duration mode: the next page is already here, just slice more off.
      setResources((prev) => localPool.slice(0, prev.length + PAGE_SIZE));
      return;
    }
    const mine = generation.current;
    setLoadingMore(true);
    const idsParam = filters.saved ? Array.from(savedIds).sort((a, b) => a - b).join(",") : undefined;
    searchResources({ ...toQuery(filters), ids: idsParam, limit: PAGE_SIZE, offset: resources.length })
      .then((res) => {
        if (mine !== generation.current) return;
        setResources((prev) => {
          const seen = new Set(prev.map((r) => r.id));
          return [...prev, ...res.items.filter((r) => !seen.has(r.id))];
        });
        setTotal(res.total);
      })
      .catch(() => {})
      .finally(() => setLoadingMore(false));
  }, [filters, hasMore, loadingMore, resources.length, localPool, savedIds]);

  // Fetch the next page when the end of the list scrolls into view. The
  // button below stays as the fallback for keyboards and old browsers.
  useEffect(() => {
    const node = sentinel.current;
    if (!node || !hasMore || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => entries.some((e) => e.isIntersecting) && loadMore(),
      { rootMargin: "600px 0px" }
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMore, loadMore]);

  const countFor = (name: string) => audiences.find((a) => a.name === name)?.count;
  const changeAudience = (audience: Filters["audience"]) =>
    setFilters(switchAudience(filters, audience));

  const handleSelectTag = useCallback((tag: string) => {
    setFilters((prev) => ({ ...prev, tag }));
  }, []);

  const handleSelectStandard = useCallback((standard: string) => {
    setFilters((prev) => ({ ...prev, standard }));
  }, []);

  const handleClearFilters = useCallback(() => {
    setFilters((prev) => ({
      ...EMPTY_FILTERS,
      sort: prev.sort,
      audience: prev.audience,
    }));
  }, []);

  const handleApplyPreset = useCallback((preset: Partial<Filters>) => {
    setFilters((prev) => ({
      ...EMPTY_FILTERS,
      sort: prev.sort,
      ...preset,
    }));
  }, []);

  const handleBrowseLibrary = useCallback(() => {
    setFilters((prev) => ({ ...prev, saved: false }));
  }, []);

  const filteredResources = resources;

  return (
    <div>
      <div className="audience-switch" role="tablist" aria-label="What are you looking for">
        <button
          role="tab"
          aria-selected={lessonMode}
          className={lessonMode ? "active" : ""}
          onClick={() => changeAudience("students")}
        >
          <span className="audience-title">Lesson planning</span>
          <span className="audience-sub">
            Things to teach with{countFor("students") != null ? ` · ${countFor("students")}` : ""}
          </span>
        </button>
        <button
          role="tab"
          aria-selected={!lessonMode}
          className={!lessonMode ? "active" : ""}
          onClick={() => changeAudience("educators")}
        >
          <span className="audience-title">Professional learning</span>
          <span className="audience-sub">
            Courses &amp; CEUs for you
            {countFor("educators") != null ? ` · ${countFor("educators")}` : ""}
          </span>
        </button>
      </div>

      <FilterBar
        filters={filters}
        onChange={setFilters}
        subjects={subjects}
        tags={tags}
        standards={standards}
        savedCount={savedIds.size}
      />
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {!error && (
        <>
          {coverage && (
            <UdlCoverageStrip
              coverage={coverage}
              active={filters.udl}
              onPick={(principle) => setFilters((f) => ({ ...f, udl: principle }))}
            />
          )}
          {!loading && unmatched.length > 0 && total > 0 && (
            <p className="search-note">
              No matches for{" "}
              {unmatched.map((t, i) => (
                <span key={t}>
                  {i > 0 && ", "}
                  <strong>“{t}”</strong>
                </span>
              ))}
              . Showing the closest matches for the rest of your search.
            </p>
          )}
          <div className="results-row">
            <p>
              {loading
                ? "Loading…"
                : total === 0
                  ? "No results"
                  : `Showing ${filteredResources.length} of ${total} result${total === 1 ? "" : "s"}`}
            </p>
            <div className="results-actions">
              <ExportDropdown
                resources={localPool ?? filteredResources}
                filters={filters}
                disabled={loading || (localPool ?? filteredResources).length === 0}
              />
              <div className="view-toggle" role="group" aria-label="View">
                <button
                  className={view === "list" ? "active" : ""}
                  onClick={() => changeView("list")}
                  title="List view"
                  aria-pressed={view === "list"}
                >
                  ☰
                </button>
                <button
                  className={view === "grid" ? "active" : ""}
                  onClick={() => changeView("grid")}
                  title="Grid view"
                  aria-pressed={view === "grid"}
                >
                  ▦
                </button>
                <button
                  className={view === "large" ? "active" : ""}
                  onClick={() => changeView("large")}
                  title="Large panels"
                  aria-pressed={view === "large"}
                >
                  ▢
                </button>
              </div>
            </div>
          </div>
          <div className={`entries-grid view-${view}`}>
            {filteredResources.map((r) => (
              <ResourceCard
                key={r.id}
                resource={r}
                view={view}
                onSelectTag={handleSelectTag}
                onSelectStandard={handleSelectStandard}
                isSaved={savedIds.has(r.id)}
                onToggleSave={handleToggleSave}
                onAdapt={onAdapt}
              />
            ))}
          </div>
          {hasMore && (
            <div ref={sentinel} className="load-more">
              <button onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? "Loading…" : `Show more (${total - filteredResources.length} left)`}
              </button>
            </div>
          )}
          {!loading && filteredResources.length === 0 && (
            <EmptyState
              onClearFilters={handleClearFilters}
              onApplyPreset={handleApplyPreset}
              isSavedFilter={!!filters.saved}
              onBrowseLibrary={handleBrowseLibrary}
              onToggleSaved={handleBrowseLibrary}
            />
          )}
        </>
      )}
    </div>
  );
}
