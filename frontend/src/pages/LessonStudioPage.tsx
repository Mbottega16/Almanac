import { ChangeEvent, useEffect, useMemo, useRef, useState } from "react";

import {
  NameCount,
  Resource,
  UDL_LABELS,
  UDL_PRINCIPLES,
  UdlPrinciple,
  fetchGradeBands,
  fetchSubjects,
  isAlmanacOriginal,
  searchResources,
} from "../api/client";
import { UDL_OPTIONS } from "../udlOptions";
import "../styles/LessonStudioPage.css";

import {
  Companion,
  MyLesson,
  STORE_KEY,
  blankLesson,
  emptyByPrinciple,
  lessonFromResource,
  loadLessons,
  normalize,
  saveLessons,
  toMarkdown,
} from "../lessonStudio";

export { lessonFromResource, PrincipleCard };
export { toMarkdown };
export type { MyLesson, Companion };

function toText(l: MyLesson): string {
  return toMarkdown(l);
}

function getStandardCodes(l: MyLesson): string[] {
  if (l.standard_codes && l.standard_codes.length > 0) {
    return l.standard_codes;
  }
  if (l.standards && l.standards.trim()) {
    return l.standards.split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean);
  }
  return [];
}

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export default function LessonStudioPage({
  initialResource,
  onClearInitialResource,
}: {
  initialResource?: Resource | null;
  onClearInitialResource?: () => void;
} = {}) {
  const initialLessonRef = useRef<MyLesson | null>(
    initialResource ? lessonFromResource(initialResource) : null
  );

  const [lessons, setLessons] = useState<MyLesson[]>(() => {
    const stored = loadLessons();
    if (initialLessonRef.current) {
      return [initialLessonRef.current, ...stored];
    }
    return stored;
  });
  const [currentId, setCurrentId] = useState<string | null>(() => {
    if (initialLessonRef.current) {
      return initialLessonRef.current.id;
    }
    return loadLessons()[0]?.id ?? null;
  });

  const lastHandledResourceRef = useRef<Resource | null>(initialResource ?? null);

  useEffect(() => {
    if (!initialResource) return;
    if (lastHandledResourceRef.current === initialResource) {
      lastHandledResourceRef.current = null;
      onClearInitialResource?.();
      return;
    }
    const l = lessonFromResource(initialResource);
    setLessons((all) => [l, ...all]);
    setCurrentId(l.id);
    onClearInitialResource?.();
  }, [initialResource, onClearInitialResource]);

  const [message, setMessage] = useState("");
  const importRef = useRef<HTMLInputElement>(null);

  useEffect(() => saveLessons(lessons), [lessons]);

  const current = lessons.find((l) => l.id === currentId) ?? null;

  const update = (patch: Partial<MyLesson>) =>
    setLessons((all) =>
      all.map((l) => (l.id === currentId ? { ...l, ...patch, updated: new Date().toISOString() } : l))
    );

  const add = (l: MyLesson) => {
    setLessons((all) => [l, ...all]);
    setCurrentId(l.id);
  };

  const remove = () => {
    if (!current || !window.confirm(`Delete "${current.title || "Untitled lesson"}"?`)) return;
    const rest = lessons.filter((l) => l.id !== current.id);
    setLessons(rest);
    setCurrentId(rest[0]?.id ?? null);
  };

  const onImport = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      const incoming: MyLesson[] = (Array.isArray(data) ? data : [data]).map(normalize);
      const have = new Set(lessons.map((l) => l.id));
      const fresh = incoming.filter((l) => !have.has(l.id));
      setLessons((all) => [...fresh, ...all]);
      setMessage(`Imported ${fresh.length} lesson${fresh.length === 1 ? "" : "s"}.`);
    } catch {
      setMessage("That file is not a lesson export.");
    }
  };

  return (
    <div className="studio">
      <aside className="studio-side studio-drawer no-print">
        <button className="studio-primary" onClick={() => add(blankLesson())}>
          + New lesson
        </button>
        <Picker onPick={add} />
        <ul className="studio-list tab-switcher">
          {lessons.map((l) => (
            <li key={l.id}>
              <button className={l.id === currentId ? "active" : ""} onClick={() => setCurrentId(l.id)}>
                <strong>{l.title || "Untitled lesson"}</strong>
                <span>{[l.subject, l.grade_band].filter(Boolean).join(" · ") || "No subject yet"}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="studio-io">
          <button onClick={() => download("my-lessons.json", JSON.stringify(lessons, null, 2), "application/json")} disabled={!lessons.length}>
            Export all
          </button>
          <button onClick={() => importRef.current?.click()}>Import</button>
          <input ref={importRef} type="file" accept="application/json" hidden onChange={onImport} />
        </div>
        <p className="studio-note">
          Lessons are saved in this browser only. Use Export all to keep a copy or move them to another computer.
        </p>
        {message && <p className="studio-note" role="status">{message}</p>}
      </aside>

      <section className="studio-main">
        {!current ? (
          <div className="studio-empty">
            <h2>Adapt a lesson with UDL</h2>
            <p>
              Start from a lesson in the library, or write your own. Then pick the ways you will widen it for
              different learners. Each choice is saved as part of your lesson plan.
            </p>
          </div>
        ) : (
          <Editor key={current.id} lesson={current} onChange={update} onDelete={remove} />
        )}
      </section>
    </div>
  );
}

function Picker({ onPick }: { onPick: (l: MyLesson) => void }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState("");
  const [subjects, setSubjects] = useState<NameCount[]>([]);
  const [grades, setGrades] = useState<NameCount[]>([]);
  const [items, setItems] = useState<Resource[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open || subjects.length) return;
    fetchSubjects().then(setSubjects).catch(() => {});
    fetchGradeBands().then(setGrades).catch(() => {});
  }, [open, subjects.length]);

  useEffect(() => {
    if (!open) return;
    setBusy(true);
    const t = setTimeout(() => {
      searchResources({ q, subject, grade_band: grade, scope: "lesson", granularity: "specific", audience: "students", limit: 12 })
        .then((r) => setItems(r.items))
        .catch(() => setItems([]))
        .finally(() => setBusy(false));
    }, 250);
    return () => clearTimeout(t);
  }, [open, q, subject, grade]);

  const start = (r: Resource) => {
    const l = lessonFromResource(r);
    onPick(l);
    setOpen(false);
  };

  return (
    <div className="studio-picker">
      <button onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        {open ? "Close library" : "Start from a library lesson"}
      </button>
      {open && (
        <div className="studio-picker-body">
          <input placeholder="Search lessons" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search lessons" />
          <select value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Subject">
            <option value="">Any subject</option>
            {subjects.map((s) => (
              <option key={s.name} value={s.name}>{s.name}</option>
            ))}
          </select>
          <select value={grade} onChange={(e) => setGrade(e.target.value)} aria-label="Grade band">
            <option value="">Any grade</option>
            {grades.map((g) => (
              <option key={g.name} value={g.name}>{g.name}</option>
            ))}
          </select>
          {busy && <p className="studio-note">Searching…</p>}
          <ul>
            {items.map((r) => (
              <li key={r.id}>
                <button onClick={() => start(r)}>
                  <strong>{r.title || r.link}</strong>
                  <span>
                    {[r.subject, r.grade_band, r.duration_minutes ? `${r.duration_minutes} min` : ""].filter(Boolean).join(" · ")}
                  </span>
                </button>
              </li>
            ))}
            {!busy && !items.length && <li className="studio-note">No lessons match.</li>}
          </ul>
        </div>
      )}
    </div>
  );
}

function Editor({ lesson, onChange, onDelete }: { lesson: MyLesson; onChange: (p: Partial<MyLesson>) => void; onDelete: () => void }) {
  const [copied, setCopied] = useState(false);
  const covered = useMemo(() => UDL_PRINCIPLES.filter((p) => lesson.tweaks[p].length > 0), [lesson.tweaks]);

  const toggle = (p: UdlPrinciple, key: string) => {
    const has = lesson.tweaks[p].includes(key);
    onChange({ tweaks: { ...lesson.tweaks, [p]: has ? lesson.tweaks[p].filter((k) => k !== key) : [...lesson.tweaks[p], key] } });
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(toText(lesson));
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      download(`${lesson.title || "lesson"}.md`, toText(lesson), "text/markdown");
    }
  };

  return (
    <div className="studio-editor">
      <div className="studio-bar no-print">
        <div className="studio-cover" aria-label="UDL coverage">
          {UDL_PRINCIPLES.map((p) => (
            <span key={p} className={`udl-pill udl-${p}${covered.includes(p) ? "" : " absent"}`}>
              {UDL_LABELS[p]}
              {covered.includes(p) ? " ✓" : " —"}
            </span>
          ))}
        </div>
        <div className="studio-actions editor-toolbar no-print">
          <button onClick={copy}>{copied ? "Copied" : "Copy as text"}</button>
          <button onClick={() => download(`${lesson.title || "lesson"}.md`, toText(lesson), "text/markdown")}>Download .md</button>
          <button onClick={() => download(`${lesson.title || "lesson"}.json`, JSON.stringify(lesson, null, 2), "application/json")}>Export</button>
          <button
            type="button"
            className="studio-export-print no-print"
            onClick={() => window.print()}
            title="Print lesson plan or export to PDF"
          >
            Export to Print
          </button>
          <button className="danger" onClick={onDelete}>Delete</button>
        </div>
      </div>

      {/* Clean Document Header formatted for print in black text on white background */}
      <div className="studio-print-header lesson-header-section print-only">
        <h1 className="lesson-title">{lesson.title || "Untitled lesson"}</h1>
        <div className="lesson-meta-row lesson-facts">
          {lesson.subject && (
            <span className="lesson-subject">
              <strong>Subject:</strong> {lesson.subject}
            </span>
          )}
          {lesson.grade_band && (
            <span className="lesson-grade-band grade-band">
              <strong>Grade:</strong> {lesson.grade_band}
            </span>
          )}
          {lesson.minutes && (
            <span className="lesson-duration">
              <strong>Duration:</strong> {lesson.minutes} min
            </span>
          )}
        </div>
        {getStandardCodes(lesson).length > 0 && (
          <div className="materials standards lesson-standards">
            <strong>Standards:</strong>{" "}
            {getStandardCodes(lesson).map((code) => (
              <span key={code} className="standard-pill badge-pill">
                {code}
              </span>
            ))}
          </div>
        )}
        {lesson.goal && (
          <div className="lesson-goal">
            <strong>Goal:</strong> {lesson.goal}
          </div>
        )}
        {lesson.materials && (
          <div className="materials-list lesson-materials">
            <strong>Materials:</strong> {lesson.materials}
          </div>
        )}
        {lesson.baseLink && (
          <div className="lesson-source">
            Based on: {lesson.baseTitle || lesson.baseLink}
          </div>
        )}
      </div>

      <div className="studio-basics screen-only">
        <label className="wide lesson-title-field">
          Lesson title
          <input
            className="lesson-title-input"
            value={lesson.title}
            onChange={(e) => onChange({ title: e.target.value })}
            placeholder="e.g. Fractions on a number line"
          />
        </label>
        <label className="lesson-subject-field">
          Subject
          <input
            className="lesson-subject-input"
            value={lesson.subject}
            onChange={(e) => onChange({ subject: e.target.value })}
          />
        </label>
        <label className="lesson-grade-field">
          Grade
          <input
            className="lesson-grade-input"
            value={lesson.grade_band}
            onChange={(e) => onChange({ grade_band: e.target.value })}
            placeholder="e.g. 3-5"
          />
        </label>
        <label className="lesson-duration-field">
          Minutes
          <input
            className="lesson-duration-input"
            type="number"
            min={0}
            value={lesson.minutes ?? ""}
            onChange={(e) => onChange({ minutes: e.target.value === "" ? null : Math.max(0, Number(e.target.value)) })}
          />
        </label>
        {getStandardCodes(lesson).length > 0 && (
          <div className="wide lesson-standards materials standards">
            <strong>Standards:</strong>{" "}
            {getStandardCodes(lesson).map((code) => (
              <span key={code} className="standard-pill badge-pill">
                {code}
              </span>
            ))}
          </div>
        )}
        <label className="wide lesson-materials-field">
          Materials
          <input
            className="lesson-materials-input"
            value={lesson.materials ?? ""}
            onChange={(e) => onChange({ materials: e.target.value })}
            placeholder="e.g. Graph paper, colored markers, fraction strips"
          />
        </label>
        <label className="wide lesson-goal-field">
          Learning goal
          <textarea
            className="lesson-goal-input"
            rows={2}
            value={lesson.goal}
            onChange={(e) => onChange({ goal: e.target.value })}
            placeholder="Students will be able to…"
          />
        </label>
        {lesson.baseLink && (
          <p className="studio-base wide">
            Based on {isAlmanacOriginal(lesson.baseLink) ? (
              <strong>{lesson.baseTitle || lesson.baseLink}</strong>
            ) : (
              <a href={lesson.baseLink} target="_blank" rel="noreferrer">{lesson.baseTitle || lesson.baseLink}</a>
            )}. The lesson text stays at the source.
          </p>
        )}
      </div>

      <div className="lesson-timeline timeline-section studio-timeline">
        <h2 className="timeline-header print-only">Lesson Timeline & UDL Plan</h2>
        {UDL_PRINCIPLES.map((p) => (
          <PrincipleCard key={p} principle={p} lesson={lesson} onToggle={(k) => toggle(p, k)} onChange={onChange} />
        ))}
      </div>
    </div>
  );
}

function PrincipleCard({
  principle,
  lesson,
  onToggle,
  onChange,
}: {
  principle: UdlPrinciple;
  lesson: MyLesson;
  onToggle: (key: string) => void;
  onChange: (p: Partial<MyLesson>) => void;
}) {
  const [query, setQuery] = useState(lesson.title || "");
  const userEditedRef = useRef(false);
  const [found, setFound] = useState<Resource[] | null>(null);
  const [busy, setBusy] = useState(false);
  const mine = lesson.companions.filter((c) => c.principle === principle);

  useEffect(() => {
    if (!userEditedRef.current) {
      setQuery(lesson.title || "");
    }
  }, [lesson.title]);

  const find = async () => {
    setBusy(true);
    try {
      const r = await searchResources({
        q: query.trim() || lesson.title,
        subject: lesson.subject || undefined,
        grade_band: lesson.grade_band || undefined,
        udl: principle,
        audience: "students",
        granularity: "specific",
        limit: 6,
      });
      const taken = new Set(lesson.companions.map((c) => c.id));
      setFound(r.items.filter((i) => !taken.has(i.id) && i.link !== lesson.baseLink));
    } catch {
      setFound([]);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let active = true;
    setBusy(true);
    const t = setTimeout(() => {
      searchResources({
        q: query.trim() || lesson.title,
        subject: lesson.subject || undefined,
        grade_band: lesson.grade_band || undefined,
        udl: principle,
        audience: "students",
        granularity: "specific",
        limit: 6,
      })
        .then((r) => {
          if (!active) return;
          const taken = new Set(lesson.companions.map((c) => c.id));
          setFound(r.items.filter((i) => !taken.has(i.id) && i.link !== lesson.baseLink));
        })
        .catch(() => {
          if (active) setFound([]);
        })
        .finally(() => {
          if (active) setBusy(false);
        });
    }, 250);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [query, lesson.title, lesson.subject, lesson.grade_band, principle, lesson.baseLink]);

  const attach = (r: Resource) => {
    onChange({ companions: [...lesson.companions, { id: r.id, title: r.title || r.link, link: r.link, principle }] });
    setFound((f) => (f ? f.filter((x) => x.id !== r.id) : f));
  };

  return (
    <section className={`studio-card studio-${principle} step-card`}>
      <div className="studio-card-header">
        <h3>{UDL_LABELS[principle]}</h3>
        <span className="step-card-badge print-only">UDL Principle</span>
        <div className="studio-card-search">
          <input
            type="text"
            className="studio-query-input"
            value={query}
            onChange={(e) => {
              userEditedRef.current = true;
              setQuery(e.target.value);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                find();
              }
            }}
            placeholder={`Search ${UDL_LABELS[principle]} resources…`}
            aria-label={`Search ${UDL_LABELS[principle]} resources`}
          />
          {query ? (
            <button
              type="button"
              className="studio-query-clear"
              onClick={() => {
                userEditedRef.current = true;
                setQuery("");
              }}
              aria-label="Clear search"
              title="Clear search"
            >
              ✕
            </button>
          ) : null}
        </div>
      </div>
      <ul className="studio-options screen-only">
        {UDL_OPTIONS[principle].map((o) => (
          <li key={o.key}>
            <label>
              <input type="checkbox" checked={lesson.tweaks[principle].includes(o.key)} onChange={() => onToggle(o.key)} />
              <span>
                <strong>{o.label}</strong>
                <small>{o.hint}</small>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="print-only">
        {lesson.tweaks[principle].length > 0 ? (
          <ul className="step-options-print studio-options-print">
            {UDL_OPTIONS[principle]
              .filter((o) => lesson.tweaks[principle].includes(o.key))
              .map((o) => (
                <li key={o.key}>
                  <strong>{o.label}</strong>
                  <small>{o.hint}</small>
                </li>
              ))}
          </ul>
        ) : (
          <p className="step-notes-print studio-notes-print">
            <em>No specific {UDL_LABELS[principle]} moves selected.</em>
          </p>
        )}
      </div>
      <label className="studio-notes screen-only">
        How I will do this
        <textarea
          rows={3}
          value={lesson.notes[principle]}
          onChange={(e) => onChange({ notes: { ...lesson.notes, [principle]: e.target.value } })}
          placeholder="Your own notes for this class"
        />
      </label>
      {lesson.notes[principle]?.trim() ? (
        <div className="step-notes-print studio-notes-print print-only">
          <strong>How I will do this ({UDL_LABELS[principle]}):</strong>
          <p>{lesson.notes[principle]}</p>
        </div>
      ) : null}
      {mine.length > 0 && (
        <>
          <ul className="studio-companions screen-only">
            {mine.map((c) => (
              <li key={c.id}>
                {isAlmanacOriginal(c.link) ? (
                  <span className="studio-companion-title">{c.title} <span className="almanac-original-badge">Almanac Original</span></span>
                ) : (
                  <a href={c.link} target="_blank" rel="noreferrer">{c.title}</a>
                )}
                <button onClick={() => onChange({ companions: lesson.companions.filter((x) => x.id !== c.id) })} aria-label={`Remove ${c.title}`}>✕</button>
              </li>
            ))}
          </ul>
          <div className="step-companions-print studio-companions-print print-only">
            <h4>Companion Resources:</h4>
            <ul>
              {mine.map((c) => (
                <li key={c.id}>
                  <span className="step-companion-link">{c.title}</span>
                  <span className="step-companion-url">({c.link})</span>
                  {isAlmanacOriginal(c.link) && (
                    <span className="step-original-tag">Almanac Original</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
      <button className="studio-find no-print" onClick={find} disabled={busy}>
        {busy ? "Searching…" : `Find ${UDL_LABELS[principle]} resources`}
      </button>
      {found && (
        <ul className="studio-found no-print">
          {found.length === 0 && <li className="studio-note">Nothing new found for this lesson.</li>}
          {found.map((r) => (
            <li key={r.id}>
              {isAlmanacOriginal(r.link) ? (
                <span className="studio-companion-title">
                  {r.title || r.link} <span className="almanac-original-badge">Almanac Original</span>
                </span>
              ) : (
                <a href={r.link} target="_blank" rel="noreferrer">
                  {r.title || r.link}
                </a>
              )}
              <span>{[r.subject, r.grade_band, r.resource_type].filter(Boolean).join(" · ")}</span>
              <button onClick={() => attach(r)}>Add</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
