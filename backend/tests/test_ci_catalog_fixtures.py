"""Automated CI regression tests for all JSON catalog fixtures.

Wires the offline fixture schema validator into the standard test runner
configuration to assert:
- All discovered JSON catalog fixtures conform strictly to the required schema
- Required fields (id, title, url, tags, level) are present on every entry
- Offline URL formats conform (http, https, almanac-original) with no network calls
- Tag casing conforms strictly to lowercase kebab-case
- Educational levels conform to supported grade bands and levels
- Operates 100% offline without database or network dependencies
- Fails with informative diffs when any fixture entry is malformed or invalid

Running the backend test runner (`pytest`) executes the validator and exits 0
on valid fixtures, failing if a fixture is malformed.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import pytest

# Ensure backend root is on sys.path
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# Import validator and helpers from conftest (standard test runner configuration)
try:
    from tests.conftest import (
        CATALOG_REQUIRED_FIELDS,
        CatalogResourceSchema,
        ResourceFixtureSchema,
        SUPPORTED_LEVELS,
        assert_valid_catalog_entry,
        assert_valid_catalog_fixture_file,
        generate_schema_diff,
        get_all_catalog_fixture_files,
        load_catalog_fixture_file,
        validate_catalog_entry,
        validate_catalog_fixture_file,
        validate_tag_casing,
        validate_url_format,
    )
except ImportError:
    from conftest import (
        CATALOG_REQUIRED_FIELDS,
        CatalogResourceSchema,
        ResourceFixtureSchema,
        SUPPORTED_LEVELS,
        assert_valid_catalog_entry,
        assert_valid_catalog_fixture_file,
        generate_schema_diff,
        get_all_catalog_fixture_files,
        load_catalog_fixture_file,
        validate_catalog_entry,
        validate_catalog_fixture_file,
        validate_tag_casing,
        validate_url_format,
    )

ALL_CATALOG_FIXTURES: list[Path] = get_all_catalog_fixture_files()


# ==============================================================================
# CI REGRESSION SUITE: Full Catalog Fixture Verification
# ==============================================================================


def test_ci_catalog_fixtures_discovered():
    """Verify that catalog fixture files are discovered across tests and data directories."""
    assert len(ALL_CATALOG_FIXTURES) > 0, "No JSON catalog fixture files discovered"
    for fpath in ALL_CATALOG_FIXTURES:
        assert fpath.exists(), f"Fixture file not found: {fpath}"
        assert fpath.stat().st_size > 0, f"Fixture file is empty (0 bytes): {fpath}"


def test_ci_all_catalog_fixtures_regression(
    all_catalog_fixture_files: list[Path],
    assert_catalog_fixture_file_valid,
):
    """Automated CI regression test asserting ALL JSON catalog fixtures conform to schema.

    Runs the offline schema validator across 100% of discovered catalog fixture files.
    Exits 0 on valid fixtures, and asserts zero validation errors across the entire catalog.
    """
    assert len(all_catalog_fixture_files) > 0, "No catalog fixtures provided to test"
    total_entries_validated = 0
    failures: dict[str, list[str]] = {}

    for fixture_file in all_catalog_fixture_files:
        errors, entries = validate_catalog_fixture_file(fixture_file)
        if errors:
            failures[str(fixture_file)] = errors
        assert_catalog_fixture_file_valid(fixture_file)
        total_entries_validated += len(entries)

    assert not failures, f"Schema regression detected across catalog fixtures: {failures}"
    assert total_entries_validated > 0, "Zero entries were validated in catalog fixtures"


@pytest.mark.parametrize(
    "fixture_path",
    ALL_CATALOG_FIXTURES,
    ids=[f.name for f in ALL_CATALOG_FIXTURES],
)
def test_ci_each_catalog_fixture_conforms_to_schema(
    fixture_path: Path,
    assert_catalog_fixture_file_valid,
):
    """Assert that each individual catalog fixture file conforms to schema."""
    entries = assert_catalog_fixture_file_valid(fixture_path)
    assert len(entries) > 0, f"Fixture file '{fixture_path.name}' contains zero entries"


@pytest.mark.parametrize(
    "fixture_path",
    ALL_CATALOG_FIXTURES,
    ids=[f.name for f in ALL_CATALOG_FIXTURES],
)
def test_ci_catalog_fixture_entries_have_required_fields(fixture_path: Path):
    """Assert all entries in each catalog fixture have required fields (id, title, url, tags, level)."""
    entries = load_catalog_fixture_file(fixture_path)
    assert len(entries) > 0

    field_errors: list[str] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            field_errors.append(f"Entry {idx}: Not a dictionary")
            continue

        entry_id = entry.get("id")
        for req_field in CATALOG_REQUIRED_FIELDS:
            if req_field == "url":
                if "url" not in entry and "link" not in entry:
                    field_errors.append(f"Entry {idx} (id={entry_id!r}): Missing 'url'/'link'")
            elif req_field == "level":
                aliases = ("level", "grade_band", "grade_levels", "grade_level", "grade")
                if not any(k in entry for k in aliases):
                    field_errors.append(f"Entry {idx} (id={entry_id!r}): Missing 'level'/'grade_band'")
            elif req_field not in entry:
                field_errors.append(f"Entry {idx} (id={entry_id!r}): Missing '{req_field}'")

    assert not field_errors, (
        f"Missing required fields in '{fixture_path.name}':\n"
        + "\n  * ".join(field_errors)
    )


@pytest.mark.parametrize(
    "fixture_path",
    ALL_CATALOG_FIXTURES,
    ids=[f.name for f in ALL_CATALOG_FIXTURES],
)
def test_ci_catalog_fixture_offline_urls(fixture_path: Path):
    """Assert all URLs in catalog fixtures conform strictly offline to supported schemes."""
    entries = load_catalog_fixture_file(fixture_path)
    url_errors: list[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        url_val = entry.get("url", entry.get("link"))
        try:
            validated = validate_url_format(url_val)
            assert validated == url_val.strip()
        except Exception as exc:
            entry_id = entry.get("id", idx)
            url_errors.append(f"Entry {idx} (id={entry_id!r}, url={url_val!r}): {exc}")

    assert not url_errors, (
        f"URL validation errors in '{fixture_path.name}':\n"
        + "\n  * ".join(url_errors)
    )


@pytest.mark.parametrize(
    "fixture_path",
    ALL_CATALOG_FIXTURES,
    ids=[f.name for f in ALL_CATALOG_FIXTURES],
)
def test_ci_catalog_fixture_normalized_tags(fixture_path: Path):
    """Assert all tags in catalog fixtures conform to lowercase kebab-case."""
    entries = load_catalog_fixture_file(fixture_path)
    tag_errors: list[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        tags = entry.get("tags")
        if not isinstance(tags, list) or len(tags) == 0:
            tag_errors.append(f"Entry {idx}: Missing or empty 'tags' list")
            continue

        for t_idx, tag in enumerate(tags):
            if not validate_tag_casing(tag):
                tag_errors.append(
                    f"Entry {idx} (id={entry.get('id')!r}): Tag at index {t_idx} '{tag}' is not kebab-case"
                )

    assert not tag_errors, (
        f"Tag casing errors in '{fixture_path.name}':\n"
        + "\n  * ".join(tag_errors)
    )


@pytest.mark.parametrize(
    "fixture_path",
    ALL_CATALOG_FIXTURES,
    ids=[f.name for f in ALL_CATALOG_FIXTURES],
)
def test_ci_catalog_fixture_educational_levels(fixture_path: Path):
    """Assert all educational levels conform to supported grade bands and levels."""
    entries = load_catalog_fixture_file(fixture_path)
    level_errors: list[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        level_val = None
        for alias in ("level", "grade_band", "grade_levels", "grade_level", "grade"):
            if alias in entry:
                level_val = entry[alias]
                break

        if level_val is None:
            level_errors.append(f"Entry {idx}: Missing level/grade_band")
        elif isinstance(level_val, list):
            for item in level_val:
                if str(item).strip() not in SUPPORTED_LEVELS:
                    level_errors.append(f"Entry {idx}: Unsupported level '{item}' in list {level_val}")
        elif str(level_val).strip() not in SUPPORTED_LEVELS:
            level_errors.append(f"Entry {idx}: Unsupported level '{level_val}'")

    assert not level_errors, (
        f"Educational level errors in '{fixture_path.name}':\n"
        + "\n  * ".join(level_errors)
    )


# ==============================================================================
# REGRESSION FAILURE TESTS: Verifies validator rejects malformed fixtures
# ==============================================================================


def test_ci_regression_missing_fields_fails_with_informative_diff(assert_catalog_entry_valid):
    """Assert that missing required fields causes validation failure with an informative diff."""
    base_valid = {
        "id": 9999,
        "title": "Valid Chemistry Lab",
        "url": "https://example.edu/chem/lab",
        "tags": ["chemistry", "science"],
        "level": "9-12",
    }

    for req in CATALOG_REQUIRED_FIELDS:
        malformed = {k: v for k, v in base_valid.items() if k != req}
        errors = validate_catalog_entry(malformed)
        assert len(errors) > 0, f"Expected validation failure when omitting '{req}'"

        with pytest.raises(AssertionError) as exc_info:
            assert_catalog_entry_valid(malformed)

        err_text = str(exc_info.value)
        assert "Informative Diff:" in err_text
        assert req in err_text.lower()


def test_ci_regression_invalid_url_fails_with_informative_diff(assert_catalog_entry_valid):
    """Assert that invalid URL formats cause validation failure with an informative diff."""
    base_valid = {
        "id": 9998,
        "title": "Resource with Malformed URL",
        "tags": ["science"],
        "level": "6-8",
    }

    bad_urls = [
        "not-a-url",
        "ftp://example.com/file",
        "https://",
        "https://example .com/spaces",
        "javascript:alert(1)",
        "almanac-original:// with spaces",
        "",
        None,
    ]

    for bad_url in bad_urls:
        malformed = dict(base_valid, url=bad_url)
        errors = validate_catalog_entry(malformed)
        assert len(errors) > 0, f"Expected validation failure for bad URL: {bad_url!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_catalog_entry_valid(malformed)

        err_text = str(exc_info.value)
        assert "Informative Diff:" in err_text
        assert "url" in err_text.lower()


def test_ci_regression_invalid_tags_fails_with_informative_diff(assert_catalog_entry_valid):
    """Assert that empty or non-kebab-case tags cause validation failure."""
    base_valid = {
        "id": 9997,
        "title": "Resource with Invalid Tags",
        "url": "https://example.org/resource",
        "level": "3-5",
    }

    bad_tag_lists = [
        [],
        None,
        ["Uppercase-Tag"],
        ["has spaces in tag"],
        ["has_underscores"],
        [""],
        [123],
    ]

    for bad_tags in bad_tag_lists:
        malformed = dict(base_valid, tags=bad_tags)
        # Check against entry validation or pydantic model
        with pytest.raises((AssertionError, Exception)):
            assert_catalog_entry_valid(malformed)


def test_ci_regression_invalid_level_fails_with_informative_diff(assert_catalog_entry_valid):
    """Assert that unsupported educational levels cause validation failure."""
    base_valid = {
        "id": 9996,
        "title": "Resource with Invalid Level",
        "url": "https://example.org/resource",
        "tags": ["testing"],
    }

    bad_levels = [
        "Grade 99",
        "Middle School",
        "Elementary",
        "K-16",
        "",
        None,
        123,
    ]

    for bad_level in bad_levels:
        malformed = dict(base_valid, level=bad_level)
        with pytest.raises(AssertionError) as exc_info:
            assert_catalog_entry_valid(malformed)
        assert "level" in str(exc_info.value).lower()


def test_ci_regression_malformed_fixture_file_fails(tmp_path: Path):
    """Assert that a fixture file containing a malformed resource fails validation."""
    malformed_data = [
        {
            "id": 1,
            "title": "Good Resource",
            "url": "https://example.org/good",
            "tags": ["good-tag"],
            "level": "K-2",
        },
        {
            "id": 2,
            "title": "Malformed Resource Missing URL",
            # Missing url
            "tags": ["broken"],
            "level": "K-2",
        },
    ]

    bad_file = tmp_path / "malformed_catalog_fixture.json"
    bad_file.write_text(json.dumps(malformed_data, indent=2), encoding="utf-8")

    errors, entries = validate_catalog_fixture_file(bad_file)
    assert len(errors) > 0, "Expected validate_catalog_fixture_file to report errors"
    assert any("url" in err.lower() for err in errors)

    with pytest.raises(AssertionError) as exc_info:
        assert_valid_catalog_fixture_file(bad_file)

    err_text = str(exc_info.value)
    assert "Schema validation failed" in err_text
    assert "Informative Diffs:" in err_text


def test_ci_regression_corrupted_json_syntax_fails(tmp_path: Path):
    """Assert that a syntactically corrupted JSON file fails loading and validation."""
    corrupted_file = tmp_path / "corrupted_syntax.json"
    corrupted_file.write_text("{ unquoted_key: 123, broken syntax... ", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        load_catalog_fixture_file(corrupted_file)
    assert "Malformed JSON syntax" in str(exc_info.value)

    errors, entries = validate_catalog_fixture_file(corrupted_file)
    assert len(errors) > 0
    assert "Failed to load fixture file" in errors[0]
