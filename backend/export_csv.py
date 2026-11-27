#!/usr/bin/env python3
"""Export catalog resources from SQLite database to standard CSV.

Queries the catalog SQLite database and exports resources to a standard CSV file
with headers:
    id,title,url,subject,grade_level,tags,created_at

Properly escapes multiline descriptions, embedded quotes, and comma-separated tags
using RFC 4180 compliant CSV formatting.

Usage:
    python backend/export_csv.py
    python backend/export_csv.py -o catalog-export.csv
    python backend/export_csv.py --db backend/seed/almanac-seed.db -o export.csv
    python backend/export_csv.py --subject "Math" --grade-level "3-5"
    python backend/export_csv.py --include-description -o full-export.csv
    python backend/export_csv.py --stdout
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlsplit, urlunsplit

# Default 7-column schema specified by the catalog export specification
DEFAULT_HEADERS: list[str] = [
    "id",
    "title",
    "url",
    "subject",
    "grade_level",
    "tags",
    "created_at",
]

# Standard default ports for canonical URL resolution
_DEFAULT_PORTS = {"http": "80", "https": "443"}


def canonical_url(raw: Any) -> str:
    """Canonicalize URLs for dedup and export consistency without network calls.

    Normalizes http -> https, removes www. prefix, lowercases hostname,
    strips trailing slashes, drops fragments, and preserves query strings.
    Non-web schemes (e.g. almanac-original://) are preserved intact.
    """
    if raw is None:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    if text.startswith("almanac-original://"):
        return text
    if "://" not in text:
        text = "https://" + text

    parts = urlsplit(text)
    scheme = parts.scheme.lower()
    if scheme == "http":
        scheme = "https"
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]

    netloc = host
    if parts.port and str(parts.port) != _DEFAULT_PORTS.get(scheme):
        netloc = f"{host}:{parts.port}"

    path = parts.path
    if path in ("", "/"):
        path = ""
    else:
        path = path.rstrip("/")

    return urlunsplit((scheme, netloc, path, parts.query, ""))


def sanitize_text(val: Any) -> str:
    """Sanitize text fields: unescape HTML entities, strip edge whitespace."""
    if val is None:
        return ""
    text = str(val)
    text = html.unescape(text)
    return text.strip()


def sanitize_multiline(val: Any) -> str:
    """Sanitize multiline text (e.g. description) preserving internal newlines."""
    if val is None:
        return ""
    text = str(val)
    text = html.unescape(text)
    # Strip leading/trailing outer whitespace while retaining internal newlines
    return text.strip()


def find_database(custom_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the SQLite database path across environment, arguments, and standard paths."""
    if custom_path:
        p = Path(custom_path).resolve()
        if p.exists() and p.is_file():
            return p
        raise FileNotFoundError(f"Specified database file not found: {custom_path}")

    # Check DATABASE_URL environment variable
    env_url = os.environ.get("DATABASE_URL", "")
    if env_url.startswith("sqlite:///"):
        raw_path = env_url.split("sqlite:///", 1)[1]
        p = Path(raw_path).resolve()
        if p.exists() and p.is_file():
            return p

    # Standard candidate locations relative to current working directory and script directory
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent if script_dir.name in ("scripts", "backend") else script_dir
    if repo_root.name == "backend":
        repo_root = repo_root.parent

    candidates = [
        Path.cwd() / "backend" / "data" / "almanac.db",
        Path.cwd() / "data" / "almanac.db",
        Path.cwd() / "backend" / "seed" / "almanac-seed.db",
        Path.cwd() / "seed" / "almanac-seed.db",
        script_dir / "data" / "almanac.db",
        script_dir / "seed" / "almanac-seed.db",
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


def fetch_resources(
    db_path: Union[Path, str, sqlite3.Connection],
    subject: Optional[str] = None,
    grade_level: Optional[str] = None,
    resource_type: Optional[str] = None,
    limit: Optional[int] = None,
    include_dead: bool = True,
) -> List[Dict[str, Any]]:
    """Query catalog resources and tags from the SQLite database.

    Supports database schema variations:
    - url vs link
    - grade_level vs grade_band vs level
    - tags from relation tables (resource_tags + tags) or inline tags column
    - description and created_at fields
    """
    should_close = False
    if isinstance(db_path, sqlite3.Connection):
        conn = db_path
    else:
        resolved_db = Path(db_path).resolve()
        if not resolved_db.exists():
            raise FileNotFoundError(f"SQLite database file not found: {resolved_db}")
        try:
            conn = sqlite3.connect(f"file:{resolved_db.as_posix()}?mode=ro", uri=True)
        except sqlite3.OperationalError:
            conn = sqlite3.connect(str(resolved_db))
        should_close = True

    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        # Check existing tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")
        tables = {row["name"] for row in cursor.fetchall()}

        if "resources" not in tables:
            raise RuntimeError(f"Database does not contain 'resources' table. Found: {tables}")

        # Inspect resources columns
        cursor.execute("PRAGMA table_info(resources)")
        res_cols = {row["name"] for row in cursor.fetchall()}

        id_col = "id" if "id" in res_cols else "rowid"
        url_col = "url" if "url" in res_cols else ("link" if "link" in res_cols else None)
        title_col = "title" if "title" in res_cols else None
        desc_col = "description" if "description" in res_cols else None
        subject_col = "subject" if "subject" in res_cols else None
        grade_col = (
            "grade_level"
            if "grade_level" in res_cols
            else ("grade_band" if "grade_band" in res_cols else ("level" if "level" in res_cols else None))
        )
        type_col = (
            "resource_type"
            if "resource_type" in res_cols
            else ("format" if "format" in res_cols else ("type" if "type" in res_cols else None))
        )
        tags_col = "tags" if "tags" in res_cols else None
        created_at_col = "created_at" if "created_at" in res_cols else None

        # Gather tags from relational join if tables exist
        tags_by_resource: Dict[Any, List[str]] = {}
        if "resource_tags" in tables and "tags" in tables:
            try:
                cursor.execute(
                    """
                    SELECT rt.resource_id, t.name
                    FROM resource_tags rt
                    JOIN tags t ON rt.tag_id = t.id
                    ORDER BY rt.resource_id ASC, t.name ASC
                    """
                )
                for r_id, t_name in cursor.fetchall():
                    if t_name and str(t_name).strip():
                        tags_by_resource.setdefault(r_id, []).append(str(t_name).strip())
            except sqlite3.Error:
                # If query fails, fall back to inline tags column
                pass

        # Build query filters
        conditions: List[str] = []
        params: List[Any] = []

        if not include_dead and "link_status" in res_cols:
            conditions.append("link_status != 'dead'")

        if subject and subject_col:
            conditions.append(f"LOWER({subject_col}) = LOWER(?)")
            params.append(subject.strip())

        if grade_level and grade_col:
            conditions.append(f"(LOWER({grade_col}) = LOWER(?) OR {grade_col} = 'All')")
            params.append(grade_level.strip())

        if resource_type and type_col:
            conditions.append(f"LOWER({type_col}) = LOWER(?)")
            params.append(resource_type.strip())

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM resources {where_clause} ORDER BY {id_col} ASC"
        if limit and limit > 0:
            sql += f" LIMIT {int(limit)}"

        cursor.execute(sql, params)
        rows = cursor.fetchall()

        records: List[Dict[str, Any]] = []
        for row in rows:
            rec_id = row[id_col]

            # Resolve URL
            raw_url = row[url_col] if url_col else ""
            clean_url = canonical_url(raw_url)

            # Resolve Title
            raw_title = row[title_col] if title_col else ""
            clean_title = sanitize_text(raw_title)

            # Resolve Subject
            raw_subject = row[subject_col] if subject_col else ""
            clean_subject = sanitize_text(raw_subject)

            # Resolve Grade Level
            raw_grade = row[grade_col] if grade_col else "All"
            clean_grade = sanitize_text(raw_grade) or "All"

            # Resolve Description
            raw_desc = row[desc_col] if desc_col else ""
            clean_desc = sanitize_multiline(raw_desc)

            # Resolve Tags
            if rec_id in tags_by_resource:
                clean_tags = ", ".join(tags_by_resource[rec_id])
            elif tags_col and row[tags_col] is not None:
                val = row[tags_col]
                if isinstance(val, (list, tuple)):
                    clean_tags = ", ".join(str(x).strip() for x in val if str(x).strip())
                elif isinstance(val, str):
                    val_str = val.strip()
                    if val_str.startswith("[") and val_str.endswith("]"):
                        try:
                            parsed = json.loads(val_str)
                            if isinstance(parsed, list):
                                clean_tags = ", ".join(str(x).strip() for x in parsed if str(x).strip())
                            else:
                                clean_tags = val_str
                        except Exception:
                            clean_tags = val_str
                    else:
                        clean_tags = val_str
                else:
                    clean_tags = str(val).strip()
            else:
                clean_tags = ""

            # Resolve Created At
            if created_at_col and row[created_at_col] is not None:
                clean_created = str(row[created_at_col]).strip()
            else:
                clean_created = ""

            records.append({
                "id": rec_id,
                "title": clean_title,
                "url": clean_url,
                "description": clean_desc,
                "subject": clean_subject,
                "grade_level": clean_grade,
                "tags": clean_tags,
                "created_at": clean_created,
            })

        return records

    finally:
        if should_close:
            conn.close()


def export_to_csv(
    db_path: Optional[Union[Path, str, sqlite3.Connection]] = None,
    output_path: Optional[Union[Path, str]] = None,
    headers: Optional[List[str]] = None,
    include_description: bool = False,
    subject: Optional[str] = None,
    grade_level: Optional[str] = None,
    resource_type: Optional[str] = None,
    limit: Optional[int] = None,
    include_dead: bool = True,
    as_string: bool = False,
) -> Tuple[int, Optional[Union[Path, str]]]:
    """Export catalog resources to a standard RFC 4180 CSV file or string.

    Properly handles multiline descriptions and comma-separated tags using
    standard CSV quotation and escaping.

    Returns:
        (record_count, destination_path_or_csv_string)
    """
    resolved_db: Union[Path, str, sqlite3.Connection]
    if isinstance(db_path, sqlite3.Connection):
        resolved_db = db_path
    else:
        resolved_db = find_database(db_path)

    records = fetch_resources(
        db_path=resolved_db,
        subject=subject,
        grade_level=grade_level,
        resource_type=resource_type,
        limit=limit,
        include_dead=include_dead,
    )

    # Determine headers
    if headers is not None:
        active_headers = list(headers)
        if include_description and "description" not in active_headers:
            active_headers.append("description")
    else:
        active_headers = list(DEFAULT_HEADERS)
        if include_description:
            # Place description right after url for readability
            url_idx = active_headers.index("url") if "url" in active_headers else 2
            active_headers.insert(url_idx + 1, "description")

    if as_string or output_path is None:
        buf = io.StringIO()
        writer = csv.DictWriter(
            buf,
            fieldnames=active_headers,
            extrasaction="ignore",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)
        return len(records), buf.getvalue()

    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=active_headers,
            extrasaction="ignore",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)

    return len(records), out_file


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for exporting catalog resources to CSV."""
    parser = argparse.ArgumentParser(
        description=(
            "Export catalog resources from SQLite database to standard CSV with headers: "
            "id,title,url,subject,grade_level,tags,created_at."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "output_file",
        nargs="?",
        default=None,
        help="Optional positional destination path for exported CSV file (e.g. catalog.csv).",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="dest_path",
        default=None,
        help="Destination path for exported CSV file.",
    )
    parser.add_argument(
        "--db",
        "--database",
        dest="db_path",
        default=None,
        help="Path to SQLite database file. Defaults to auto-detection.",
    )
    parser.add_argument(
        "--include-description",
        action="store_true",
        help="Include description column with multiline quoting in the exported CSV.",
    )
    parser.add_argument(
        "--subject",
        dest="subject",
        default=None,
        help="Filter records by subject (e.g. 'Math', 'Science').",
    )
    parser.add_argument(
        "--grade-level",
        "--grade",
        dest="grade_level",
        default=None,
        help="Filter records by grade level or band (e.g. '3-5', '6-8', 'All').",
    )
    parser.add_argument(
        "--resource-type",
        dest="resource_type",
        default=None,
        help="Filter records by resource type (e.g. 'lesson plan', 'activity').",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of records to export.",
    )
    parser.add_argument(
        "--exclude-dead",
        action="store_true",
        help="Exclude resources whose link_status is flagged as 'dead'.",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print CSV output directly to stdout instead of saving to a file.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print export progress and summary statistics to stderr.",
    )

    args = parser.parse_args(argv)

    # Resolve database
    try:
        db_path = find_database(args.db_path)
    except FileNotFoundError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2

    target_output = args.dest_path or args.output_file
    if not target_output and not args.stdout:
        target_output = "catalog-export.csv"

    try:
        count, written = export_to_csv(
            db_path=db_path,
            output_path=target_output if not args.stdout else None,
            include_description=args.include_description,
            subject=args.subject,
            grade_level=args.grade_level,
            resource_type=args.resource_type,
            limit=args.limit,
            include_dead=not args.exclude_dead,
            as_string=args.stdout,
        )
    except Exception as err:
        print(f"ERROR: Export failed: {err}", file=sys.stderr)
        return 1

    if args.stdout and isinstance(written, str):
        # Print directly to stdout without extra trailing newline
        sys.stdout.write(written)
    elif written and args.verbose:
        print(
            f"Successfully exported {count:,} catalog resource(s) to '{written}'.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
