import { UDL_LABELS, UDL_PRINCIPLES, UdlCoverage } from "../api/client";

const BLURB: Record<string, string> = {
  engagement: "The why: hooks, choice, relevance",
  representation: "The what: video, text, visuals, audio",
  action_expression: "The how: build, write, perform, show",
};

/**
 * A checklist for the current theme search: which UDL principles the matching
 * resources support, and how many. A dash is a gap the teacher still needs to
 * fill. Choosing a row filters results to that principle.
 */
export default function UdlCoverageStrip({
  coverage,
  active,
  onPick,
}: {
  coverage: UdlCoverage;
  active: string;
  onPick: (principle: string) => void;
}) {
  const types = Object.entries(coverage.by_type);
  return (
    <section className="udl-coverage" aria-label="UDL coverage">
      <h2 className="udl-coverage-title">UDL coverage</h2>
      <ul className="udl-coverage-cells">
        {UDL_PRINCIPLES.map((p) => {
          const n = coverage[p];
          return (
            <li key={p}>
              <button
                type="button"
                className={`udl-coverage-cell${active === p ? " active" : ""}${n === 0 ? " empty" : ""}`}
                aria-pressed={active === p}
                onClick={() => onPick(active === p ? "" : p)}
                title={BLURB[p]}
              >
                <span className="udl-mark" aria-hidden="true">
                  {n > 0 ? "✓" : "–"}
                </span>
                <span className="udl-coverage-name">{UDL_LABELS[p]}</span>
                <span className="udl-coverage-count">{n}</span>
              </button>
            </li>
          );
        })}
      </ul>
      {types.length > 0 && (
        <p className="udl-coverage-types">
          Formats: {types.map(([type, n]) => `${type} ${n}`).join(", ")}
        </p>
      )}
    </section>
  );
}
