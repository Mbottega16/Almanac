"""Unit tests for the catalog CSV export script (backend/export_csv.py).

Verifies that running export_csv:
- Exports resources to standard RFC 4180 CSV with the required headers:
  id,title,url,subject,grade_level,tags,created_at
- Preserves accurate row counts matching database fixtures and filters
- Properly escapes comma-separated tags, titles with commas, and quotes
- Properly escapes multiline descriptions without breaking CSV row boundaries
- Supports CLI arguments (--db, -o, --stdout, --include-description, --subject, --limit)
- Accurately processes live seed databases and diverse table schemas
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
import sqlite3
import sys
from typing import Any, Dict, List

import pytest

# Ensure backend root and repo root are on sys.path
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
_REPO_ROOT = _BACKEND_DIR.parent

for p in (str(_BACKEND_DIR), str(_REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from export_csv import (
        DEFAULT_HEADERS,
        canonical_url,
        export_to_csv,
        fetch_resources,
        find_database,
        main,
        sanitize_multiline,
        sanitize_text,
    )
except ImportError:
    from backend.export_csv import (
        DEFAULT_HEADERS,
        canonical_url,
        export_to_csv,
        fetch_resources,
        find_database,
        main,
        sanitize_multiline,
        sanitize_text,
    )


# ==============================================================================
# Helper fixture: Relational sample database (matching Almanac production schema)
# ==============================================================================


@pytest.fixture
def sample_fixture_db(tmp_path: Path) -> Path:
    """Create a sample SQLite database with resources, tags, and resource_tags."""
    db_file = tmp_path / "sample_almanac.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            link TEXT UNIQUE NOT NULL,
            title TEXT,
            description TEXT,
            subject TEXT NOT NULL,
            grade_band TEXT,
            resource_type TEXT,
            link_status TEXT DEFAULT 'ok',
            created_at TIMESTAMP DEFAULT '2026-10-24 10:00:00'
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE tags (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE resource_tags (
            resource_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (resource_id, tag_id),
            FOREIGN KEY (resource_id) REFERENCES resources (id),
            FOREIGN KEY (tag_id) REFERENCES tags (id)
        )
        """
    )

    resources_data = [
        (
            1,
            "http://www.example.org/math/fractions/",
            "Fractions, Decimals, & Percents Workshop",
            "Introductory unit covering visual fraction bars and decimals.\nIncludes practice problems and quizzes.",
            "Mathematics",
            "3-5",
            "lesson plan",
            "ok",
            "2026-10-24 10:00:00",
        ),
        (
            2,
            "https://example.org/science/ecosystems",
            'Forest Ecosystems & "Biodiversity" Lab',
            'Line 1: A hands-on simulation with forest models.\nLine 2: Features "interactive" components, data logs, & graphs.\nLine 3: Concluding reflection.',
            "Science",
            "6-8",
            "interactive/sim",
            "ok",
            "2026-10-24 11:30:00",
        ),
        (
            3,
            "almanac-original://social-studies/civics-democracy",
            "Civics &amp; Government Unit",
            "Foundational democracy unit for high school students.",
            "Social Studies",
            "9-12",
            "unit",
            "ok",
            "2026-10-25 09:15:00",
        ),
        (
            4,
            "https://example.org/ela/poetry",
            "Poetry Analysis Guide",
            "Guide for reading, analyzing, and writing poetry.",
            "ELA / Reading",
            "6-8",
            "worksheet/printable",
            "dead",
            "2026-10-25 14:00:00",
        ),
        (
            5,
            "https://example.org/arts/color-theory",
            "Color Theory Basics: Hue, Tint, & Shade",
            "Hands-on art exploration of color palettes.",
            "Arts",
            "K-2",
            "activity",
            "ok",
            "2026-10-26 08:45:00",
        ),
    ]

    cursor.executemany(
        """
        INSERT INTO resources (id, link, title, description, subject, grade_band, resource_type, link_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        resources_data,
    )

    tags_data = [
        (1, "fractions"),
        (2, "decimals"),
        (3, "math workshop"),
        (4, "ecosystems"),
        (5, "biodiversity"),
        (6, "hands on"),
        (7, "civics"),
        (8, "democracy"),
        (9, "color theory"),
    ]
    cursor.executemany("INSERT INTO tags (id, name) VALUES (?, ?)", tags_data)

    resource_tags_data = [
        # Resource 1 has 3 tags with commas when joined
        (1, 1),
        (1, 2),
        (1, 3),
        # Resource 2 has 3 tags
        (2, 4),
        (2, 5),
        (2, 6),
        # Resource 3 has 2 tags
        (3, 7),
        (3, 8),
        # Resource 4 has 0 tags
        # Resource 5 has 1 tag
        (5, 9),
    ]
    cursor.executemany("INSERT INTO resource_tags (resource_id, tag_id) VALUES (?, ?)", resource_tags_data)

    conn.commit()
    conn.close()
    return db_file


# ==============================================================================
# Helper fixture: Flat table database (column aliases url, grade_level, inline tags)
# ==============================================================================


@pytest.fixture
def sample_flat_fixture_db(tmp_path: Path) -> Path:
    """Create a sample database with flat schema (url, grade_level, inline tags)."""
    db_file = tmp_path / "sample_flat.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            url TEXT NOT NULL,
            title TEXT,
            description TEXT,
            subject TEXT NOT NULL,
            grade_level TEXT,
            tags TEXT,
            created_at TEXT
        )
        """
    )

    data = [
        (
            101,
            "https://example.com/math/geometry",
            'Shapes, Angles, & "Proofs"',
            "Paragraph 1: Introduction to geometric proofs.\nParagraph 2: Includes, commas, quotes, and exercises.",
            "Mathematics",
            "9-12",
            "geometry, proofs, high school math",
            "2026-11-01 12:00:00",
        ),
        (
            102,
            "https://example.com/science/chemistry",
            "Periodic Table Interactive",
            "Single line description.",
            "Science",
            "6-8",
            '["chemistry", "elements", "periodic table"]',
            "2026-11-02 14:00:00",
        ),
    ]

    cursor.executemany(
        """
        INSERT INTO resources (id, url, title, description, subject, grade_level, tags, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        data,
    )
    conn.commit()
    conn.close()
    return db_file


# ==============================================================================
# Test Cases: Headers and Row Counts
# ==============================================================================


def test_export_csv_column_headers(sample_fixture_db: Path, tmp_path: Path):
    """Verify exported CSV contains exactly the specified 7 column headers in order."""
    out_csv = tmp_path / "exported.csv"
    count, written_path = export_to_csv(sample_fixture_db, output_path=out_csv)

    assert count == 5
    assert written_path == out_csv
    assert out_csv.exists()

    with open(out_csv, mode="r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header_row = next(reader)
        assert header_row == DEFAULT_HEADERS
        assert header_row == ["id", "title", "url", "subject", "grade_level", "tags", "created_at"]

        # Ensure every single row has exactly 7 columns
        row_count = 0
        for row in reader:
            row_count += 1
            assert len(row) == len(DEFAULT_HEADERS), f"Row {row_count} column count mismatch: {row}"
        assert row_count == 5


def test_export_csv_row_counts_and_filters(sample_fixture_db: Path, tmp_path: Path):
    """Verify row counts match fixture resources, limits, subject, and dead link filters."""
    # Full export (all 5 rows)
    count, _ = export_to_csv(sample_fixture_db, output_path=tmp_path / "all.csv")
    assert count == 5

    # Exclude dead links (4 rows, drops resource 4)
    count_active, out_active = export_to_csv(
        sample_fixture_db, output_path=tmp_path / "active.csv", include_dead=False
    )
    assert count_active == 4
    with open(out_active, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 4
        assert not any(r["url"] == "https://example.org/ela/poetry" for r in rows)

    # Filter by subject
    count_math, out_math = export_to_csv(
        sample_fixture_db, output_path=tmp_path / "math.csv", subject="Mathematics"
    )
    assert count_math == 1
    with open(out_math, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 1
        assert rows[0]["subject"] == "Mathematics"
        assert rows[0]["id"] == "1"

    # Filter with limit
    count_limit, out_limit = export_to_csv(
        sample_fixture_db, output_path=tmp_path / "limit.csv", limit=2
    )
    assert count_limit == 2
    with open(out_limit, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 2


# ==============================================================================
# Test Cases: CSV Delimiter Escaping (Tags, Titles, Commas, Quotes)
# ==============================================================================


def test_export_csv_delimiter_and_tag_escaping(sample_fixture_db: Path, tmp_path: Path):
    """Verify comma-separated tags and titles with commas are properly quoted and preserved."""
    out_csv = tmp_path / "escaped_tags.csv"
    export_to_csv(sample_fixture_db, output_path=out_csv)

    # Read the raw file lines to confirm CSV quoting around fields with commas
    raw_lines = out_csv.read_text(encoding="utf-8").splitlines()
    assert raw_lines[0] == "id,title,url,subject,grade_level,tags,created_at"

    # Resource 1: title has commas, tags has multiple comma-separated items
    # In raw CSV, title and tags must be quoted
    res1_line = raw_lines[1]
    assert '"Fractions, Decimals, & Percents Workshop"' in res1_line
    assert '"decimals, fractions, math workshop"' in res1_line

    # Parse with standard csv.DictReader and verify values remain uncorrupted
    with open(out_csv, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        records = list(reader)

    rec1 = records[0]
    assert rec1["id"] == "1"
    assert rec1["title"] == "Fractions, Decimals, & Percents Workshop"
    assert rec1["url"] == "https://example.org/math/fractions"
    assert rec1["subject"] == "Mathematics"
    assert rec1["grade_level"] == "3-5"
    assert rec1["tags"] == "decimals, fractions, math workshop"

    rec2 = records[1]
    assert rec2["id"] == "2"
    assert rec2["title"] == 'Forest Ecosystems & "Biodiversity" Lab'
    assert rec2["tags"] == "biodiversity, ecosystems, hands on"

    # Resource with no tags should yield empty string
    rec4 = records[3]
    assert rec4["id"] == "4"
    assert rec4["tags"] == ""


def test_export_csv_multiline_description_escaping(sample_fixture_db: Path, tmp_path: Path):
    """Verify multiline descriptions with embedded newlines, commas, and quotes escape properly."""
    out_csv = tmp_path / "multiline_export.csv"
    count, _ = export_to_csv(
        sample_fixture_db,
        output_path=out_csv,
        include_description=True,
    )
    assert count == 5

    with open(out_csv, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        # Verify description is in the header
        assert "description" in reader.fieldnames
        records = list(reader)

    # Although descriptions span multiple physical lines, DictReader parses exactly 5 records
    assert len(records) == 5

    rec2 = records[1]
    assert rec2["id"] == "2"
    expected_desc = (
        'Line 1: A hands-on simulation with forest models.\n'
        'Line 2: Features "interactive" components, data logs, & graphs.\n'
        'Line 3: Concluding reflection.'
    )
    assert rec2["description"] == expected_desc
    # Ensure surrounding columns were not shifted or displaced
    assert rec2["url"] == "https://example.org/science/ecosystems"
    assert rec2["subject"] == "Science"
    assert rec2["grade_level"] == "6-8"
    assert rec2["tags"] == "biodiversity, ecosystems, hands on"


# ==============================================================================
# Test Cases: Flat Table Schemas and JSON Inline Tags
# ==============================================================================


def test_export_csv_flat_schema(sample_flat_fixture_db: Path, tmp_path: Path):
    """Verify export works seamlessly with flat table schemas and inline tags."""
    out_csv = tmp_path / "flat_export.csv"
    count, _ = export_to_csv(sample_flat_fixture_db, output_path=out_csv, include_description=True)
    assert count == 2

    with open(out_csv, mode="r", encoding="utf-8") as f:
        records = list(csv.DictReader(f))

    assert len(records) == 2

    rec1 = records[0]
    assert rec1["id"] == "101"
    assert rec1["title"] == 'Shapes, Angles, & "Proofs"'
    assert rec1["tags"] == "geometry, proofs, high school math"
    assert "\n" in rec1["description"]

    # Rec 2 had JSON encoded tag list in the DB; export converts it to comma-separated
    rec2 = records[1]
    assert rec2["id"] == "102"
    assert rec2["tags"] == "chemistry, elements, periodic table"


# ==============================================================================
# Test Cases: CLI Entry Point
# ==============================================================================


def test_cli_export_to_file(sample_fixture_db: Path, tmp_path: Path):
    """Verify CLI main entry point exports to designated file path."""
    dest = tmp_path / "cli_output.csv"
    code = main(["--db", str(sample_fixture_db), "-o", str(dest), "-v"])
    assert code == 0
    assert dest.exists()

    with open(dest, mode="r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == DEFAULT_HEADERS
        rows = list(reader)
        assert len(rows) == 5


def test_cli_export_stdout(sample_fixture_db: Path, capsys):
    """Verify CLI --stdout prints CSV text directly to stdout."""
    code = main(["--db", str(sample_fixture_db), "--stdout", "--limit", "2"])
    assert code == 0

    captured = capsys.readouterr()
    buf = io.StringIO(captured.out)
    reader = csv.reader(buf)
    header = next(reader)
    assert header == DEFAULT_HEADERS
    rows = list(reader)
    assert len(rows) == 2


def test_cli_missing_database_error():
    """Verify CLI exits with code 2 when database path does not exist."""
    code = main(["--db", "/path/to/nonexistent/database.db"])
    assert code == 2


# ==============================================================================
# Test Cases: Live Seed Database Verification
# ==============================================================================


def test_export_csv_live_seed_database(tmp_path: Path):
    """Verify export_to_csv successfully exports the actual repository seed database."""
    try:
        live_db = find_database()
    except FileNotFoundError:
        pytest.skip("No live Almanac seed database found in standard paths.")

    out_csv = tmp_path / "live_catalog.csv"
    count, written_path = export_to_csv(live_db, output_path=out_csv)

    assert written_path == out_csv
    assert count > 1000
    assert out_csv.exists()

    with open(out_csv, mode="r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == DEFAULT_HEADERS

        row_count = 0
        for row in reader:
            row_count += 1
            assert len(row) == 7, f"Row {row_count} does not have exactly 7 columns"
            # Verify id is not empty
            assert row[0].strip() != ""
            # Verify url has valid scheme
            assert (
                row[2].startswith("https://")
                or row[2].startswith("http://")
                or row[2].startswith("almanac-original://")
            )
            # Verify subject is present
            assert row[3].strip() != ""
            # Verify grade level is present
            assert row[4].strip() != ""

        assert row_count == count
