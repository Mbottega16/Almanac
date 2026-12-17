"""Tests for automated UDL tag coverage verification script."""

import json
import sqlite3
import sys
from pathlib import Path

# Add repo root and backend/scripts to sys.path
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import pytest

from scripts.validate_udl_coverage import (
    UDL_PRINCIPLES,
    find_database,
    format_flagged_section,
    format_summary_table,
    main,
    validate_coverage,
)


def _create_test_db(db_path: Path) -> None:
    """Helper to populate a small SQLite schema for testing."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE resources (
            id INTEGER PRIMARY KEY,
            link TEXT UNIQUE NOT NULL,
            title TEXT,
            subject TEXT NOT NULL,
            grade_band TEXT,
            resource_type TEXT,
            scope TEXT DEFAULT 'lesson',
            link_status TEXT DEFAULT 'ok'
        );

        CREATE TABLE udl_principles (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL
        );

        CREATE TABLE resource_udl (
            resource_id INTEGER,
            udl_principle_id INTEGER,
            PRIMARY KEY (resource_id, udl_principle_id)
        );

        INSERT INTO udl_principles (id, name) VALUES
            (1, 'engagement'),
            (2, 'representation'),
            (3, 'action_expression');

        -- Row 1: all 3 principles, active
        INSERT INTO resources (id, link, title, subject, grade_band, resource_type, link_status)
        VALUES (1, 'https://example.com/1', 'Res 1', 'Math', '3-5', 'lesson plan', 'ok');
        INSERT INTO resource_udl VALUES (1, 1), (1, 2), (1, 3);

        -- Row 2: representation only, active
        INSERT INTO resources (id, link, title, subject, grade_band, resource_type, link_status)
        VALUES (2, 'https://example.com/2', 'Res 2', 'Science', '6-8', 'video', 'ok');
        INSERT INTO resource_udl VALUES (2, 2);

        -- Row 3: untagged, active
        INSERT INTO resources (id, link, title, subject, grade_band, resource_type, link_status)
        VALUES (3, 'https://example.com/3', 'Res 3', 'ELA', 'K-2', 'worksheet', 'ok');

        -- Row 4: dead link (should be ignored by default)
        INSERT INTO resources (id, link, title, subject, grade_band, resource_type, link_status)
        VALUES (4, 'https://example.com/4', 'Dead Res', 'Math', '9-12', 'game', 'dead');
        INSERT INTO resource_udl VALUES (4, 1);
        """
    )
    conn.commit()
    conn.close()


def test_validate_coverage_counts_and_percentages(tmp_path):
    db_file = tmp_path / "test.db"
    _create_test_db(db_file)

    # Active resources = rows 1, 2, 3 (row 4 is dead) -> 3 active
    results = validate_coverage(db_file, min_coverage=20.0)

    assert results["total_rows"] == 4
    assert results["active_rows"] == 3
    assert results["total_tagged"] == 2
    assert results["total_untagged"] == 1
    assert results["untagged_pct"] == 33.33

    # Principles
    p = results["per_principle"]
    assert p["representation"]["count"] == 2
    assert p["representation"]["coverage_pct"] == 66.67
    assert p["engagement"]["count"] == 1
    assert p["engagement"]["coverage_pct"] == 33.33
    assert p["action_expression"]["count"] == 1
    assert p["action_expression"]["coverage_pct"] == 33.33

    # Formats
    assert p["representation"]["formats"]["lesson plan"] == 1
    assert p["representation"]["formats"]["video"] == 1

    # Flagged untagged row
    assert len(results["untagged_resources"]) == 1
    assert results["untagged_resources"][0]["id"] == 3
    assert results["untagged_resources"][0]["link"] == "https://example.com/3"


def test_validate_coverage_standards_pass_and_fail(tmp_path):
    db_file = tmp_path / "test.db"
    _create_test_db(db_file)

    # Standard of 30%: representation (66.7%), engagement (33.3%), action (33.3%) -> PASS
    res_pass = validate_coverage(db_file, min_coverage=30.0)
    assert res_pass["standards_met"] is True
    assert res_pass["violations"] == []

    # Standard of 50%: engagement and action (33.3%) will fail -> FAIL
    res_fail = validate_coverage(db_file, min_coverage=50.0)
    assert res_fail["standards_met"] is False
    assert len(res_fail["violations"]) == 2


def test_require_all_tagged_flag(tmp_path):
    db_file = tmp_path / "test.db"
    _create_test_db(db_file)

    res = validate_coverage(db_file, min_coverage=20.0, require_all_tagged=True)
    assert res["standards_met"] is False
    assert any("missing UDL tags" in v for v in res["violations"])


def test_include_dead_flag(tmp_path):
    db_file = tmp_path / "test.db"
    _create_test_db(db_file)

    # When include_dead=True, active_rows = 4 (including dead row 4 which has engagement tag)
    res = validate_coverage(db_file, min_coverage=20.0, include_dead=True)
    assert res["active_rows"] == 4
    assert res["per_principle"]["engagement"]["count"] == 2


def test_formatting_functions(tmp_path):
    db_file = tmp_path / "test.db"
    _create_test_db(db_file)

    results = validate_coverage(db_file, min_coverage=25.0)
    table = format_summary_table(results)
    assert "UNIVERSAL DESIGN FOR LEARNING (UDL) COVERAGE" in table
    assert "Representation" in table
    assert "Action & Expression" in table
    assert "Engagement" in table

    flagged = format_flagged_section(results)
    assert "FLAGGED RESOURCES MISSING UDL TAGS: 1" in flagged
    assert "https://example.com/3" in flagged


def _need_live_database():
    """The seed database is a git-ignored build artifact: a clean checkout has none."""
    try:
        find_database()
    except FileNotFoundError:
        pytest.skip("no built seed database; run scripts/build_seed_db.py")


def test_cli_live_database_passes():
    """Verify that running main() against the real database returns exit code 0."""
    _need_live_database()
    code = main([])
    assert code == 0


def test_cli_json_output(capsys):
    """Verify that --json emits valid JSON parseable structure."""
    _need_live_database()
    code = main(["--json"])
    assert code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["standards_met"] is True
    assert "per_principle" in data
    assert all(p in data["per_principle"] for p in UDL_PRINCIPLES)
