"""Automated schema regression tests for catalog JSON fixtures.

Executes the offline JSON fixture validator across all catalog fixtures to assert:
- All fixture files contain required fields (id, title, url, tags)
- All fixture entries have valid URL formats (offline: http, https, almanac-original)
- All tags are normalized to lowercase kebab-case
- 100% of discovered catalog fixture files conform to ResourceFixtureSchema

Runs completely offline without network requests or persistent database access.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any
import urllib.parse

import pytest

# Ensure backend root is on sys.path so app imports work consistently
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

try:
    from tests.test_fixture_schema import (
        HTTP_URL_REGEX,
        ORIGINAL_URL_REGEX,
        REQUIRED_FIELDS,
        TAG_KEBAB_REGEX,
        ResourceFixtureSchema,
        assert_valid_fixture_entry,
        assert_valid_fixture_file,
        find_all_fixture_files,
        generate_fixture_diff,
        get_fixture_directories,
        load_fixture_file,
        validate_fixture_entry,
        validate_fixture_file,
        validate_tag_casing,
        validate_url_format,
    )
except ImportError:
    from test_fixture_schema import (
        HTTP_URL_REGEX,
        ORIGINAL_URL_REGEX,
        REQUIRED_FIELDS,
        TAG_KEBAB_REGEX,
        ResourceFixtureSchema,
        assert_valid_fixture_entry,
        assert_valid_fixture_file,
        find_all_fixture_files,
        generate_fixture_diff,
        get_fixture_directories,
        load_fixture_file,
        validate_fixture_entry,
        validate_fixture_file,
        validate_tag_casing,
        validate_url_format,
    )

try:
    from scripts.normalize_tags import normalize_tags, to_kebab_case
except ImportError:
    try:
        from backend.scripts.normalize_tags import normalize_tags, to_kebab_case
    except ImportError:
        def to_kebab_case(tag: str) -> str:
            if not isinstance(tag, str):
                return ""
            s = tag.strip()
            if not s:
                return ""
            s = re.sub(r"([a-z])([A-Z])", r"\1-\2", s)
            s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", s)
            s = re.sub(r"[^a-zA-Z0-9]+", "-", s)
            return s.strip("-").lower()

        def normalize_tags(tags: list[str]) -> list[str]:
            seen: set[str] = set()
            result: list[str] = []
            for t in tags:
                norm = to_kebab_case(t)
                if norm and norm not in seen:
                    seen.add(norm)
                    result.append(norm)
            result.sort()
            return result

# Core required fields specified by the schema regression brief
CATALOG_REQUIRED_FIELDS = ("id", "title", "url", "tags")


def get_catalog_fixture_files() -> list[Path]:
    """Discover all catalog fixture JSON files across known fixture directories.

    Scans:
    - backend/tests/fixtures/*.json
    - backend/data/fixtures/*.json
    - backend/data/*.json (excluding non-resource metadata)
    """
    discovered: list[Path] = []
    seen_paths: set[Path] = set()

    search_dirs = [
        _TESTS_DIR / "fixtures",
        _BACKEND_DIR / "data" / "fixtures",
        _BACKEND_DIR / "data",
    ]

    for sdir in search_dirs:
        if sdir.exists() and sdir.is_dir():
            for f in sorted(sdir.glob("*.json")):
                resolved = f.resolve()
                if resolved not in seen_paths and not f.name.startswith("."):
                    # Exclude non-fixture metadata files if any
                    if f.name in ("link-status.json", "vercel.json"):
                        continue
                    seen_paths.add(resolved)
                    discovered.append(f)

    return discovered


CATALOG_FIXTURE_FILES = get_catalog_fixture_files()


# ==============================================================================
# PYTEST TEST SUITE: Catalog Fixture Schema Regression Tests
# ==============================================================================


def test_catalog_fixture_files_discovered():
    """Verify that catalog fixture files are discovered and not empty."""
    assert len(CATALOG_FIXTURE_FILES) > 0, "No catalog fixture JSON files discovered"
    for fpath in CATALOG_FIXTURE_FILES:
        assert fpath.exists(), f"Fixture file does not exist: {fpath}"
        assert fpath.stat().st_size > 0, f"Fixture file is empty (0 bytes): {fpath}"


@pytest.mark.parametrize(
    "fixture_path",
    CATALOG_FIXTURE_FILES,
    ids=[f.name for f in CATALOG_FIXTURE_FILES],
)
def test_catalog_fixture_file_execution(fixture_path: Path):
    """Execute the newly added offline JSON fixture validator on each catalog fixture file.

    Asserts that:
    - The file loads cleanly into resource entries
    - validate_fixture_file returns zero errors
    - assert_valid_fixture_file succeeds without raising AssertionError
    """
    errors, entries = validate_fixture_file(fixture_path)
    assert not errors, (
        f"Validation failed on catalog fixture '{fixture_path.name}':\n"
        + "\n  * ".join(errors)
    )
    assert len(entries) > 0, f"No entries found in catalog fixture file '{fixture_path.name}'"
    validated_entries = assert_valid_fixture_file(fixture_path)
    assert len(validated_entries) == len(entries)


@pytest.mark.parametrize(
    "fixture_path",
    CATALOG_FIXTURE_FILES,
    ids=[f.name for f in CATALOG_FIXTURE_FILES],
)
def test_catalog_fixture_required_fields(fixture_path: Path):
    """Assert that every entry in all catalog fixture files contains required fields.

    Enforces required fields:
    - id: positive int or non-empty string identifier
    - title: non-empty string
    - url: non-empty URL string (or alias 'link')
    - tags: non-empty list of non-empty strings
    """
    entries = load_fixture_file(fixture_path)
    assert len(entries) > 0, f"No entries in fixture {fixture_path.name}"

    failures: list[str] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            failures.append(f"Entry {idx}: Not a dictionary ({type(entry).__name__})")
            continue

        entry_id = entry.get("id")
        for field in CATALOG_REQUIRED_FIELDS:
            if field == "url":
                if "url" not in entry and "link" not in entry:
                    failures.append(f"Entry {idx} (id={entry_id!r}): Missing required field 'url'/'link'")
                else:
                    url_val = entry.get("url", entry.get("link"))
                    if not isinstance(url_val, str) or not url_val.strip():
                        failures.append(f"Entry {idx} (id={entry_id!r}): Empty or invalid 'url'/'link'")
            elif field not in entry:
                failures.append(f"Entry {idx} (id={entry_id!r}): Missing required field '{field}'")
            elif entry[field] is None:
                failures.append(f"Entry {idx} (id={entry_id!r}): Field '{field}' is null/None")
            elif isinstance(entry[field], str) and not entry[field].strip():
                failures.append(f"Entry {idx} (id={entry_id!r}): Field '{field}' is empty string")
            elif field == "tags":
                if not isinstance(entry["tags"], list):
                    failures.append(f"Entry {idx} (id={entry_id!r}): Field 'tags' must be a list")
                elif len(entry["tags"]) == 0:
                    failures.append(f"Entry {idx} (id={entry_id!r}): Field 'tags' list is empty")
                else:
                    for t_idx, tag in enumerate(entry["tags"]):
                        if not isinstance(tag, str) or not tag.strip():
                            failures.append(
                                f"Entry {idx} (id={entry_id!r}): Field 'tags' item at index {t_idx} is empty or not string"
                            )

    assert not failures, (
        f"Missing or invalid required fields in catalog fixture '{fixture_path.name}':\n"
        + "\n  * ".join(failures)
    )


@pytest.mark.parametrize(
    "fixture_path",
    CATALOG_FIXTURE_FILES,
    ids=[f.name for f in CATALOG_FIXTURE_FILES],
)
def test_catalog_fixture_valid_url_formats(fixture_path: Path):
    """Assert that all URLs in catalog fixtures conform to valid URL formats.

    Enforces:
    - Supported scheme: 'http', 'https', or 'almanac-original'
    - Valid host/netloc (no missing domain)
    - No whitespace within URL
    - Conforms completely offline via validate_url_format
    """
    entries = load_fixture_file(fixture_path)
    url_failures: list[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get("id", idx)
        raw_url = entry.get("url", entry.get("link"))

        try:
            validated = validate_url_format(raw_url)
            assert validated == raw_url.strip()
        except Exception as exc:
            url_failures.append(f"Entry {idx} (id={entry_id!r}, url={raw_url!r}): {str(exc)}")

    assert not url_failures, (
        f"Invalid URL formats found in catalog fixture '{fixture_path.name}':\n"
        + "\n  * ".join(url_failures)
    )


@pytest.mark.parametrize(
    "fixture_path",
    CATALOG_FIXTURE_FILES,
    ids=[f.name for f in CATALOG_FIXTURE_FILES],
)
def test_catalog_fixture_normalized_tags(fixture_path: Path):
    """Assert that all tags in catalog fixtures are normalized to lowercase kebab-case.

    Enforces:
    - Lowercase alphanumeric characters separated by single hyphens
    - No uppercase letters (e.g. 'Math', 'K-12 Math')
    - No whitespace or underscores (e.g. 'science experiments', 'science_experiments')
    - Matches TAG_KEBAB_REGEX and validate_tag_casing
    - Exact match with to_kebab_case(tag)
    """
    entries = load_fixture_file(fixture_path)
    tag_failures: list[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get("id", idx)
        tags = entry.get("tags")
        if not isinstance(tags, list):
            tag_failures.append(f"Entry {idx} (id={entry_id!r}): tags is not a list: {tags!r}")
            continue

        for t_idx, tag in enumerate(tags):
            if not isinstance(tag, str):
                tag_failures.append(
                    f"Entry {idx} (id={entry_id!r}): tag at index {t_idx} is not string: {tag!r}"
                )
                continue

            if not validate_tag_casing(tag):
                expected = to_kebab_case(tag)
                tag_failures.append(
                    f"Entry {idx} (id={entry_id!r}): tag '{tag}' is not normalized lowercase kebab-case "
                    f"(expected '{expected}')"
                )

            # Strict regex confirmation
            if not TAG_KEBAB_REGEX.match(tag):
                tag_failures.append(
                    f"Entry {idx} (id={entry_id!r}): tag '{tag}' fails regex pattern {TAG_KEBAB_REGEX.pattern}"
                )

    assert not tag_failures, (
        f"Unnormalized tags found in catalog fixture '{fixture_path.name}':\n"
        + "\n  * ".join(tag_failures)
    )


def test_catalog_fixtures_complete_schema_regression_suite():
    """Batch execute the offline JSON fixture validator across all catalog fixture files.

    Asserts zero schema regression failures across all discovered catalog fixtures.
    """
    all_files = get_catalog_fixture_files()
    assert len(all_files) > 0, "No catalog fixture files found"

    failures: dict[str, list[str]] = {}
    total_entries_checked = 0

    for fixture_file in all_files:
        errors, entries = validate_fixture_file(fixture_file)
        total_entries_checked += len(entries)
        if errors:
            failures[str(fixture_file)] = errors
        assert_valid_fixture_file(fixture_file)

    assert total_entries_checked > 0, "Zero entries validated across catalog fixtures"
    assert not failures, f"Schema regression detected across catalog fixtures: {failures}"


# ==============================================================================
# REGRESSION FAILURE SCENARIO TESTS: Asserts validator rejects invalid inputs
# ==============================================================================


def test_regression_missing_required_fields_fails_with_diff():
    """Assert that missing any required field (id, title, url, tags) triggers informative diff."""
    base_valid_entry = {
        "id": 500,
        "title": "Geometry Lab",
        "url": "https://example.com/math/geom",
        "tags": ["math", "geometry"],
        "grade": "3-5",
        "description": "Hands-on geometry manipulatives lab.",
    }

    for req_field in CATALOG_REQUIRED_FIELDS:
        malformed = {k: v for k, v in base_valid_entry.items() if k != req_field}
        errors = validate_fixture_entry(malformed)
        assert any(req_field in err.lower() for err in errors), (
            f"Expected error for omitted '{req_field}', got: {errors}"
        )

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        err_msg = str(exc_info.value)
        assert "Informative Diff:" in err_msg
        assert f"[-] {req_field}: <MISSING FROM FIXTURE>" in err_msg


def test_regression_invalid_url_formats_fails_with_diff():
    """Assert that invalid URL formats fail validation with informative diffs."""
    base = {
        "id": 501,
        "title": "Science Resource",
        "tags": ["science", "lab"],
        "grade": "6-8",
        "description": "Middle school science lab.",
    }

    invalid_urls = [
        "not-a-url",
        "ftp://example.com/file",
        "https://",
        "https://example .com/spaces in url",
        "javascript:alert(1)",
        "almanac-original:// bad-spaces",
        "",
        None,
    ]

    for bad_url in invalid_urls:
        malformed = dict(base, url=bad_url)
        errors = validate_fixture_entry(malformed)
        assert any("url" in e.lower() for e in errors), f"Expected URL error for {bad_url!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "url" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_regression_unnormalized_tag_casing_fails_with_diff():
    """Assert that unnormalized tags (non-kebab-case) fail validation."""
    base = {
        "id": 502,
        "title": "History Resource",
        "url": "https://example.com/history",
        "grade": "9-12",
        "description": "High school history lesson.",
    }

    unnormalized_tag_sets = [
        ["Math"],
        ["K-12 Math"],
        ["Science Experiments"],
        ["science_experiments"],
        ["CamelCaseTag"],
        ["UPPERCASE"],
        ["3D-Printing"],
        ["history", "BadTagCasing"],
    ]

    for bad_tags in unnormalized_tag_sets:
        malformed = dict(base, tags=bad_tags)
        errors = validate_fixture_entry(malformed)
        assert any("casing" in e.lower() or "tags" in e.lower() for e in errors), (
            f"Expected tag casing error for {bad_tags!r}"
        )

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "casing" in str(exc_info.value).lower() or "kebab-case" in str(exc_info.value).lower()


def test_regression_empty_tags_list_fails_with_diff():
    """Assert that an empty tags list fails validation with informative diff."""
    entry = {
        "id": 503,
        "title": "Resource Without Tags",
        "url": "https://example.com/notags",
        "tags": [],
        "grade": "All",
        "description": "Resource with empty tags list.",
    }
    errors = validate_fixture_entry(entry)
    assert any("tags" in e.lower() for e in errors)

    with pytest.raises(AssertionError) as exc_info:
        assert_valid_fixture_entry(entry)
    assert "tags" in str(exc_info.value).lower()
    assert "Informative Diff:" in str(exc_info.value)


def test_regression_non_dict_entry_fails_with_diff():
    """Assert that non-dict entries fail validation with informative diff."""
    for invalid_entry in ("just a string", 12345, ["list", "of", "items"], None):
        errors = validate_fixture_entry(invalid_entry)
        assert any("object (dict)" in e.lower() for e in errors)

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(invalid_entry)
        assert "Expected entry type: dict" in str(exc_info.value)


def test_regression_pydantic_schema_direct_model_validation():
    """Verify that ResourceFixtureSchema model enforces required fields and aliases."""
    # Aliased url as 'link'
    entry_data = {
        "id": "fixture-entry-01",
        "title": "Pydantic Validated Resource",
        "link": "https://example.org/resource",
        "tags": ["testing", "pydantic", "schema-validation"],
        "grade_band": "All",
        "description": "Comprehensive schema regression test resource entry.",
    }
    model = ResourceFixtureSchema(**entry_data)
    assert model.id == "fixture-entry-01"
    assert model.url == "https://example.org/resource"
    assert model.tags == ["testing", "pydantic", "schema-validation"]
    assert model.grade == "All"
    assert model.description == "Comprehensive schema regression test resource entry."
