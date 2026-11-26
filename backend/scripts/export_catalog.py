#!/usr/bin/env python3
"""Export catalog resources from local SQLite/FTS5 store to sanitized JSON.

Reads catalog resources from the local SQLite/FTS5 database and exports them
to a sanitized, formatted JSON file with fields:
  - id: integer or string identifier
  - title: sanitized string
  - url: canonicalized/sanitized URL
  - subject: sanitized subject name
  - grade_level: educational grade level or grade band
  - resource_type: format or type of educational resource

Supports:
  - Auto-detection of SQLite databases across standard repository paths
  - Full catalog export or FTS5 search query filtering via --query
  - Filtering by subject, grade level, and resource type
  - Sanitization of HTML entities, whitespace, and URL canonicalization
  - Formatted JSON output with configurable indentation (default 2 spaces)
  - Stdout output or destination file output

Usage:
  python backend/scripts/export_catalog.py
  python backend/scripts/export_catalog.py -o catalog-export.json
  python backend/scripts/export_catalog.py --db backend/seed/almanac-seed.db -o export.json
  python backend/scripts/export_catalog.py --query "fractions" -o fractions.json
  python backend/scripts/export_catalog.py --subject "Math" --grade-level "3-5"
  python backend/scripts/export_catalog.py --stdout
"""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

# Default ports for standard schemes
_DEFAULT_PORTS = {"http": "80", "https": "443"}


def canonical_link(raw: str) -> str:
    """Canonicalize URLs for dedup and export consistency without network calls.

    Normalizes http -> https, removes www. prefix, lowercases hostname,
    strips trailing slashes, drops fragments, preserves query strings.
    Non-web schemes (e.g. almanac-original://) are preserved intact.
    """
    raw = (raw or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw

    parts = urlsplit(raw)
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


def find_database(custom_path: Optional[str] = None) -> Path:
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


def sanitize_id(raw_id: Any) -> int | str:
    """Sanitize resource identifier to int or non-empty string."""
    if raw_id is None:
        raise ValueError("Resource ID cannot be null/None")
    if isinstance(raw_id, bool):
        raise ValueError("Resource ID cannot be boolean")
    if isinstance(raw_id, (int, float)):
        return int(raw_id)
    if isinstance(raw_id, str):
        val = raw_id.strip()
        if not val:
            raise ValueError("Resource ID cannot be empty or whitespace")
        if val.isdigit():
            return int(val)
        return val
    return str(raw_id).strip()


def sanitize_title(raw_title: Any) -> str:
    """Sanitize title: unescape HTML entities, collapse excessive whitespace, strip."""
    if raw_title is None:
        return ""
    text = str(raw_title)
    text = html.unescape(text)
    # Collapse multiple whitespace characters into single space
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def sanitize_url(raw_url: Any) -> str:
    """Sanitize URL: strip whitespace, canonicalize web links, preserve originals."""
    if raw_url is None:
        return ""
    text = str(raw_url).strip()
    if not text:
        return ""
    if text.startswith("almanac-original://"):
        return text
    return canonical_link(text)


def sanitize_subject(raw_subject: Any) -> str:
    """Sanitize subject name: unescape HTML, collapse whitespace, strip."""
    if raw_subject is None:
        return ""
    text = str(raw_subject)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def sanitize_grade_level(raw_grade: Any) -> str:
    """Sanitize educational grade level / grade band."""
    if raw_grade is None:
        return "All"
    text = str(raw_grade).strip()
    if not text:
        return "All"
    text = re.sub(r"\s+", " ", text)
    return text


def sanitize_resource_type(raw_type: Any) -> str:
    """Sanitize resource type / format."""
    if raw_type is None:
        return ""
    text = str(raw_type).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def sanitize_record(raw: Dict[str, Any] | sqlite3.Row) -> Dict[str, Any]:
    """Sanitize a raw database row into the required 6-field catalog export schema."""
    d: Dict[str, Any] = dict(raw) if not isinstance(raw, dict) else raw

    # Resolve ID
    raw_id = d.get("id", d.get("rowid"))

    # Resolve URL
    raw_url = d.get("url", d.get("link", ""))

    # Resolve Title
    raw_title = d.get("title", "")

    # Resolve Subject
    raw_subject = d.get("subject", "")

    # Resolve Grade Level (supporting grade_level, grade_band, level)
    raw_grade = d.get("grade_level", d.get("grade_band", d.get("level")))

    # Resolve Resource Type (supporting resource_type, format, type)
    raw_type = d.get("resource_type", d.get("format", d.get("type", "")))

    return {
        "id": sanitize_id(raw_id),
        "title": sanitize_title(raw_title),
        "url": sanitize_url(raw_url),
        "subject": sanitize_subject(raw_subject),
        "grade_level": sanitize_grade_level(raw_grade),
        "resource_type": sanitize_resource_type(raw_type),
    }


def fetch_catalog_resources(
    db_path: Path | str,
    query: Optional[str] = None,
    subject: Optional[str] = None,
    grade_level: Optional[str] = None,
    resource_type: Optional[str] = None,
    limit: Optional[int] = None,
    include_dead: bool = True,
) -> List[Dict[str, Any]]:
    """Query catalog resources from local SQLite/FTS5 database and return sanitized records.

    Handles table discovery, column alias resolution, and optional FTS5 matching.
    """
    resolved_db = Path(db_path).resolve()
    if not resolved_db.exists():
        raise FileNotFoundError(f"SQLite database file not found: {resolved_db}")

    try:
        conn = sqlite3.connect(f"file:{resolved_db.as_posix()}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        conn = sqlite3.connect(str(resolved_db))

    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        # Inspect available tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")
        tables = {row["name"] for row in cursor.fetchall()}

        has_resources = "resources" in tables
        has_fts = "resources_fts" in tables

        if not has_resources and not has_fts:
            raise RuntimeError(
                f"Database '{resolved_db.name}' contains neither 'resources' nor 'resources_fts' table."
            )

        # Inspect resources table columns if present
        res_cols: set[str] = set()
        if has_resources:
            cursor.execute("PRAGMA table_info(resources)")
            res_cols = {row["name"] for row in cursor.fetchall()}

        id_col = "id" if "id" in res_cols else "rowid"
        url_col = "url" if "url" in res_cols else ("link" if "link" in res_cols else "NULL")
        title_col = "title" if "title" in res_cols else "NULL"
        subject_col = "subject" if "subject" in res_cols else "NULL"
        grade_col = (
            "grade_level"
            if "grade_level" in res_cols
            else ("grade_band" if "grade_band" in res_cols else ("level" if "level" in res_cols else "NULL"))
        )
        type_col = (
            "resource_type"
            if "resource_type" in res_cols
            else ("format" if "format" in res_cols else ("type" if "type" in res_cols else "NULL"))
        )

        params: List[Any] = []
        conditions: List[str] = []

        if not include_dead and "link_status" in res_cols:
            conditions.append("r.link_status != 'dead'")

        if subject:
            conditions.append("LOWER(r.subject) = LOWER(?)")
            params.append(subject.strip())

        if grade_level:
            conditions.append(f"(LOWER(r.{grade_col}) = LOWER(?) OR r.{grade_col} = 'All')")
            params.append(grade_level.strip())

        if resource_type:
            conditions.append(f"LOWER(r.{type_col}) = LOWER(?)")
            params.append(resource_type.strip())

        # If FTS query is supplied and resources_fts exists, execute FTS5 search
        if query and query.strip():
            clean_query = query.strip()
            # Clean special characters that break FTS5 syntax
            clean_query = re.sub(r"[^\w\s\-\.]", " ", clean_query).strip()

            if has_fts and has_resources:
                where_clause = " AND ".join(conditions) if conditions else "1=1"
                sql = (
                    f"SELECT r.{id_col} AS id, r.{url_col} AS url, r.{title_col} AS title, "
                    f"r.{subject_col} AS subject, r.{grade_col} AS grade_level, r.{type_col} AS resource_type "
                    f"FROM resources r "
                    f"JOIN resources_fts fts ON r.{id_col} = fts.rowid "
                    f"WHERE resources_fts MATCH ? AND {where_clause} "
                    f"ORDER BY r.{id_col} ASC"
                )
                query_params = [clean_query] + params
            elif has_fts:
                # Standalone FTS5 table
                sql = (
                    f"SELECT rowid AS id, '' AS url, title, subject, "
                    f"grade_band AS grade_level, resource_type "
                    f"FROM resources_fts WHERE resources_fts MATCH ? "
                    f"ORDER BY rowid ASC"
                )
                query_params = [clean_query]
            else:
                # Fallback to LIKE matching across title and subject
                conditions.append(f"(r.{title_col} LIKE ? OR r.{subject_col} LIKE ?)")
                params.extend([f"%{clean_query}%", f"%{clean_query}%"])
                where_clause = " AND ".join(conditions)
                sql = (
                    f"SELECT r.{id_col} AS id, r.{url_col} AS url, r.{title_col} AS title, "
                    f"r.{subject_col} AS subject, r.{grade_col} AS grade_level, r.{type_col} AS resource_type "
                    f"FROM resources r WHERE {where_clause} ORDER BY r.{id_col} ASC"
                )
                query_params = params
        else:
            # Standard query without FTS search term
            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            sql = (
                f"SELECT {id_col} AS id, {url_col} AS url, {title_col} AS title, "
                f"{subject_col} AS subject, {grade_col} AS grade_level, {type_col} AS resource_type "
                f"FROM resources r {where_clause} ORDER BY {id_col} ASC"
            )
            query_params = params

        if limit and limit > 0:
            sql += f" LIMIT {int(limit)}"

        cursor.execute(sql, query_params)
        raw_rows = cursor.fetchall()

        sanitized_records = [sanitize_record(row) for row in raw_rows]
        return sanitized_records

    finally:
        conn.close()


def export_catalog(
    db_path: Path | str,
    output_path: Optional[Path | str] = None,
    indent: int = 2,
    query: Optional[str] = None,
    subject: Optional[str] = None,
    grade_level: Optional[str] = None,
    resource_type: Optional[str] = None,
    limit: Optional[int] = None,
    include_dead: bool = True,
) -> Tuple[List[Dict[str, Any]], Optional[Path]]:
    """Export sanitized catalog records to a formatted JSON file or return them."""
    records = fetch_catalog_resources(
        db_path=db_path,
        query=query,
        subject=subject,
        grade_level=grade_level,
        resource_type=resource_type,
        limit=limit,
        include_dead=include_dead,
    )

    written_path: Optional[Path] = None
    if output_path:
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        json_text = json.dumps(records, indent=indent, ensure_ascii=False) + "\n"
        out_p.write_text(json_text, encoding="utf-8")
        written_path = out_p

    return records, written_path


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for exporting catalog resources to sanitized JSON."""
    parser = argparse.ArgumentParser(
        description="Export catalog resources from local SQLite/FTS5 store to formatted, sanitized JSON.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "output_file",
        nargs="?",
        default=None,
        help="Optional positional destination path for exported JSON file (e.g. catalog-export.json).",
    )
    parser.add_argument(
        "--db",
        "--database",
        dest="db_path",
        default=None,
        help="Path to SQLite database file. Defaults to auto-detection.",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="dest_path",
        default=None,
        help="Destination path for exported JSON file.",
    )
    parser.add_argument(
        "-q",
        "--query",
        "--search",
        dest="query",
        default=None,
        help="Search query to filter records via FTS5 store.",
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
        help="Filter records by educational grade level or band (e.g. '3-5', '6-8', 'All').",
    )
    parser.add_argument(
        "--resource-type",
        dest="resource_type",
        default=None,
        help="Filter records by resource type (e.g. 'lesson plan', 'activity', 'video').",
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
        "--indent",
        type=int,
        default=2,
        help="JSON indentation spaces for formatting.",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print JSON output directly to stdout instead of saving to a file.",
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
        target_output = "catalog-export.json"

    try:
        records, written_path = export_catalog(
            db_path=db_path,
            output_path=target_output if not args.stdout else None,
            indent=args.indent,
            query=args.query,
            subject=args.subject,
            grade_level=args.grade_level,
            resource_type=args.resource_type,
            limit=args.limit,
            include_dead=not args.exclude_dead,
        )
    except Exception as err:
        print(f"ERROR: Export failed: {err}", file=sys.stderr)
        return 1

    if args.stdout:
        print(json.dumps(records, indent=args.indent, ensure_ascii=False))
    elif written_path and args.verbose:
        print(
            f"Successfully exported {len(records):,} catalog resource(s) to '{written_path}'.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
