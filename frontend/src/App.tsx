import { useEffect, useRef, useState } from "react";

import {
  ApiError,
  Resource,
  fetchAudiences,
  fetchAuthStatus,
  isAlmanacOriginal,
  markVisited,
  randomResource,
  searchResources,
} from "./api/client";
import { EMPTY_FILTERS, Filters, loadSavedSort } from "./api/filters";
import LoginGate from "./components/LoginGate";
import {
  DisplaySettings,
  loadDisplaySettings,
  saveDisplaySettings,
  applyDisplayClasses,
} from "./displayTheme";
import BrowsePage from "./pages/BrowsePage";
import CapturePage from "./pages/CapturePage";
import DiscoverPage from "./pages/DiscoverPage";
import LessonStudioPage from "./pages/LessonStudioPage";
import StatsPage from "./pages/StatsPage";
import {
  Tab,
  buildSearch,
  hasUrlState,
  onlyTypingChanged,
  parseFiltersFromUrl,
  parseTabFromUrl,
} from "./utils/urlParams";

const DISCOVERED_KEY = "almanac.discovered";

function seenDiscover(): boolean {
  try {
    return localStorage.getItem(DISCOVERED_KEY) === "1";
  } catch {
    return false;
  }
}

export default function App() {
  const [tab, setTab] = useState<Tab>(() => parseTabFromUrl(window.location.search));
  const [authed, setAuthed] = useState<boolean | null>(null); // null = still checking
  const [readOnly, setReadOnly] = useState(false); // public build: hide every write control
  // A shared link goes straight to its results, not to the guided questions.
  const [discovering, setDiscovering] = useState(
    () => !hasUrlState(window.location.search) && !seenDiscover()
  );
  const [browseFilters, setBrowseFilters] = useState<Filters>(() =>
    parseFiltersFromUrl(window.location.search, loadSavedSort())
  );
  const [browseKey, setBrowseKey] = useState(0);
  const [display, setDisplay] = useState<DisplaySettings>(loadDisplaySettings);
  const [studioResource, setStudioResource] = useState<Resource | null>(null);
  const [libraryTotal, setLibraryTotal] = useState<number | null>(null);

  const handleAdapt = (resource: Resource) => {
    setStudioResource(resource);
    setTab("studio");
    setDiscovering(false);
  };

  // Apply corresponding classes to document.documentElement and persist to localStorage
  useEffect(() => {
    applyDisplayClasses(display);
    saveDisplaySettings(display);
  }, [display]);

  useEffect(() => {
    (async () => {
      try {
        const { gate_enabled, read_only } = await fetchAuthStatus();
        setReadOnly(!!read_only);
        if (!gate_enabled) return setAuthed(true);
        // Gate is on — probe a protected route to see if we already have a cookie.
        try {
          await searchResources({});
          setAuthed(true);
        } catch (e) {
          setAuthed(e instanceof ApiError && e.status === 401 ? false : true);
        }
      } catch {
        setAuthed(true); // if even the status check fails, don't hard-block the UI
      }
    })();
  }, []);
  const [rolling, setRolling] = useState(false);

  // The count in the headline comes from the library itself, so it stays true.
  useEffect(() => {
    if (authed !== true) return;
    fetchAudiences()
      .then((rows) => setLibraryTotal(rows.reduce((sum, r) => sum + r.count, 0)))
      .catch(() => {});
  }, [authed]);

  // Keep the address bar in step with the view.
  const lastView = useRef<{ tab: Tab; filters: Filters } | null>(null);
  useEffect(() => {
    if (discovering) return;
    const search = buildSearch(tab, browseFilters);
    const before = lastView.current;
    lastView.current = { tab, filters: browseFilters };
    if (search === window.location.search) return;
    // Leaving a Capture link the read-only site can't show replaces it, or Back
    // would land on it and bounce forward again.
    const replace =
      !before ||
      (readOnly && before.tab === "capture") ||
      (before.tab === tab && onlyTypingChanged(before.filters, browseFilters));
    try {
      window.history[replace ? "replaceState" : "pushState"](
        null,
        "",
        `${window.location.pathname}${search}`
      );
    } catch {
      // Safari throttles rapid history writes; the next change catches up.
    }
  }, [tab, browseFilters, discovering, readOnly]);

  // The public build has no Capture screen; a link to it opens Browse.
  useEffect(() => {
    if (readOnly && tab === "capture") setTab("browse");
  }, [readOnly, tab]);

  // Back and forward restore the view the address describes.
  useEffect(() => {
    const onPopState = () => {
      const nextTab = parseTabFromUrl(window.location.search);
      setTab(nextTab);
      if (nextTab === "browse") {
        setBrowseFilters(parseFiltersFromUrl(window.location.search, "newest"));
        setBrowseKey((k) => k + 1);
      }
      setDiscovering(false);
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const handleSurpriseMe = async () => {
    setRolling(true);
    try {
      const r = await randomResource();
      if (isAlmanacOriginal(r.link)) {
        // In Surprise Me, route original resources internally.
        setBrowseFilters({
          ...EMPTY_FILTERS,
          q: r.title || r.link,
        });
        setBrowseKey((k) => k + 1);
        setTab("browse");
        setDiscovering(false);
      } else {
        window.open(r.link, "_blank", "noopener,noreferrer");
      }
      markVisited(r.id).catch(() => {});
    } catch {
      // Silent — a failed roll just means "try again".
    } finally {
      setRolling(false);
    }
  };

  const leaveDiscover = (filters?: Filters) => {
    try {
      localStorage.setItem(DISCOVERED_KEY, "1");
    } catch {
      // fine — they'll just see it again next visit
    }
    if (filters) {
      setBrowseFilters(filters);
      setBrowseKey((k) => k + 1); // force BrowsePage to re-seed its filter state
    }
    setTab("browse");
    setDiscovering(false);
  };

  const handleSelectFilter = (filters: Partial<Filters>) => {
    setBrowseFilters({
      ...EMPTY_FILTERS,
      ...filters,
    });
    setBrowseKey((k) => k + 1);
    setTab("browse");
    setDiscovering(false);
  };

  if (authed === null) return <div className="loading">Loading…</div>;
  if (authed === false) return <LoginGate onAuthed={() => setAuthed(true)} />;
  if (discovering)
    return <DiscoverPage onDone={(f) => leaveDiscover(f)} onSkip={() => leaveDiscover()} />;

  /** A real link, so "open in a new tab" works; a plain click stays in the app. */
  const navLink = (target: Tab, label: string) => (
    <a
      href={target === "browse" ? "./" : `?tab=${target}`}
      aria-current={tab === target ? "page" : undefined}
      onClick={(e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
        e.preventDefault();
        setTab(target);
      }}
    >
      {label}
    </a>
  );

  const count = libraryTotal ? `${libraryTotal.toLocaleString("en-US")} ` : "";

  return (
    <div className="app-shell almanac-shell">
      <header className="app-header">
        <a
          className="brand-lockup"
          href="./"
          onClick={(e) => {
            e.preventDefault();
            setTab("browse");
          }}
          aria-label="Almanac home"
        >
          almanac<span className="brand-period">.</span>
        </a>
        <nav className="app-nav studio-nav" aria-label="Main">
          {navLink("browse", "Browse")}
          {navLink("studio", "Lesson Studio")}
          {!readOnly && navLink("capture", "Capture")}
          {navLink("stats", "Stats")}
          <button type="button" onClick={() => setDiscovering(true)}>
            Guided
          </button>
          <button type="button" onClick={handleSurpriseMe} disabled={rolling}>
            Surprise me
          </button>
        </nav>
        <div className="display-toggles" role="group" aria-label="Display options">
          <button
            type="button"
            aria-pressed={display.contrast}
            title="High contrast theme"
            className={`toggle-contrast${display.contrast ? " active" : ""}`}
            onClick={() => setDisplay((d) => ({ ...d, contrast: !d.contrast }))}
          >
            Contrast
          </button>
          <button
            type="button"
            aria-pressed={display.dyslexiaFont}
            title="Dyslexia-friendly font"
            className={`toggle-dyslexia${display.dyslexiaFont ? " active" : ""}`}
            onClick={() => setDisplay((d) => ({ ...d, dyslexiaFont: !d.dyslexiaFont }))}
          >
            Dyslexia font
          </button>
        </div>
      </header>
      {tab === "browse" && (
        <section className="welcome-hero">
          <h1>Search {count}lessons, activities and courses.</h1>
          <p>Filter by subject, grade and UDL principle.</p>
        </section>
      )}
      {tab === "browse" && (
        <BrowsePage
          key={browseKey}
          initialFilters={browseFilters}
          onAdapt={handleAdapt}
          onFiltersChange={setBrowseFilters}
        />
      )}
      {tab === "studio" && (
        <LessonStudioPage
          initialResource={studioResource}
          onClearInitialResource={() => setStudioResource(null)}
        />
      )}
      {tab === "capture" && !readOnly && <CapturePage />}
      {tab === "stats" && <StatsPage onSelectFilter={handleSelectFilter} />}
    </div>
  );
}
