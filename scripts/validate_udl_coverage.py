#!/usr/bin/env python3
"""Automated UDL Scoring Script: Validate Representation, Action, and Engagement tag coverage.

Queries resource records from the SQLite database and validates Universal Design for
Learning (UDL) tag coverage across:
  - Representation (representation)
  - Action & Expression (action_expression)
  - Engagement (engagement)

Usage:
  python scripts/validate_udl_coverage.py [--db PATH] [--min-coverage PCT] [--json]

Options:
  --db PATH               Path to the SQLite database file (default: auto-detected)
  --min-coverage PCT      Minimum coverage percentage required per principle (default: 25.0)
  --require-all-tagged    Fail if any active resource lacks a UDL tag
  --max-untagged N        Fail if untagged resources exceed N
  --include-dead          Include resources flagged with link_status='dead'
  --limit-flags N         Number of flagged untagged resources to list (default: 10)
  --show-all-untagged     Show all untagged resources in detail
  --json                  Output verification results in JSON format
  -q, --quiet             Suppress verbose output, show only table and status
"""

import argparse
import json
import os
import pathlib
import sqlite3
import sys
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

# Canonical UDL principles in Almanac
UDL_PRINCIPLES: Dict[str, str] = {
    "representation": "Representation",
    "action_expression": "Action & Expression",
    "engagement": "Engagement",
}

DEFAULT_MIN_COVERAGE: float = 25.0
DEFAULT_FLAG_LIMIT: int = 10


def find_database(custom_path: Optional[str] = None) -> pathlib.Path:
    """Resolve the SQLite database path across root, backend, and environment."""
    if custom_path:
        p = pathlib.Path(custom_path).resolve()
        if p.exists() and p.is_file():
            return p
        raise FileNotFoundError(f"Specified database file not found: {custom_path}")

    # Check DATABASE_URL environment variable
    env_url = os.environ.get("DATABASE_URL", "")
    if env_url.startswith("sqlite:///"):
        raw_path = env_url.split("sqlite:///", 1)[1]
        p = pathlib.Path(raw_path).resolve()
        if p.exists() and p.is_file():
            return p

    # Standard candidate locations relative to current working directory and script directory
    script_dir = pathlib.Path(__file__).resolve().parent
    repo_root = script_dir.parent if script_dir.name in ("scripts", "backend") else script_dir

    candidates = [
        pathlib.Path.cwd() / "backend" / "data" / "almanac.db",
        pathlib.Path.cwd() / "data" / "almanac.db",
        pathlib.Path.cwd() / "backend" / "seed" / "almanac-seed.db",
        pathlib.Path.cwd() / "seed" / "almanac-seed.db",
        repo_root / "backend" / "data" / "almanac.db",
        repo_root / "data" / "almanac.db",
        repo_root / "backend" / "seed" / "almanac-seed.db",
        repo_root / "seed" / "almanac-seed.db",
    ]

    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.resolve()

    raise FileNotFoundError(
        "No Almanac SQLite database found. Checked standard paths:\n  "
        + "\n  ".join(str(c) for c in candidates)
        + "\nRun `python scripts/build_seed_db.py` or specify `--db <path>`."
    )


def validate_coverage(
    db_path: pathlib.Path,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    require_all_tagged: bool = False,
    max_untagged: Optional[int] = None,
    include_dead: bool = False,
) -> Dict[str, Any]:
    """Query the SQLite database and validate UDL coverage metrics."""
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        # Check if required tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row["name"] for row in cursor.fetchall()}
        required_tables = {"resources", "udl_principles", "resource_udl"}
        missing_tables = required_tables - tables
        if missing_tables:
            raise RuntimeError(f"Database is missing required tables: {missing_tables}")

        # Total rows in resources table
        cursor.execute("SELECT COUNT(*) AS cnt FROM resources")
        total_rows = cursor.fetchone()["cnt"]

        # Active filter condition
        active_where = "1=1" if include_dead else "r.link_status != 'dead'"

        # Count active rows
        cursor.execute(f"SELECT COUNT(*) AS cnt FROM resources r WHERE {active_where}")
        active_rows = cursor.fetchone()["cnt"]

        # Link status distribution
        cursor.execute(
            "SELECT link_status, COUNT(*) AS cnt FROM resources GROUP BY link_status"
        )
        status_counts = {row["link_status"]: row["cnt"] for row in cursor.fetchall()}

        # Per-principle tagged count and format breakdowns
        per_principle: Dict[str, Dict[str, Any]] = {}
        for key, display_name in UDL_PRINCIPLES.items():
            query = f"""
                SELECT COUNT(DISTINCT r.id) AS cnt
                FROM resource_udl ru
                JOIN udl_principles u ON ru.udl_principle_id = u.id
                JOIN resources r ON ru.resource_id = r.id
                WHERE {active_where} AND u.name = ?
            """
            cursor.execute(query, (key,))
            count = cursor.fetchone()["cnt"]
            pct = (count / active_rows * 100.0) if active_rows > 0 else 0.0
            meets_standard = count > 0 and pct >= min_coverage

            # Top resource types for this principle
            type_query = f"""
                SELECT COALESCE(r.resource_type, 'unspecified') AS rtype, COUNT(DISTINCT r.id) AS cnt
                FROM resource_udl ru
                JOIN udl_principles u ON ru.udl_principle_id = u.id
                JOIN resources r ON ru.resource_id = r.id
                WHERE {active_where} AND u.name = ?
                GROUP BY rtype
                ORDER BY cnt DESC
            """
            cursor.execute(type_query, (key,))
            formats = {row["rtype"]: row["cnt"] for row in cursor.fetchall()}

            per_principle[key] = {
                "key": key,
                "name": display_name,
                "count": count,
                "coverage_pct": round(pct, 2),
                "meets_standard": meets_standard,
                "formats": formats,
            }

        # Check for any unknown principles in the database
        cursor.execute(
            """
            SELECT u.name, COUNT(DISTINCT ru.resource_id) AS cnt
            FROM resource_udl ru
            JOIN udl_principles u ON ru.udl_principle_id = u.id
            GROUP BY u.name
            """
        )
        unknown_principles: Dict[str, int] = {}
        for row in cursor.fetchall():
            if row["name"] not in UDL_PRINCIPLES:
                unknown_principles[row["name"]] = row["cnt"]

        # Active resources tagged with at least one principle
        cursor.execute(
            f"""
            SELECT COUNT(DISTINCT ru.resource_id) AS cnt
            FROM resource_udl ru
            JOIN resources r ON ru.resource_id = r.id
            WHERE {active_where}
            """
        )
        total_tagged = cursor.fetchone()["cnt"]
        total_untagged = active_rows - total_tagged
        untagged_pct = (total_untagged / active_rows * 100.0) if active_rows > 0 else 0.0
        tagged_pct = (total_tagged / active_rows * 100.0) if active_rows > 0 else 0.0

        # Query all untagged resources
        cursor.execute(
            f"""
            SELECT r.id, r.link, r.title, r.subject, r.grade_band, r.resource_type, r.scope
            FROM resources r
            LEFT JOIN resource_udl ru ON r.id = ru.resource_id
            WHERE {active_where} AND ru.resource_id IS NULL
            ORDER BY r.id
            """
        )
        untagged_rows = [
            {
                "id": row["id"],
                "link": row["link"],
                "title": row["title"] or "(no title)",
                "subject": row["subject"],
                "grade_band": row["grade_band"] or "unspecified",
                "resource_type": row["resource_type"] or "unspecified",
                "scope": row["scope"] or "lesson",
            }
            for row in cursor.fetchall()
        ]

        # Breakdowns of untagged resources
        untagged_by_type = dict(Counter(r["resource_type"] for r in untagged_rows).most_common())
        untagged_by_subject = dict(Counter(r["subject"] for r in untagged_rows).most_common())

        # Determine standard checks and violations
        violations: List[str] = []
        for key, info in per_principle.items():
            if info["count"] == 0:
                violations.append(f"Zero active resources tagged for principle: {info['name']} ({key})")
            elif info["coverage_pct"] < min_coverage:
                violations.append(
                    f"{info['name']} coverage is {info['coverage_pct']:.1f}%, which is below the required {min_coverage:.1f}% standard"
                )

        if unknown_principles:
            violations.append(f"Unknown UDL principles found in database: {unknown_principles}")

        if require_all_tagged and total_untagged > 0:
            violations.append(
                f"{total_untagged} active resources are missing UDL tags (--require-all-tagged is active)"
            )

        if max_untagged is not None and total_untagged > max_untagged:
            violations.append(
                f"{total_untagged} untagged resources exceeds maximum allowed threshold of {max_untagged}"
            )

        standards_met = len(violations) == 0

        return {
            "db_path": str(db_path),
            "total_rows": total_rows,
            "active_rows": active_rows,
            "status_counts": status_counts,
            "total_tagged": total_tagged,
            "tagged_pct": round(tagged_pct, 2),
            "total_untagged": total_untagged,
            "untagged_pct": round(untagged_pct, 2),
            "min_coverage_standard": min_coverage,
            "per_principle": per_principle,
            "unknown_principles": unknown_principles,
            "untagged_resources": untagged_rows,
            "untagged_by_type": untagged_by_type,
            "untagged_by_subject": untagged_by_subject,
            "violations": violations,
            "standards_met": standards_met,
        }
    finally:
        conn.close()


def format_summary_table(results: Dict[str, Any]) -> str:
    """Format coverage results into a structured summary table."""
    min_req = results["min_coverage_standard"]
    lines = [
        "=" * 88,
        "                    UNIVERSAL DESIGN FOR LEARNING (UDL) COVERAGE                    ",
        "=" * 88,
        f" Database: {results['db_path']}",
        f" Scanned Active Rows: {results['active_rows']} (Total in DB: {results['total_rows']})",
        f" Tagged Resources:   {results['total_tagged']:>5} ({results['tagged_pct']:5.1f}%)",
        f" Untagged Resources: {results['total_untagged']:>5} ({results['untagged_pct']:5.1f}%)",
        "-" * 88,
        f" {'Principle':<22} | {'Tag Key':<18} | {'Tagged':>7} | {'Coverage':>8} | {'Standard':>9} | {'Status':<6}",
        "-" * 88,
    ]

    for p in results["per_principle"].values():
        status = "PASS" if p["meets_standard"] else "FAIL"
        lines.append(
            f" {p['name']:<22} | {p['key']:<18} | {p['count']:>7} | {p['coverage_pct']:>7.1f}% | {'>=' + str(min_req) + '%':>9} | {status:<6}"
        )

    lines.append("-" * 88)

    # Top formats breakdown
    lines.append(" Principle Format Breakdown (Top 3 Formats):")
    for p in results["per_principle"].values():
        top_fmts = [f"{fmt} ({cnt})" for fmt, cnt in list(p["formats"].items())[:3]]
        fmt_str = ", ".join(top_fmts) if top_fmts else "none"
        lines.append(f"   {p['name']:<21}: {fmt_str}")

    lines.append("=" * 88)
    return "\n".join(lines)


def format_flagged_section(
    results: Dict[str, Any], limit: int = DEFAULT_FLAG_LIMIT, show_all: bool = False
) -> str:
    """Format flagged resources missing required tags."""
    untagged = results["untagged_resources"]
    if not untagged:
        return "\n[OK] No untagged resources found. All active resources carry UDL principles."

    lines = [
        "",
        f"[!] FLAGGED RESOURCES MISSING UDL TAGS: {len(untagged)} resources ({results['untagged_pct']:.1f}% of active library)",
        "-" * 88,
    ]

    # Breakdown by format
    if results["untagged_by_type"]:
        by_type_str = ", ".join(f"{t}: {c}" for t, c in list(results["untagged_by_type"].items())[:5])
        lines.append(f" Top untagged formats: {by_type_str}")

    # Breakdown by subject
    if results["untagged_by_subject"]:
        by_sub_str = ", ".join(f"{s}: {c}" for s, c in list(results["untagged_by_subject"].items())[:5])
        lines.append(f" Top untagged subjects: {by_sub_str}")

    lines.append("-" * 88)

    display_count = len(untagged) if show_all else min(limit, len(untagged))
    lines.append(f" Flagged items sample ({display_count} of {len(untagged)}):")

    for item in untagged[:display_count]:
        title = item["title"][:50] + ("..." if len(item["title"]) > 50 else "")
        lines.append(
            f"   - [ID {item['id']:>4}] {item['resource_type']:<15} | {item['subject']:<14} | {title}"
        )
        lines.append(f"              Link: {item['link']}")

    if len(untagged) > display_count:
        remaining = len(untagged) - display_count
        lines.append(f"   ... and {remaining} more flagged resources.")
        lines.append("   (Use --show-all-untagged or --json to inspect the full list)")

    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Automated UDL scoring script to validate Representation, Action, and Engagement tag coverage."
    )
    parser.add_argument(
        "--db",
        type=str,
        default=None,
        help="Path to the SQLite database file (default: auto-detected)",
    )
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=DEFAULT_MIN_COVERAGE,
        help=f"Minimum required coverage percentage per principle (default: {DEFAULT_MIN_COVERAGE}%%)",
    )
    parser.add_argument(
        "--require-all-tagged",
        action="store_true",
        help="Fail if any active resource lacks UDL principles",
    )
    parser.add_argument(
        "--max-untagged",
        type=int,
        default=None,
        help="Maximum allowed untagged resources threshold",
    )
    parser.add_argument(
        "--include-dead",
        action="store_true",
        help="Include resources flagged as link_status='dead'",
    )
    parser.add_argument(
        "--limit-flags",
        type=int,
        default=DEFAULT_FLAG_LIMIT,
        help=f"Number of flagged untagged items to display (default: {DEFAULT_FLAG_LIMIT})",
    )
    parser.add_argument(
        "--show-all-untagged",
        action="store_true",
        help="Show all flagged untagged resources without truncation",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit full report as JSON to stdout",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Minimal output (table and final result only)",
    )

    args = parser.parse_args(argv)

    try:
        db_path = find_database(args.db)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    try:
        results = validate_coverage(
            db_path=db_path,
            min_coverage=args.min_coverage,
            require_all_tagged=args.require_all_tagged,
            max_untagged=args.max_untagged,
            include_dead=args.include_dead,
        )
    except Exception as e:
        print(f"ERROR during UDL coverage validation: {e}", file=sys.stderr)
        return 1

    if args.json:
        # JSON output mode for programmatic consumption
        print(json.dumps(results, indent=2))
        return 0 if results["standards_met"] else 1

    # Formatted table summary
    print(format_summary_table(results))

    # Flagged untagged resources
    if not args.quiet:
        print(format_flagged_section(results, limit=args.limit_flags, show_all=args.show_all_untagged))

    # Final verdict
    print("\n" + "=" * 88)
    if results["standards_met"]:
        print(" [PASS] Universal Design for Learning (UDL) coverage standards met.")
        print("=" * 88)
        return 0
    else:
        print(" [FAIL] UDL coverage standards not met:")
        for v in results["violations"]:
            print(f"   * {v}")
        print("=" * 88)
        return 1


if __name__ == "__main__":
    sys.exit(main())
