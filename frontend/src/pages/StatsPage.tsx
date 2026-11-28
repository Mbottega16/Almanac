import { useEffect, useState } from "react";

import { LibraryStats, UDL_LABELS, UDL_PRINCIPLES, UdlPrinciple, fetchLibraryStats } from "../api/client";
import type { Filters } from "../api/filters";
import { GRADE_BANDS } from "../subjectGroups";

export interface StatsPageProps {
  onSelectFilter?: (filters: Partial<Filters>) => void;
  initialStats?: LibraryStats;
}

export default function StatsPage({ onSelectFilter, initialStats }: StatsPageProps = {}) {
  const [stats, setStats] = useState<LibraryStats | null>(initialStats ?? null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!initialStats) {
      fetchLibraryStats().then(setStats).catch(() => setError(true));
    }
  }, [initialStats]);

  if (error) return <p style={{ color: "crimson" }}>Couldn't load stats.</p>;
  if (!stats) return <p>Loading…</p>;

  const subjects = stats.by_subject.map((s) => s.name);
  const cell = (subj: string, p: string) => stats.subject_udl[subj]?.[p] ?? 0;
  const max = Math.max(1, ...subjects.flatMap((s) => UDL_PRINCIPLES.map((p) => cell(s, p))));

  const gradeBands: string[] = Array.from(
    new Set([
      ...GRADE_BANDS,
      ...(stats.by_grade_band?.map((g) => g.name) ?? []),
    ])
  );

  const gradeMatrix = stats.subject_grade_band || stats.subject_by_grade_band || {};
  const gradeCell = (subj: string, band: string) => gradeMatrix[subj]?.[band] ?? 0;
  const maxGrade = Math.max(
    1,
    ...subjects.flatMap((s) => gradeBands.map((g) => gradeCell(s, g)))
  );

  const thinGradeBands =
    stats.thin_grade_band_cells ||
    stats.thinnest_grade_bands ||
    subjects
      .flatMap((s) => gradeBands.map((g) => ({ subject: s, grade_band: g, count: gradeCell(s, g) })))
      .sort((a, b) => a.count - b.count)
      .slice(0, 8);

  return (
    <div className="stats-page">
      <h2>Library map — {stats.total} resources</h2>
      <p className="stats-sub">
        The per-search UDL strip tells you if a theme is covered. This tells you where the
        library itself is thin, so the next capture pass targets a real gap.
      </p>

      <h3>Subject × UDL principle</h3>
      <div className="stats-matrix" style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Subject</th>
              {UDL_PRINCIPLES.map((p) => (
                <th key={p}>{UDL_LABELS[p as UdlPrinciple]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {subjects.map((s) => (
              <tr key={s}>
                <td>{s}</td>
                {UDL_PRINCIPLES.map((p) => {
                  const n = cell(s, p);
                  return (
                    <td
                      key={p}
                      className="stats-cell"
                      style={{ background: `rgba(70,130,180,${(n / max) * 0.75})` }}
                      title={`${n} ${s} resources support ${UDL_LABELS[p as UdlPrinciple]}`}
                    >
                      <button
                        type="button"
                        className="stats-cell-btn"
                        onClick={() => onSelectFilter?.({ subject: s, udl: p })}
                        title={`${n} ${s} resources support ${UDL_LABELS[p as UdlPrinciple]}`}
                        aria-label={`${s}, ${UDL_LABELS[p as UdlPrinciple]}: ${n} resources`}
                      >
                        {n}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3>Thinnest cells — fill these first</h3>
      <ul className="stats-thin">
        {stats.thin_cells.map((c, i) => (
          <li key={i}>
            <button
              type="button"
              className="stats-thin-btn"
              onClick={() => onSelectFilter?.({ subject: c.subject, udl: c.principle })}
              title={`Browse ${c.subject} resources supporting ${UDL_LABELS[c.principle as UdlPrinciple] ?? c.principle}`}
            >
              <strong>{c.subject}</strong> · {UDL_LABELS[c.principle as UdlPrinciple] ?? c.principle}
              <span className="stats-thin-count"> — {c.count}</span>
            </button>
          </li>
        ))}
      </ul>

      <h3>Subject × Grade band</h3>
      <div className="stats-matrix stats-matrix-grade" style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Subject</th>
              {gradeBands.map((g) => (
                <th key={g}>{g}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {subjects.map((s) => (
              <tr key={s}>
                <td>{s}</td>
                {gradeBands.map((g) => {
                  const n = gradeCell(s, g);
                  return (
                    <td
                      key={g}
                      className="stats-cell"
                      style={{ background: `rgba(70,130,180,${(n / maxGrade) * 0.75})` }}
                      title={`${n} ${s} resources for ${g}`}
                    >
                      <button
                        type="button"
                        className="stats-cell-btn"
                        onClick={() => onSelectFilter?.({ subject: s, grade_band: g })}
                        title={`${n} ${s} resources for ${g}`}
                        aria-label={`${s}, ${g}: ${n} resources`}
                      >
                        {n}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3>Thinnest grade bands — fill these first</h3>
      <ul className="stats-thin stats-thin-grade">
        {thinGradeBands.map((c, i) => (
          <li key={i}>
            <button
              type="button"
              className="stats-thin-btn"
              onClick={() => onSelectFilter?.({ subject: c.subject, grade_band: c.grade_band })}
              title={`Browse ${c.subject} resources for ${c.grade_band}`}
            >
              <strong>{c.subject}</strong> · {c.grade_band}
              <span className="stats-thin-count"> — {c.count}</span>
            </button>
          </li>
        ))}
      </ul>

      <div className="stats-breakdowns">
        <div>
          <h3>By subject</h3>
          <ul>
            {stats.by_subject.map((s) => (
              <li key={s.name}>
                {s.name} <span>{s.count}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>By cost</h3>
          <ul>
            {stats.by_cost.map((s) => (
              <li key={s.name}>
                {s.name} <span>{s.count}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>By scope</h3>
          <ul>
            {stats.by_scope.map((s) => (
              <li key={s.name}>
                {s.name} <span>{s.count}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>Link health</h3>
          <ul>
            {stats.by_link_status.map((s) => (
              <li key={s.name}>
                {s.name} <span>{s.count}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>By grade band</h3>
          <ul>
            {(stats.by_grade_band || []).map((s) => (
              <li key={s.name}>
                {s.name} <span>{s.count}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
