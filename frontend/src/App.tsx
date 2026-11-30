import { useEffect, useState } from "react";

import { ApiError, Resource, fetchAuthStatus, isAlmanacOriginal, markVisited, randomResource, searchResources } from "./api/client";
import { EMPTY_FILTERS, Filters } from "./api/filters";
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

type Tab = "browse" | "studio" | "capture" | "stats";
const DISCOVERED_KEY = "almanac.discovered";

function seenDiscover(): boolean {
  try {
    return localStorage.getItem(DISCOVERED_KEY) === "1";
  } catch {
    return false;
  }
}

export default function App() {
  const [tab, setTab] = useState<Tab>("browse");
  const [authed, setAuthed] = useState<boolean | null>(null); // null = still checking
  const [readOnly, setReadOnly] = useState(false); // public build: hide every write control
  const [discovering, setDiscovering] = useState(!seenDiscover());
  const [browseFilters, setBrowseFilters] = useState<Filters>(EMPTY_FILTERS);
  const [browseKey, setBrowseKey] = useState(0);
  const [display, setDisplay] = useState<DisplaySettings>(loadDisplaySettings);
  const [studioResource, setStudioResource] = useState<Resource | null>(null);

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

  if (authed === null) return <div style={{ padding: "2rem" }}>Loading…</div>;
  if (authed === false) return <LoginGate onAuthed={() => setAuthed(true)} />;
  if (discovering)
    return <DiscoverPage onDone={(f) => leaveDiscover(f)} onSkip={() => leaveDiscover()} />;

  return (
    <div className="app-shell almanac-shell">
      <header className="app-header">
        <a className="brand-lockup" href="#" onClick={(e) => { e.preventDefault(); setTab("browse"); }} aria-label="Almanac home">
          <span className="brand-mark" aria-hidden="true">A</span>
          <span className="brand-name">almanac<span className="brand-period">.</span><small>TEACHING LIBRARY</small></span>
        </a>
        <div className="header-note"><span className="status-dot" /> A growing library for thoughtful teaching</div>
        <div className="display-toggles" role="group" aria-label="Display options">
          <button
            type="button"
            aria-pressed={display.contrast}
            className={`toggle-contrast${display.contrast ? " active" : ""}`}
            onClick={() => setDisplay((d) => ({ ...d, contrast: !d.contrast }))}
            aria-label="Toggle high contrast theme"
            title="Toggle high contrast theme"
          >
            High contrast
          </button>
          <button
            type="button"
            aria-pressed={display.dyslexiaFont}
            className={`toggle-dyslexia${display.dyslexiaFont ? " active" : ""}`}
            onClick={() => setDisplay((d) => ({ ...d, dyslexiaFont: !d.dyslexiaFont }))}
            aria-label="Toggle dyslexia-friendly font"
            title="Toggle dyslexia-friendly font"
          >
            Dyslexia-friendly font
          </button>
        </div>
      </header>
      <section className="welcome-hero">
        <div className="hero-copy">
          <p className="eyebrow">PLAN WITH MORE POSSIBILITY</p>
          <h1>Good teaching starts<br />with <em>good options.</em></h1>
          <p className="tagline">Find lessons, activities, and courses that meet learners where they are — and bring every UDL principle into view.</p>
        </div>
        <div className="hero-art" aria-hidden="true"><span className="orbit orbit-one"/><span className="orbit orbit-two"/><span className="orbit-core">✳</span><span className="orbit-label orbit-label-one">ENGAGE</span><span className="orbit-label orbit-label-two">EXPLORE</span><span className="orbit-label orbit-label-three">EXPRESS</span></div>
      </section>
      <nav className="app-nav studio-nav">
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setTab("browse");
          }}
          style={{ opacity: tab === "browse" ? 1 : 0.5 }}
        >
          Browse
        </a>
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setTab("studio");
          }}
          style={{ opacity: tab === "studio" ? 1 : 0.5 }}
          title="Adapt a lesson with UDL moves"
        >
          Lesson Studio
        </a>
        {!readOnly && (
          <a
            href="#"
            onClick={(e) => {
              e.preventDefault();
              setTab("capture");
            }}
            style={{ opacity: tab === "capture" ? 1 : 0.5 }}
          >
            Capture
          </a>
        )}
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setTab("stats");
          }}
          style={{ opacity: tab === "stats" ? 1 : 0.5 }}
          title="Where the library itself is thin"
        >
          📊 Stats
        </a>
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setDiscovering(true);
          }}
          title="Answer a few questions to narrow things down"
        >
          ✨ Guided
        </a>
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            if (!rolling) handleSurpriseMe();
          }}
          className="nav-push"
          style={{ opacity: rolling ? 0.5 : 1 }}
          title="Open a random resource from the whole library"
        >
          🎲 Surprise me
        </a>
      </nav>
      {tab === "browse" && (
        <BrowsePage
          key={browseKey}
          initialFilters={browseFilters}
          onAdapt={handleAdapt}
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
