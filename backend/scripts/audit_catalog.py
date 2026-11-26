#!/usr/bin/env python3
"""Offline catalog integrity audit script for the Almanac resource library.

Scans the resources JSON dataset (default: backend/seed/almanac-seed.json),
detects duplicate resource titles and URLs (both exact and canonicalized),
flags missing descriptions or empty tags, evaluates completeness of core
and optional metadata fields, and outputs a formatted summary report to stdout.

Runs 100% offline without any network calls or external API dependencies.

Usage:
  python backend/scripts/audit_catalog.py
  python backend/scripts/audit_catalog.py path/to/dataset.json
  python backend/scripts/audit_catalog.py --seed path/to/dataset.json
  python backend/scripts/audit_catalog.py --json
  python backend/scripts/audit_catalog.py --verbose
  python backend/scripts/audit_catalog.py --strict
"""

from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

# Default ports for standard schemes
_DEFAULT_PORTS = {"http": "80", "https": "443"}

# Core and optional metadata fields audited for completeness
CORE_FIELDS: List[str] = [
    "title",
    "link",
    "description",
    "tags",
    "subject",
]

ADDITIONAL_FIELDS: List[str] = [
    "grade_band",
    "resource_type",
    "cost",
    "scope",
    "publisher",
    "license",
    "udl_principles",
]


def canonical_link(raw: str) -> str:
    """Canonicalize URLs for dedup purposes without network calls.

    Normalizes http -> https, removes www. prefix, lowercases hostname,
    strips trailing slashes, drops fragments, preserves query strings.
    Non-web schemes (e.g. almanac-original://) are preserved intact.
    """
    raw = (raw or "").strip()
    if not raw:
        return raw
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


def normalize_title(title: Optional[str]) -> str:
    """Normalize a resource title for case-insensitive duplicate comparison."""
    if not title or not isinstance(title, str):
        return ""
    # Strip whitespace, collapse multi-spaces, lowercase
    return re.sub(r"\s+", " ", title.strip().lower())


def is_empty_value(val: Any) -> bool:
    """Determine whether a metadata value is missing or empty."""
    if val is None:
        return True
    if isinstance(val, str):
        return not val.strip()
    if isinstance(val, (list, tuple, set, dict)):
        if len(val) == 0:
            return True
        # If it's a list of strings (e.g. tags), check if all items are empty strings
        if all(isinstance(x, str) and not x.strip() for x in val):
            return True
        return False
    return False


def find_seed_dataset(custom_path: Optional[str] = None) -> Path:
    """Resolve the JSON dataset path across standard repo locations."""
    if custom_path:
        p = Path(custom_path).resolve()
        if p.exists() and p.is_file():
            return p
        raise FileNotFoundError(f"Specified dataset file not found: {custom_path}")

    # Check environment variable
    env_path = os.environ.get("SEED_JSON") or os.environ.get("ALMANAC_SEED_JSON")
    if env_path:
        p = Path(env_path).resolve()
        if p.exists() and p.is_file():
            return p

    # Standard candidate locations relative to cwd and script file
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent if script_dir.name == "scripts" else script_dir

    candidates = [
        Path.cwd() / "backend" / "seed" / "almanac-seed.json",
        Path.cwd() / "seed" / "almanac-seed.json",
        repo_root / "seed" / "almanac-seed.json",
        repo_root.parent / "backend" / "seed" / "almanac-seed.json",
    ]

    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.resolve()

    raise FileNotFoundError(
        "No Almanac seed dataset found. Checked standard paths:\n  "
        + "\n  ".join(str(c) for c in candidates)
        + "\nSpecify dataset via positional argument or --seed <path>."
    )


def audit_catalog_data(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Audit resource catalog records for duplicates and metadata completeness.

    Performs completely offline analysis:
    - Detects exact URL duplicates and canonical URL duplicates
    - Detects duplicate titles (case-insensitive and exact)
    - Flags missing descriptions or empty tags
    - Audits core and additional metadata fields
    """
    total_records = len(records)

    exact_urls: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    canonical_urls: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    titles: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)

    audited_fields = CORE_FIELDS + ADDITIONAL_FIELDS
    empty_field_records: Dict[str, List[int]] = {field: [] for field in audited_fields}

    for idx, r in enumerate(records):
        if not isinstance(r, dict):
            continue

        raw_link = r.get("link")
        title = r.get("title")

        # Track URLs
        if isinstance(raw_link, str) and raw_link.strip():
            clean_link = raw_link.strip()
            item_ref = {"index": idx, "title": title, "link": clean_link}
            exact_urls[clean_link].append(item_ref)
            canon = canonical_link(clean_link)
            canonical_urls[canon].append(item_ref)

        # Track Titles
        norm_t = normalize_title(title)
        if norm_t:
            item_ref = {"index": idx, "title": title, "link": raw_link}
            titles[norm_t].append(item_ref)

        # Check empty fields
        for field in audited_fields:
            val = r.get(field)
            if is_empty_value(val):
                empty_field_records[field].append(idx)

    # Filter duplicate clusters (>1 occurrences)
    exact_url_dupes = {k: v for k, v in exact_urls.items() if len(v) > 1}
    canon_url_dupes = {k: v for k, v in canonical_urls.items() if len(v) > 1}
    title_dupes = {k: v for k, v in titles.items() if len(v) > 1}

    # Prepare field statistics
    empty_fields_stat: Dict[str, Dict[str, Any]] = {}
    for field in audited_fields:
        count = len(empty_field_records[field])
        pct = (count / total_records * 100.0) if total_records > 0 else 0.0
        empty_fields_stat[field] = {
            "count": count,
            "percentage": round(pct, 2),
            "flagged_indices": empty_field_records[field],
        }

    return {
        "total_records": total_records,
        "duplicates": {
            "exact_urls": {
                "count": len(exact_url_dupes),
                "affected_records": sum(len(v) for v in exact_url_dupes.values()),
                "groups": exact_url_dupes,
            },
            "canonical_urls": {
                "count": len(canon_url_dupes),
                "affected_records": sum(len(v) for v in canon_url_dupes.values()),
                "groups": canon_url_dupes,
            },
            "titles": {
                "count": len(title_dupes),
                "affected_records": sum(len(v) for v in title_dupes.values()),
                "groups": title_dupes,
            },
        },
        "empty_fields": empty_fields_stat,
        "summary": {
            "total_duplicate_urls_exact": len(exact_url_dupes),
            "total_duplicate_urls_canonical": len(canon_url_dupes),
            "total_duplicate_titles": len(title_dupes),
            "total_missing_descriptions": empty_fields_stat["description"]["count"],
            "total_empty_tags": empty_fields_stat["tags"]["count"],
            "total_missing_titles": empty_fields_stat["title"]["count"],
            "total_missing_links": empty_fields_stat["link"]["count"],
            "total_missing_subjects": empty_fields_stat["subject"]["count"],
        },
    }


def format_audit_report(
    results: Dict[str, Any],
    dataset_path: Optional[Path] = None,
    verbose: bool = False,
) -> str:
    """Format the audit findings into a human-readable text report."""
    total = results["total_records"]
    dupes = results["duplicates"]
    empty = results["empty_fields"]
    summary = results["summary"]

    lines: List[str] = [
        "=" * 80,
        "ALMANAC CATALOG INTEGRITY AUDIT REPORT",
        "=" * 80,
        f"Dataset:                  {dataset_path or 'In-memory data'}",
        f"Total Resources Scanned:  {total:,}",
        "",
        "-" * 80,
        "1. DUPLICATE DETECTION",
        "-" * 80,
        f"Exact Duplicate URLs:         {dupes['exact_urls']['count']:,} duplicate URL(s) "
        f"(affecting {dupes['exact_urls']['affected_records']:,} records)",
        f"Canonical Duplicate URLs:     {dupes['canonical_urls']['count']:,} duplicate URL(s) "
        f"(affecting {dupes['canonical_urls']['affected_records']:,} records)",
        f"Duplicate Resource Titles:    {dupes['titles']['count']:,} duplicate title(s) "
        f"(affecting {dupes['titles']['affected_records']:,} records)",
        "",
        "-" * 80,
        "2. CORE METADATA COMPLETENESS",
        "-" * 80,
    ]

    for field in CORE_FIELDS:
        stat = empty[field]
        field_label = field.replace("_", " ").title()
        lines.append(
            f"Missing {field_label:21} {stat['count']:,} / {total:,} ({stat['percentage']:5.2f}%)"
        )

    lines.extend([
        "",
        "-" * 80,
        "3. ADDITIONAL METADATA COMPLETENESS",
        "-" * 80,
    ])

    for field in ADDITIONAL_FIELDS:
        stat = empty[field]
        field_label = field.replace("_", " ").title()
        lines.append(
            f"Missing {field_label:21} {stat['count']:,} / {total:,} ({stat['percentage']:5.2f}%)"
        )

    lines.extend([
        "",
        "-" * 80,
        "4. AUDIT SUMMARY",
        "-" * 80,
        f"Total Duplicate URLs (Exact):     {summary['total_duplicate_urls_exact']:,}",
        f"Total Duplicate URLs (Canonical): {summary['total_duplicate_urls_canonical']:,}",
        f"Total Duplicate Titles:           {summary['total_duplicate_titles']:,}",
        f"Total Missing Descriptions:       {summary['total_missing_descriptions']:,}",
        f"Total Empty Tags:                 {summary['total_empty_tags']:,}",
    ])

    # Status assessment
    has_critical = (
        summary["total_duplicate_urls_exact"] > 0
        or summary["total_missing_descriptions"] > 0
        or summary["total_empty_tags"] > 0
        or summary["total_missing_titles"] > 0
        or summary["total_missing_links"] > 0
        or summary["total_missing_subjects"] > 0
    )

    if has_critical:
        status_line = "FAIL - Critical integrity issues flagged (duplicates or missing core fields)"
    elif summary["total_duplicate_urls_canonical"] > 0 or summary["total_duplicate_titles"] > 0:
        status_line = "PASS WITH NOTICES - Catalog clean, with known title/canonical URL duplicates to review"
    else:
        status_line = "PASS - Catalog integrity verification succeeded with zero duplicates or missing core fields"

    lines.extend([
        f"Overall Integrity Status:         {status_line}",
        "=" * 80,
    ])

    # Verbose section
    if verbose:
        lines.append("")
        lines.append("DETAILED DUPLICATE LISTINGS:")
        lines.append("-" * 40)

        if dupes["canonical_urls"]["groups"]:
            lines.append("Canonical URL Duplicates:")
            for url, group in dupes["canonical_urls"]["groups"].items():
                lines.append(f"  * {url} ({len(group)} occurrences)")
                for item in group:
                    lines.append(f"      - [Row {item['index']}] {item['title']} -> {item['link']}")

        if dupes["titles"]["groups"]:
            lines.append("\nDuplicate Titles:")
            for title_norm, group in dupes["titles"]["groups"].items():
                orig_title = group[0]["title"]
                lines.append(f"  * \"{orig_title}\" ({len(group)} occurrences)")
                for item in group:
                    lines.append(f"      - [Row {item['index']}] {item['link']}")

        if summary["total_missing_descriptions"] > 0:
            lines.append("\nRecords with Missing Descriptions (Row Indices):")
            lines.append(f"  {empty['description']['flagged_indices']}")

        if summary["total_empty_tags"] > 0:
            lines.append("\nRecords with Empty Tags (Row Indices):")
            lines.append(f"  {empty['tags']['flagged_indices']}")

    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for offline catalog integrity audit."""
    parser = argparse.ArgumentParser(
        description="Offline catalog integrity audit for Almanac resources.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "dataset",
        nargs="?",
        default=None,
        help="Path to the JSON dataset file to audit (defaults to seed/almanac-seed.json).",
    )
    parser.add_argument(
        "--seed",
        dest="seed_path",
        default=None,
        help="Explicit path to seed JSON dataset file.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output audit findings in structured JSON format instead of human-readable report.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print detailed listings of duplicates and flagged item indices.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail with exit code 1 if any exact duplicate URLs, missing descriptions, empty tags, or missing core fields exist.",
    )

    args = parser.parse_args(argv)

    target_path_str = args.seed_path or args.dataset
    try:
        dataset_path = find_seed_dataset(target_path_str)
    except FileNotFoundError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2

    try:
        with open(dataset_path, "r", encoding="utf-8") as f:
            records = json.load(f)
    except Exception as err:
        print(f"ERROR: Failed to load JSON dataset from '{dataset_path}': {err}", file=sys.stderr)
        return 2

    if not isinstance(records, list):
        print(f"ERROR: Dataset must be a JSON array of resource objects, got {type(records).__name__}.", file=sys.stderr)
        return 2

    results = audit_catalog_data(records)

    if args.json:
        # Output clean JSON without circular references or non-serializable objects
        json_payload = {
            "dataset": str(dataset_path),
            "total_records": results["total_records"],
            "duplicates": {
                "exact_urls": {
                    "count": results["duplicates"]["exact_urls"]["count"],
                    "affected_records": results["duplicates"]["exact_urls"]["affected_records"],
                    "groups": results["duplicates"]["exact_urls"]["groups"],
                },
                "canonical_urls": {
                    "count": results["duplicates"]["canonical_urls"]["count"],
                    "affected_records": results["duplicates"]["canonical_urls"]["affected_records"],
                    "groups": results["duplicates"]["canonical_urls"]["groups"],
                },
                "titles": {
                    "count": results["duplicates"]["titles"]["count"],
                    "affected_records": results["duplicates"]["titles"]["affected_records"],
                    "groups": results["duplicates"]["titles"]["groups"],
                },
            },
            "empty_fields": results["empty_fields"],
            "summary": results["summary"],
        }
        print(json.dumps(json_payload, indent=2, ensure_ascii=False))
    else:
        report = format_audit_report(results, dataset_path=dataset_path, verbose=args.verbose)
        print(report)

    if args.strict:
        summary = results["summary"]
        if (
            summary["total_duplicate_urls_exact"] > 0
            or summary["total_missing_descriptions"] > 0
            or summary["total_empty_tags"] > 0
            or summary["total_missing_titles"] > 0
            or summary["total_missing_links"] > 0
            or summary["total_missing_subjects"] > 0
        ):
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
