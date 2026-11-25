#!/usr/bin/env python3
"""Normalize resource tag strings in offline JSON fixtures to lowercase kebab-case.

Scans offline JSON resource fixtures in backend/data/ (or specified files/dirs),
transforms every tag string to lowercase kebab-case (e.g., 'K-12 Math' -> 'k-12-math',
'Science Experiments' -> 'science-experiments'), deduplicates tags per entry, and
sorts tags alphabetically.

Ensures valid JSON syntax, 2-space indentation with trailing newline, and zero schema changes.

Usage:
  python backend/scripts/normalize_tags.py
  python backend/scripts/normalize_tags.py --check
  python backend/scripts/normalize_tags.py path/to/fixture.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any


def to_kebab_case(tag: str) -> str:
    """Normalize a single tag string to lowercase kebab-case.

    Rules:
    - Strips leading/trailing whitespace.
    - Inserts hyphen between lowercase letter and uppercase letter (camelCase/PascalCase).
    - Inserts hyphen between acronym and uppercase followed by lowercase (e.g. HTMLParser -> html-parser).
    - Replaces all non-alphanumeric characters (spaces, punctuation, symbols, slashes, underscores) with hyphens.
    - Strips leading/trailing hyphens.
    - Converts all characters to lowercase.

    Examples:
    - 'K-12 Math' -> 'k-12-math'
    - 'Science Experiments' -> 'science-experiments'
    - 'Hands-On' -> 'hands-on'
    - 'reading comprehension' -> 'reading-comprehension'
    - 'STEM/STEAM' -> 'stem-steam'
    - 'science_experiments' -> 'science-experiments'
    - 'ScienceExperiments' -> 'science-experiments'
    - '3D-Printing' -> '3d-printing'
    """
    if not isinstance(tag, str):
        return ""
    s = tag.strip()
    if not s:
        return ""

    # Split lowercase to uppercase transitions: e.g. "ScienceExperiments" -> "Science-Experiments"
    s = re.sub(r"([a-z])([A-Z])", r"\1-\2", s)
    # Split consecutive uppercase followed by uppercase+lowercase: e.g. "HTMLParser" -> "HTML-Parser"
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", s)
    # Replace any sequence of non-alphanumeric characters with a single hyphen
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s)
    # Strip leading and trailing hyphens, then lowercase
    return s.strip("-").lower()


def normalize_tags(tags: list[str]) -> list[str]:
    """Normalize, deduplicate, and sort a list of tags.

    Each tag is transformed to lowercase kebab-case. Empty or whitespace tags
    are removed. Duplicate tags (case-insensitive) are collapsed.
    The resulting unique tags are sorted alphabetically.
    """
    if not isinstance(tags, list):
        return []
    seen: set[str] = set()
    result: list[str] = []
    for t in tags:
        if not isinstance(t, str):
            continue
        norm = to_kebab_case(t)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(norm)
    result.sort()
    return result


def normalize_resource_entry(entry: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Normalize tags in a single resource entry dict.

    Returns (entry, changed) where changed is True if tags were modified.
    Preserves all other schema keys and values unmodified.
    """
    if not isinstance(entry, dict):
        return entry, False

    if "tags" in entry and isinstance(entry["tags"], list):
        orig_tags = entry["tags"]
        new_tags = normalize_tags(orig_tags)
        changed = (orig_tags != new_tags)
        if changed:
            entry["tags"] = new_tags
        return entry, changed
    return entry, False


def normalize_fixture_data(data: Any) -> tuple[Any, bool, int]:
    """Normalize tags in fixture data structure.

    Supports:
    1. List of resource dicts: [ {...}, {...} ]
    2. Dict with 'resources' key: {"resources": [ {...}, ... ]}
    3. Single resource dict: { "id": 1, "tags": [...] }

    Returns (data, was_changed, num_entries_modified).
    """
    changed = False
    modified_count = 0

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                _, item_changed = normalize_resource_entry(item)
                if item_changed:
                    changed = True
                    modified_count += 1
    elif isinstance(data, dict):
        if "resources" in data and isinstance(data["resources"], list):
            for item in data["resources"]:
                if isinstance(item, dict):
                    _, item_changed = normalize_resource_entry(item)
                    if item_changed:
                        changed = True
                        modified_count += 1
        elif "tags" in data and isinstance(data["tags"], list):
            _, item_changed = normalize_resource_entry(data)
            if item_changed:
                changed = True
                modified_count += 1

    return data, changed, modified_count


def normalize_fixture_file(
    file_path: Path | str,
    in_place: bool = True,
) -> tuple[bool, int, int]:
    """Normalize a single JSON resource fixture file.

    Returns (file_changed, total_entries, modified_entries).
    """
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Fixture file not found: {path}")

    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON syntax in '{path}': {exc}") from exc

    total_entries = 0
    if isinstance(data, list):
        total_entries = len(data)
    elif isinstance(data, dict):
        if "resources" in data and isinstance(data["resources"], list):
            total_entries = len(data["resources"])
        elif "tags" in data:
            total_entries = 1

    normalized_data, changed, mod_count = normalize_fixture_data(data)

    if changed and in_place:
        new_text = json.dumps(normalized_data, indent=2, ensure_ascii=False) + "\n"
        path.write_text(new_text, encoding="utf-8")

    return changed, total_entries, mod_count


def find_default_data_dir() -> Path:
    """Locate the backend/data directory relative to this script or current working directory."""
    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir.parent / "data",          # backend/scripts/../data -> backend/data
        Path.cwd() / "backend" / "data",     # <repo_root>/backend/data
        Path.cwd() / "data",                 # <backend>/data
    ]
    for c in candidates:
        if c.is_dir():
            return c
    return script_dir.parent / "data"


def scan_and_normalize_fixtures(
    data_dir: Path | str | None = None,
    in_place: bool = True,
) -> dict[str, Any]:
    """Scan all JSON resource fixtures in data_dir, normalizing tags.

    Returns summary dictionary with statistics and details per file.
    """
    target_dir = Path(data_dir).resolve() if data_dir else find_default_data_dir()
    if not target_dir.exists():
        return {
            "target_dir": str(target_dir),
            "files_scanned": 0,
            "files_modified": 0,
            "entries_scanned": 0,
            "entries_modified": 0,
            "results": [],
        }

    json_files = sorted(target_dir.glob("*.json"))
    fixtures_subdir = target_dir / "fixtures"
    if fixtures_subdir.is_dir():
        for jf in sorted(fixtures_subdir.glob("*.json")):
            if jf not in json_files:
                json_files.append(jf)

    summary: dict[str, Any] = {
        "target_dir": str(target_dir),
        "files_scanned": len(json_files),
        "files_modified": 0,
        "entries_scanned": 0,
        "entries_modified": 0,
        "results": [],
    }

    for jf in json_files:
        changed, total_entries, mod_count = normalize_fixture_file(jf, in_place=in_place)
        if changed:
            summary["files_modified"] += 1
        summary["entries_scanned"] += total_entries
        summary["entries_modified"] += mod_count
        summary["results"].append({
            "file": str(jf),
            "changed": changed,
            "total_entries": total_entries,
            "modified_entries": mod_count,
        })

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Normalize resource tags in offline JSON fixtures to lowercase kebab-case."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Optional specific JSON fixture files to normalize. If omitted, scans backend/data/.",
    )
    parser.add_argument(
        "--dir",
        "-d",
        dest="target_dir",
        default=None,
        help="Custom directory containing JSON fixtures to scan (defaults to backend/data).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check only; do not write files. Exit code 1 if unnormalized tags found, 0 if all clean.",
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Quiet output; only print errors or final result.",
    )

    args = parser.parse_args(argv)
    in_place = not args.check

    if args.files:
        files = [Path(f) for f in args.files]
        any_changed = False
        for f in files:
            try:
                changed, total, mod = normalize_fixture_file(f, in_place=in_place)
            except Exception as exc:
                print(f"Error processing '{f}': {exc}", file=sys.stderr)
                return 2
            if changed:
                any_changed = True
            if not args.quiet:
                status = "MODIFIED" if in_place and changed else ("NEEDS_NORMALIZATION" if changed else "CLEAN")
                print(f"[{status}] {f.name}: {mod}/{total} entries modified")
        if args.check and any_changed:
            return 1
        return 0

    summary = scan_and_normalize_fixtures(data_dir=args.target_dir, in_place=in_place)
    if not args.quiet:
        print(f"Scanned {summary['files_scanned']} JSON file(s) in {summary['target_dir']}")
        print(f"Files modified: {summary['files_modified']}, Entries modified: {summary['entries_modified']}/{summary['entries_scanned']}")
        for res in summary["results"]:
            status = "MODIFIED" if in_place and res["changed"] else ("NEEDS_NORMALIZATION" if res["changed"] else "CLEAN")
            print(f"  [{status}] {Path(res['file']).name} ({res['modified_entries']}/{res['total_entries']} entries)")

    if args.check and summary["files_modified"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
