"""Unit tests for the catalog JSON export script (backend/scripts/export_catalog.py).

Verifies that running export_catalog:
- Generates a valid JSON array of records matching the required schema:
  id, title, url, subject, grade_level, resource_type
- Thoroughly sanitizes titles, URLs, whitespace, and HTML entities
- Successfully queries from local SQLite store and FTS5 search index
- Supports column aliases (link -> url, grade_band -> grade_level)
- Applies subject, grade level, and resource type filters accurately
- Conforms strictly to Pydantic schema validation across sample fixture and live seed databases
"""

from __future__ import annotations

import html
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any, Dict, List

from pydantic import BaseModel, ConfigDict, field_validator
import pytest

# Ensure backend root is on sys.path
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from scripts.export_catalog import (
    canonical_link,
    export_catalog,
    fetch_catalog_resources,
    find_database,
    main,
    sanitize_grade_level,
    sanitize_id,
    sanitize_record,
    sanitize_resource_type,
    sanitize_subject,
    sanitize_title,
    sanitize_url,
)

# Core required fields specified by the catalog export brief
EXPECTED_EXPORT_FIELDS = (
    "id",
    "title",
    "url",
    "subject",
    "grade_level",
    "resource_type",
)


class ExportedCatalogResourceSchema(BaseModel):
    """Pydantic model schema for verifying exported catalog resource entries."""

    model_config = ConfigDict(extra="forbid")

    id: int | str
    title: str
    url: str
    subject: str
    grade_level: str
    resource_type: str

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: Any) -> int | str:
        if v is None:
            raise ValueError("Field 'id' cannot be null/None")
        if isinstance(v, str) and not v.strip():
            raise ValueError("Field 'id' cannot be empty or whitespace")
        return v

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Any) -> str:
        if not v or not isinstance(v, str) or not v.strip():
            raise ValueError("Field 'title' must be a non-empty string")
        return v

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: Any) -> str:
        if not v or not isinstance(v, str) or not v.strip():
            raise ValueError("Field 'url' must be a non-empty string")
        if not (v.startswith("http://") or v.startswith("https://") or v.startswith("almanac-original://")):
            raise ValueError(f"Field 'url' must have a supported scheme: {v}")
        return v

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError("Field 'subject' must be a string")
        return v

    @field_validator("grade_level")
    @classmethod
    def validate_grade_level(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Field 'grade_level' must be a non-empty string")
        return v

    @field_validator("resource_type")
    @classmethod
    def validate_resource_type(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError("Field 'resource_type' must be a string")
        return v


# ==============================================================================
# Helper fixture: sample SQLite database
# ==============================================================================


@pytest.fixture
def sample_fixture_db(tmp_path: Path) -> Path:
    """Create a sample SQLite database containing resources with standard schema."""
    db_file = tmp_path / "sample_catalog.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            link TEXT UNIQUE NOT NULL,
            title TEXT,
            subject TEXT NOT NULL,
            grade_band TEXT,
            resource_type TEXT,
            link_status TEXT DEFAULT 'ok'
        )
        """
    )

    sample_rows = [
        (
            1,
            "http://www.example.org/math/fractions/",
            "Fractions &amp; Decimals Workshop",
            "Mathematics",
            "3-5",
            "lesson plan",
            "ok",
        ),
        (
            2,
            "https://example.org/science/ecosystems",
            "Forest Ecosystems Simulation",
            "Science",
            "6-8",
            "interactive/sim",
            "ok",
        ),
        (
            3,
            "almanac-original://social-studies/civics-democracy",
            "  Civics &amp; Government Unit  ",
            "Social Studies",
            "9-12",
            "unit",
            "ok",
        ),
        (
            4,
            "https://example.org/ela/poetry",
            "Poetry Analysis Guide",
            "ELA / Reading",
            "6-8",
            "worksheet/printable",
            "dead",
        ),
        (
            5,
            "https://example.org/art/color-theory",
            "Color Theory Basics",
            "Arts",
            "K-2",
            "activity",
            "ok",
        ),
    ]

    cursor.executemany(
        """
        INSERT INTO resources (id, link, title, subject, grade_band, resource_type, link_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        sample_rows,
    )
    conn.commit()
    conn.close()
    return db_file


@pytest.fixture
def sample_fts5_db(tmp_path: Path) -> Path:
    """Create a sample SQLite database with both resources and an FTS5 virtual table."""
    db_file = tmp_path / "sample_fts5.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            link TEXT UNIQUE NOT NULL,
            title TEXT,
            subject TEXT NOT NULL,
            grade_band TEXT,
            resource_type TEXT,
            link_status TEXT DEFAULT 'ok'
        )
        """
    )
    cursor.execute(
        """
        CREATE VIRTUAL TABLE resources_fts USING fts5(
            title, subject, grade_band, resource_type
        )
        """
    )

    items = [
        (1, "https://example.com/math", "Elementary Fractions Workshop", "Math", "3-5", "lesson"),
        (2, "https://example.com/physics", "Newtonian Physics Motion Lab", "Science", "9-12", "lab"),
        (3, "https://example.com/history", "American History Primary Documents", "Social Studies", "6-8", "unit"),
    ]

    for rid, link, title, subj, grade, rtype in items:
        cursor.execute(
            "INSERT INTO resources (id, link, title, subject, grade_band, resource_type) VALUES (?, ?, ?, ?, ?, ?)",
            (rid, link, title, subj, grade, rtype),
        )
        cursor.execute(
            "INSERT INTO resources_fts (rowid, title, subject, grade_band, resource_type) VALUES (?, ?, ?, ?, ?)",
            (rid, title, subj, grade, rtype),
        )

    conn.commit()
    conn.close()
    return db_file


# ==============================================================================
# Unit tests for individual sanitization functions
# ==============================================================================


def test_sanitize_id():
    """Verify ID sanitization converts integers, digit strings, and trims non-digit strings."""
    assert sanitize_id(42) == 42
    assert sanitize_id("42") == 42
    assert sanitize_id("  101  ") == 101
    assert sanitize_id("res-abc-123") == "res-abc-123"

    with pytest.raises(ValueError):
        sanitize_id(None)
    with pytest.raises(ValueError):
        sanitize_id("   ")
    with pytest.raises(ValueError):
        sanitize_id(True)


def test_sanitize_title():
    """Verify title sanitization unescapes HTML entities and normalizes whitespace."""
    assert sanitize_title("Math &amp; Science &quot;Lab&quot;") == 'Math & Science "Lab"'
    assert sanitize_title("  Multiple   Spaces   \n\t Here  ") == "Multiple Spaces Here"
    assert sanitize_title(None) == ""
    assert sanitize_title("") == ""


def test_sanitize_url():
    """Verify URL sanitization trims whitespace, canonicalizes web URLs, and preserves internal URIs."""
    assert sanitize_url("  http://www.example.com/lesson/  ") == "https://example.com/lesson"
    assert sanitize_url("https://example.com/path?q=1#section") == "https://example.com/path?q=1"
    assert (
        sanitize_url("almanac-original://social-studies/k-helpers")
        == "almanac-original://social-studies/k-helpers"
    )
    assert sanitize_url(None) == ""
    assert sanitize_url("   ") == ""


def test_sanitize_subject_and_grade_and_type():
    """Verify subject, grade level, and resource type sanitizers."""
    assert sanitize_subject("  ELA  /   Reading  ") == "ELA / Reading"
    assert sanitize_subject(None) == ""

    assert sanitize_grade_level("  3-5  ") == "3-5"
    assert sanitize_grade_level(None) == "All"
    assert sanitize_grade_level("   ") == "All"

    assert sanitize_resource_type("  lesson plan  ") == "lesson plan"
    assert sanitize_resource_type(None) == ""


def test_sanitize_record():
    """Verify sanitize_record produces dictionary with exactly the 6 expected keys in schema."""
    raw = {
        "id": 99,
        "link": "http://www.example.com/path/",
        "title": "Geometry &amp; Shapes",
        "subject": "Mathematics",
        "grade_band": "K-2",
        "resource_type": "activity",
        "extra_unwanted_column": "should be dropped",
    }
    rec = sanitize_record(raw)
    assert tuple(rec.keys()) == EXPECTED_EXPORT_FIELDS
    assert rec["id"] == 99
    assert rec["url"] == "https://example.com/path"
    assert rec["title"] == "Geometry & Shapes"
    assert rec["subject"] == "Mathematics"
    assert rec["grade_level"] == "K-2"
    assert rec["resource_type"] == "activity"
    assert "extra_unwanted_column" not in rec


# ==============================================================================
# Functional tests for export_catalog against sample fixture database
# ==============================================================================


def test_export_catalog_output_matches_schema(sample_fixture_db: Path, tmp_path: Path):
    """Verify running export_catalog generates a valid JSON file matching the schema."""
    output_json = tmp_path / "exported_catalog.json"

    records, written_file = export_catalog(
        db_path=sample_fixture_db,
        output_path=output_json,
        indent=2,
    )

    assert written_file == output_json
    assert output_json.exists()
    assert len(records) == 5

    # Verify JSON file is valid JSON and ends with a newline
    content = output_json.read_text(encoding="utf-8")
    assert content.endswith("\n")
    data = json.loads(content)
    assert isinstance(data, list)
    assert len(data) == 5

    # Validate each record against Pydantic schema and required field list
    for item in data:
        assert tuple(item.keys()) == EXPECTED_EXPORT_FIELDS
        model = ExportedCatalogResourceSchema(**item)
        assert model.id > 0
        assert len(model.title) > 0
        assert model.url.startswith("https://") or model.url.startswith("almanac-original://")

    # Verify specific sanitized values from sample fixture
    first = data[0]
    assert first["id"] == 1
    assert first["title"] == "Fractions & Decimals Workshop"
    assert first["url"] == "https://example.org/math/fractions"
    assert first["subject"] == "Mathematics"
    assert first["grade_level"] == "3-5"
    assert first["resource_type"] == "lesson plan"

    third = data[2]
    assert third["id"] == 3
    assert third["title"] == "Civics & Government Unit"
    assert third["url"] == "almanac-original://social-studies/civics-democracy"
    assert third["grade_level"] == "9-12"


def test_export_catalog_with_filters(sample_fixture_db: Path, tmp_path: Path):
    """Verify filtering by subject, grade_level, resource_type, and excluding dead links."""
    out = tmp_path / "filtered.json"

    # Filter by subject
    recs_math, _ = export_catalog(sample_fixture_db, output_path=out, subject="Mathematics")
    assert len(recs_math) == 1
    assert recs_math[0]["subject"] == "Mathematics"

    # Filter by grade level
    recs_grade, _ = export_catalog(sample_fixture_db, output_path=out, grade_level="6-8")
    assert len(recs_grade) == 2
    for r in recs_grade:
        assert r["grade_level"] == "6-8"

    # Filter by resource type
    recs_type, _ = export_catalog(sample_fixture_db, output_path=out, resource_type="activity")
    assert len(recs_type) == 1
    assert recs_type[0]["resource_type"] == "activity"

    # Exclude dead links
    recs_active, _ = export_catalog(sample_fixture_db, output_path=out, include_dead=False)
    assert len(recs_active) == 4
    assert not any(r["url"] == "https://example.org/ela/poetry" for r in recs_active)

    # Limit
    recs_limit, _ = export_catalog(sample_fixture_db, output_path=out, limit=2)
    assert len(recs_limit) == 2


def test_export_catalog_with_fts5_query(sample_fts5_db: Path, tmp_path: Path):
    """Verify that export_catalog queries the FTS5 virtual table when query is supplied."""
    out = tmp_path / "fts_out.json"

    # Search for fractions
    fractions_recs, _ = export_catalog(sample_fts5_db, output_path=out, query="fractions")
    assert len(fractions_recs) == 1
    assert fractions_recs[0]["id"] == 1
    assert "Fractions" in fractions_recs[0]["title"]

    # Search for physics
    physics_recs, _ = export_catalog(sample_fts5_db, output_path=out, query="physics")
    assert len(physics_recs) == 1
    assert physics_recs[0]["id"] == 2
    assert "Physics" in physics_recs[0]["title"]

    # Search with no match
    none_recs, _ = export_catalog(sample_fts5_db, output_path=out, query="nonexistentterm123")
    assert len(none_recs) == 0


def test_export_catalog_column_alias_support(tmp_path: Path):
    """Verify export works when database table uses 'url' and 'grade_level' directly."""
    db_file = tmp_path / "alias_catalog.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            url TEXT,
            title TEXT,
            subject TEXT,
            grade_level TEXT,
            resource_type TEXT
        )
        """
    )
    cursor.execute(
        """
        INSERT INTO resources (id, url, title, subject, grade_level, resource_type)
        VALUES (10, 'https://example.com/alias', 'Alias Test Title', 'Science', 'PreK', 'project')
        """
    )
    conn.commit()
    conn.close()

    out = tmp_path / "alias_out.json"
    recs, _ = export_catalog(db_file, output_path=out)
    assert len(recs) == 1
    assert recs[0]["id"] == 10
    assert recs[0]["url"] == "https://example.com/alias"
    assert recs[0]["title"] == "Alias Test Title"
    assert recs[0]["grade_level"] == "PreK"
    assert recs[0]["resource_type"] == "project"


# ==============================================================================
# CLI integration tests
# ==============================================================================


def test_cli_main_success(sample_fixture_db: Path, tmp_path: Path):
    """Verify CLI main entry point exports to designated output file and returns exit code 0."""
    out_file = tmp_path / "cli_export.json"
    argv = ["--db", str(sample_fixture_db), "-o", str(out_file), "--verbose"]

    code = main(argv)
    assert code == 0
    assert out_file.exists()

    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(data) == 5
    for item in data:
        ExportedCatalogResourceSchema(**item)


def test_cli_stdout_mode(sample_fixture_db: Path, capsys):
    """Verify CLI --stdout prints formatted JSON directly to stdout."""
    argv = ["--db", str(sample_fixture_db), "--stdout", "--limit", "2"]
    code = main(argv)
    assert code == 0

    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert isinstance(data, list)
    assert len(data) == 2


def test_cli_missing_database_error():
    """Verify CLI exits with code 2 when database path cannot be found."""
    code = main(["--db", "/path/to/nonexistent/database.db"])
    assert code == 2


# ==============================================================================
# Live seed database verification test
# ==============================================================================


def test_export_live_seed_database(tmp_path: Path):
    """Verify that export_catalog exports the entire repository seed database cleanly."""
    try:
        live_db = find_database()
    except FileNotFoundError:
        pytest.skip("No live Almanac seed database found in standard paths.")

    out_file = tmp_path / "live_export.json"
    records, written_file = export_catalog(db_path=live_db, output_path=out_file)

    assert written_file == out_file
    assert len(records) > 1000

    # Ensure every single record conforms strictly to the schema
    for idx, rec in enumerate(records):
        assert tuple(rec.keys()) == EXPECTED_EXPORT_FIELDS, f"Row {idx} keys mismatch"
        # Validate Pydantic schema
        ExportedCatalogResourceSchema(**rec)
