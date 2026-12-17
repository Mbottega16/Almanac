"""Tests for offline catalog integrity audit script (backend/scripts/audit_catalog.py)."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
from typing import Any, Dict, List
import unittest.mock

import pytest

# Ensure backend root is on sys.path
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from scripts.audit_catalog import (
    audit_catalog_data,
    canonical_link,
    find_seed_dataset,
    format_audit_report,
    is_empty_value,
    main,
    normalize_title,
)


# ==============================================================================
# Helper functions & Unit tests
# ==============================================================================


def test_is_empty_value():
    """Verify is_empty_value accurately identifies empty or whitespace values."""
    assert is_empty_value(None) is True
    assert is_empty_value("") is True
    assert is_empty_value("   \t\n") is True
    assert is_empty_value([]) is True
    assert is_empty_value(["", "   "]) is True
    assert is_empty_value({}) is True

    assert is_empty_value("Valid Title") is False
    assert is_empty_value(["tag1"]) is False
    assert is_empty_value(["", "tag1"]) is False
    assert is_empty_value(0) is False
    assert is_empty_value(False) is False


def test_canonical_link():
    """Verify URL canonicalization normalizes web links without touching non-web schemes."""
    assert (
        canonical_link("http://www.example.com/path/")
        == "https://example.com/path"
    )
    assert (
        canonical_link("https://example.com/path")
        == "https://example.com/path"
    )
    assert (
        canonical_link("https://www.example.com/")
        == "https://example.com"
    )
    # Fragments are stripped, queries preserved
    assert (
        canonical_link("https://example.com/search?q=math#section")
        == "https://example.com/search?q=math"
    )
    # Almanac originals preserved
    assert (
        canonical_link("almanac-original://social-studies/k-community-helpers")
        == "almanac-original://social-studies/k-community-helpers"
    )
    # Blank or empty
    assert canonical_link("") == ""
    assert canonical_link(None) == ""


def test_normalize_title():
    """Verify title normalization normalizes case and collapses whitespace."""
    assert normalize_title("  Photosynthesis: An Introduction  ") == "photosynthesis: an introduction"
    assert normalize_title("Science   Experiments\n101") == "science experiments 101"
    assert normalize_title(None) == ""
    assert normalize_title("") == ""


# ==============================================================================
# Catalog Auditing Logic Tests
# ==============================================================================


def test_audit_clean_records():
    """Verify clean dataset with no duplicates or missing metadata returns zero flags."""
    records = [
        {
            "link": "https://example.com/res-1",
            "title": "Resource One",
            "description": "A comprehensive lesson on math.",
            "subject": "Math",
            "tags": ["math", "fractions"],
            "grade_band": "3-5",
            "resource_type": "lesson plan",
            "cost": "free",
            "scope": "lesson",
            "publisher": "Example Org",
            "license": "CC-BY",
            "udl_principles": ["representation", "engagement"],
        },
        {
            "link": "https://example.com/res-2",
            "title": "Resource Two",
            "description": "An interactive science simulation.",
            "subject": "Science",
            "tags": ["physics", "forces"],
            "grade_band": "6-8",
            "resource_type": "simulation",
            "cost": "free",
            "scope": "lesson",
            "publisher": "Example Org",
            "license": "CC-BY",
            "udl_principles": ["action_expression"],
        },
    ]

    results = audit_catalog_data(records)
    assert results["total_records"] == 2

    # Duplicates
    assert results["duplicates"]["exact_urls"]["count"] == 0
    assert results["duplicates"]["canonical_urls"]["count"] == 0
    assert results["duplicates"]["titles"]["count"] == 0

    # Empty fields
    for field, stat in results["empty_fields"].items():
        assert stat["count"] == 0
        assert stat["percentage"] == 0.0

    # Summary
    summary = results["summary"]
    assert summary["total_duplicate_urls_exact"] == 0
    assert summary["total_duplicate_urls_canonical"] == 0
    assert summary["total_duplicate_titles"] == 0
    assert summary["total_missing_descriptions"] == 0
    assert summary["total_empty_tags"] == 0


def test_audit_detects_duplicate_urls_and_titles():
    """Verify detection of exact and canonical URL duplicates, and title duplicates."""
    records = [
        {
            "link": "http://www.example.com/science/gravity",
            "title": "Gravity and Motion",
            "description": "Intro to gravity.",
            "subject": "Science",
            "tags": ["physics"],
        },
        {
            # Same canonical link as row 0, different title
            "link": "https://example.com/science/gravity/",
            "title": "Gravity Lesson",
            "description": "Detailed gravity study.",
            "subject": "Science",
            "tags": ["physics"],
        },
        {
            # Exact duplicate link as row 3
            "link": "https://example.com/math/algebra",
            "title": "Algebra Basics",
            "description": "Beginning algebra.",
            "subject": "Math",
            "tags": ["algebra"],
        },
        {
            # Exact duplicate link as row 2, and exact duplicate title
            "link": "https://example.com/math/algebra",
            "title": "Algebra Basics",
            "description": "Introductory algebra.",
            "subject": "Math",
            "tags": ["math"],
        },
    ]

    results = audit_catalog_data(records)

    # Exact duplicate URL
    exact = results["duplicates"]["exact_urls"]
    assert exact["count"] == 1
    assert "https://example.com/math/algebra" in exact["groups"]
    assert exact["affected_records"] == 2

    # Canonical duplicate URLs (should catch both gravity and algebra)
    canon = results["duplicates"]["canonical_urls"]
    assert canon["count"] == 2
    assert "https://example.com/science/gravity" in canon["groups"]
    assert "https://example.com/math/algebra" in canon["groups"]
    assert canon["affected_records"] == 4

    # Duplicate titles
    titles = results["duplicates"]["titles"]
    assert titles["count"] == 1
    assert "algebra basics" in titles["groups"]
    assert titles["affected_records"] == 2


def test_audit_flags_missing_descriptions_and_empty_tags():
    """Verify flagging of missing descriptions and empty tags."""
    records = [
        {
            "link": "https://example.com/1",
            "title": "Valid Entry",
            "description": "A valid description.",
            "subject": "Math",
            "tags": ["math"],
        },
        {
            "link": "https://example.com/2",
            "title": "Missing Description (None)",
            "description": None,
            "subject": "Science",
            "tags": ["science"],
        },
        {
            "link": "https://example.com/3",
            "title": "Missing Description (Empty String)",
            "description": "   ",
            "subject": "History",
            "tags": ["history"],
        },
        {
            "link": "https://example.com/4",
            "title": "Empty Tags (List)",
            "description": "Good description.",
            "subject": "Art",
            "tags": [],
        },
        {
            "link": "https://example.com/5",
            "title": "Empty Tags (Whitespace Items)",
            "description": "Good description.",
            "subject": "Music",
            "tags": ["", "  \t "],
        },
    ]

    results = audit_catalog_data(records)

    assert results["summary"]["total_missing_descriptions"] == 2
    assert results["empty_fields"]["description"]["count"] == 2
    assert results["empty_fields"]["description"]["flagged_indices"] == [1, 2]
    assert results["empty_fields"]["description"]["percentage"] == 40.0

    assert results["summary"]["total_empty_tags"] == 2
    assert results["empty_fields"]["tags"]["count"] == 2
    assert results["empty_fields"]["tags"]["flagged_indices"] == [3, 4]
    assert results["empty_fields"]["tags"]["percentage"] == 40.0


# ==============================================================================
# Report Formatting & CLI Output Tests
# ==============================================================================


def test_format_audit_report():
    """Verify formatted output report includes duplicate counts and metadata fields."""
    records = [
        {
            "link": "https://example.com/1",
            "title": "Duplicate Title",
            "description": "",
            "subject": "Math",
            "tags": [],
        },
        {
            "link": "https://example.com/1",
            "title": "Duplicate Title",
            "description": "Valid desc",
            "subject": "Math",
            "tags": ["math"],
        },
    ]

    results = audit_catalog_data(records)
    report = format_audit_report(results, dataset_path=Path("/tmp/test.json"), verbose=True)

    # Core headers and sections present
    assert "ALMANAC CATALOG INTEGRITY AUDIT REPORT" in report
    assert "DUPLICATE DETECTION" in report
    assert "Exact Duplicate URLs:         1 duplicate URL(s)" in report
    assert "Duplicate Resource Titles:    1 duplicate title(s)" in report
    assert "Missing Description" in report
    assert "Missing Tags" in report
    assert "AUDIT SUMMARY" in report
    assert "DETAILED DUPLICATE LISTINGS:" in report
    assert "Canonical URL Duplicates:" in report
    assert "Duplicate Titles:" in report


def test_cli_execution_on_custom_file(tmp_path):
    """Verify CLI execution against a custom temporary JSON dataset file."""
    test_json = tmp_path / "custom_seed.json"
    data = [
        {
            "link": "https://example.com/res",
            "title": "Res Title",
            "description": "Sample desc",
            "subject": "Math",
            "tags": ["math"],
        }
    ]
    test_json.write_text(json.dumps(data), encoding="utf-8")

    # Run main with path argument
    code = main([str(test_json)])
    assert code == 0

    # Run main with --strict on clean file -> 0
    code_strict = main([str(test_json), "--strict"])
    assert code_strict == 0


def test_cli_strict_fails_on_integrity_violation(tmp_path):
    """Verify CLI --strict flag exits with code 1 if duplicate URLs or empty core fields exist."""
    test_json = tmp_path / "flawed_seed.json"
    data = [
        {
            "link": "https://example.com/res",
            "title": "Res Title",
            "description": "",  # missing description
            "subject": "Math",
            "tags": ["math"],
        }
    ]
    test_json.write_text(json.dumps(data), encoding="utf-8")

    code_strict = main([str(test_json), "--strict"])
    assert code_strict == 1


def test_cli_json_mode(tmp_path, capsys):
    """Verify CLI --json outputs structured, valid JSON."""
    test_json = tmp_path / "test.json"
    data = [
        {
            "link": "https://example.com/res",
            "title": "Res Title",
            "description": "Sample desc",
            "subject": "Science",
            "tags": ["science"],
        }
    ]
    test_json.write_text(json.dumps(data), encoding="utf-8")

    code = main([str(test_json), "--json"])
    assert code == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["total_records"] == 1
    assert payload["duplicates"]["exact_urls"]["count"] == 0
    assert payload["summary"]["total_missing_descriptions"] == 0


def test_audit_live_seed_dataset():
    """Verify that audit runs cleanly on the real repository almanac-seed.json."""
    seed_path = find_seed_dataset()
    assert seed_path.exists()

    with open(seed_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    assert len(records) > 1000

    results = audit_catalog_data(records)
    summary = results["summary"]

    # Verify zero exact duplicate URLs, zero missing descriptions, zero empty tags
    assert summary["total_duplicate_urls_exact"] == 0
    assert summary["total_missing_descriptions"] == 0
    assert summary["total_empty_tags"] == 0
    assert summary["total_missing_titles"] == 0
    assert summary["total_missing_links"] == 0
    assert summary["total_missing_subjects"] == 0

    # 2 canonical URL pairs known in LOC (recorded in AGENTS.md)
    assert summary["total_duplicate_urls_canonical"] == 2
    # Known duplicate titles: separate resources that share a name (different links),
    # e.g. ReadWorks passages of the same title at different grades (harvest PR #21).
    # Every harvest adds more (24 at 3,098 rows, 47 at 4,152), so the count is not pinned:
    # it stays a small share of the library, and no two of them share a link (checked above).
    assert summary["total_duplicate_titles"] <= 0.02 * len(records)
