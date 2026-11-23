"""Offline pytest validation suite for JSON resource fixtures.

Validates all JSON resource fixture files in backend/data/ against the fixture schema,
ensuring that:
- Required keys are present: id, title, url, tags, format
- URLs are valid non-empty strings
- Tags are formatted as arrays (lists) of strings
- Clear, descriptive assertion errors are raised on malformed entries or invalid files
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

# Ensure backend root is on sys.path so app imports work consistently
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

DATA_DIR = _BACKEND_DIR / "data"

REQUIRED_KEYS = ("id", "title", "url", "tags", "format")


class ResourceFixtureSchema(BaseModel):
    """Pydantic model schema for validating offline resource fixture entries.

    Required fields:
    - id: integer or non-empty string identifier
    - title: non-empty string title
    - url: non-empty string URL
    - tags: array (list) of strings
    - format: non-empty string format specification
    """

    id: int | str
    title: str
    url: str
    tags: list[str]
    format: str

    model_config = ConfigDict(extra="allow")

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: Any) -> int | str:
        if v is None:
            raise ValueError("Field 'id' cannot be null/None")
        if isinstance(v, str):
            if not v.strip():
                raise ValueError("Field 'id' cannot be empty or whitespace")
            return v.strip()
        if isinstance(v, int):
            return v
        raise ValueError(f"Field 'id' must be an integer or non-empty string, got {type(v).__name__}")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError(f"Field 'title' must be a string, got {type(v).__name__}")
        if not v.strip():
            raise ValueError("Field 'title' cannot be empty or whitespace")
        return v

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError(f"Field 'url' must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'url' cannot be empty or whitespace")
        return v_stripped

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v: Any) -> list[str]:
        if not isinstance(v, list):
            raise ValueError(f"Field 'tags' must be an array (list) of strings, got {type(v).__name__}")
        for i, tag in enumerate(v):
            if not isinstance(tag, str):
                raise ValueError(
                    f"Field 'tags' item at index {i} must be a string, got {type(tag).__name__} ({tag!r})"
                )
        return v

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError(f"Field 'format' must be a string, got {type(v).__name__}")
        if not v.strip():
            raise ValueError("Field 'format' cannot be empty or whitespace")
        return v


def validate_fixture_entry(
    entry: Any,
    index: int | None = None,
    file_path: str | Path = "",
) -> list[str]:
    """Validate a single resource entry dict against required schema rules.

    Returns a list of descriptive error strings, or an empty list if valid.
    """
    errors: list[str] = []

    if not isinstance(entry, dict):
        errors.append(f"Entry must be a JSON object (dict), got {type(entry).__name__}: {entry!r}")
        return errors

    # 1. Assert required keys exist
    missing_keys = [k for k in REQUIRED_KEYS if k not in entry]
    if missing_keys:
        errors.append(f"Missing required key(s): {', '.join(missing_keys)}")

    # 2. Check id
    if "id" in entry:
        id_val = entry["id"]
        if id_val is None:
            errors.append("Field 'id' cannot be null/None")
        elif isinstance(id_val, str):
            if not id_val.strip():
                errors.append("Field 'id' cannot be empty or whitespace")
        elif not isinstance(id_val, int):
            errors.append(f"Field 'id' must be an integer or non-empty string, got {type(id_val).__name__}")

    # 3. Check title
    if "title" in entry:
        title_val = entry["title"]
        if not isinstance(title_val, str):
            errors.append(f"Field 'title' must be a string, got {type(title_val).__name__}")
        elif not title_val.strip():
            errors.append("Field 'title' cannot be empty or whitespace")

    # 4. Check url (must be non-empty string)
    if "url" in entry:
        url_val = entry["url"]
        if not isinstance(url_val, str):
            errors.append(f"Field 'url' must be a non-empty string, got {type(url_val).__name__}")
        elif not url_val.strip():
            errors.append("Field 'url' cannot be empty or whitespace")

    # 5. Check tags (must be an array of strings)
    if "tags" in entry:
        tags_val = entry["tags"]
        if not isinstance(tags_val, list):
            errors.append(f"Field 'tags' must be an array (list) of strings, got {type(tags_val).__name__}")
        else:
            non_strings = [
                f"index {idx}: {type(item).__name__} ({item!r})"
                for idx, item in enumerate(tags_val)
                if not isinstance(item, str)
            ]
            if non_strings:
                errors.append(
                    f"Field 'tags' contains non-string items: {', '.join(non_strings)}"
                )

    # 6. Check format
    if "format" in entry:
        format_val = entry["format"]
        if not isinstance(format_val, str):
            errors.append(f"Field 'format' must be a string, got {type(format_val).__name__}")
        elif not format_val.strip():
            errors.append("Field 'format' cannot be empty or whitespace")

    return errors


def assert_valid_fixture_entry(
    entry: Any,
    index: int | None = None,
    file_path: str | Path = "",
) -> None:
    """Assert that a fixture entry is valid according to schema rules.

    Raises AssertionError with descriptive details if malformed.
    """
    errors = validate_fixture_entry(entry, index=index, file_path=file_path)
    if errors:
        loc = f"Entry {index}" if index is not None else "Entry"
        if file_path:
            loc = f"[{file_path}] {loc}"
        id_info = f" (id={entry.get('id')!r})" if isinstance(entry, dict) and "id" in entry else ""
        details = "\n  - ".join(errors)
        raise AssertionError(f"Fixture entry schema validation failed for {loc}{id_info}:\n  - {details}")


def load_fixture_file(file_path: Path | str) -> list[dict[str, Any]]:
    """Load JSON resource entries from a fixture file.

    Supports either a JSON array of objects or an object with a 'resources' array.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Fixture file not found: {path}")

    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON syntax in fixture file '{path}': {exc}") from exc

    if isinstance(data, list):
        return data
    elif isinstance(data, dict):
        if "resources" in data and isinstance(data["resources"], list):
            return data["resources"]
        # If single resource dict
        if any(k in data for k in REQUIRED_KEYS):
            return [data]
        raise ValueError(
            f"Unexpected JSON object format in fixture file '{path}': expected array of resources or object with 'resources' key"
        )
    else:
        raise ValueError(
            f"Unexpected top-level JSON data type in fixture file '{path}': expected array or object, got {type(data).__name__}"
        )


def validate_fixture_file(file_path: Path | str) -> tuple[list[str], list[dict[str, Any]]]:
    """Validate all resource entries in a fixture file.

    Returns a tuple of (errors_list, parsed_entries).
    """
    path = Path(file_path)
    all_errors: list[str] = []

    try:
        entries = load_fixture_file(path)
    except Exception as exc:
        all_errors.append(f"Failed to load fixture file '{path.name}': {str(exc)}")
        return all_errors, []

    for idx, entry in enumerate(entries):
        entry_errors = validate_fixture_entry(entry, index=idx, file_path=path.name)
        for err in entry_errors:
            id_val = entry.get("id") if isinstance(entry, dict) else "<non-dict>"
            all_errors.append(f"[{path.name}] Entry {idx} (id={id_val!r}): {err}")

    return all_errors, entries


def assert_valid_fixture_file(file_path: Path | str) -> list[dict[str, Any]]:
    """Assert all entries in a fixture file conform to the required schema.

    Raises AssertionError with descriptive report if any violations are found.
    """
    errors, entries = validate_fixture_file(file_path)
    if errors:
        report = "\n  * ".join(errors)
        raise AssertionError(
            f"Schema validation failed for fixture file '{file_path}':\n  * {report}"
        )
    return entries


def validate_all_data_fixtures(data_dir: Path | str | None = None) -> dict[str, list[str]]:
    """Scan data_dir (defaulting to backend/data) and validate all .json files.

    Returns a mapping of {file_path: [error_messages]}.
    """
    target_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    results: dict[str, list[str]] = {}
    if not target_dir.exists():
        return results

    for json_file in sorted(target_dir.glob("*.json")):
        errors, _ = validate_fixture_file(json_file)
        if errors:
            results[str(json_file)] = errors
    return results


# ==============================================================================
# PYTEST TEST SUITE
# ==============================================================================


def test_existing_fixture_files_in_backend_data():
    """Validate all existing JSON resource files in backend/data/.

    Scans backend/data/ for all *.json files and validates each entry against
    the required fixture schema (id, title, url, tags, format).
    """
    assert DATA_DIR.exists(), f"Backend data directory does not exist: {DATA_DIR}"
    json_files = sorted(DATA_DIR.glob("*.json"))

    failures: dict[str, list[str]] = {}
    total_entries = 0

    for jfile in json_files:
        errors, entries = validate_fixture_file(jfile)
        total_entries += len(entries)
        if errors:
            failures[str(jfile)] = errors

    if failures:
        report_lines = [f"\n{'='*70}", "FIXTURE SCHEMA VALIDATION FAILED IN backend/data/:"]
        for fpath, errs in failures.items():
            report_lines.append(f"\nFile: {fpath} ({len(errs)} issues)")
            for e in errs:
                report_lines.append(f"  * {e}")
        report_lines.append(f"{'='*70}\n")
        pytest.fail("\n".join(report_lines))


def test_valid_mock_entries():
    """Verify that conforming mock resource entries pass schema validation."""
    valid_entries = [
        {
            "id": 1,
            "title": "Introduction to Fractions",
            "url": "https://example.com/math/fractions",
            "tags": ["math", "fractions", "grade-3"],
            "format": "interactive",
        },
        {
            "id": "res-solar-system",
            "title": "Solar System 3D Model",
            "url": "https://example.org/science/space",
            "tags": [],
            "format": "simulation",
            "description": "Interactive planetary orbits",
        },
        {
            "id": 105,
            "title": "Civil Rights Movement Timeline",
            "url": "almanac-original://social-studies/civil-rights",
            "tags": ["history", "civil-rights", "primary-sources"],
            "format": "lesson",
            "subject": "Social Studies",
        },
    ]

    for idx, entry in enumerate(valid_entries):
        errors = validate_fixture_entry(entry, index=idx)
        assert not errors, f"Conforming entry failed validation: {errors}"
        # Assert via assertion helper
        assert_valid_fixture_entry(entry, index=idx)
        # Assert via Pydantic model
        schema_model = ResourceFixtureSchema(**entry)
        assert schema_model.id == entry["id"]
        assert schema_model.url == entry["url"]


def test_malformed_missing_required_keys():
    """Assert validation fails with descriptive error when required keys are missing."""
    base_entry = {
        "id": 1,
        "title": "Valid Title",
        "url": "https://example.com/resource",
        "tags": ["sample"],
        "format": "lesson",
    }

    for req_key in REQUIRED_KEYS:
        malformed = {k: v for k, v in base_entry.items() if k != req_key}
        errors = validate_fixture_entry(malformed)
        assert any(
            req_key in err for err in errors
        ), f"Expected missing key error for '{req_key}', got: {errors}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "Missing required key" in str(exc_info.value)
        assert req_key in str(exc_info.value)

    # Completely empty entry
    empty_errors = validate_fixture_entry({})
    assert len(empty_errors) > 0
    assert any("Missing required key(s)" in e for e in empty_errors)
    with pytest.raises(AssertionError):
        assert_valid_fixture_entry({})


def test_malformed_empty_or_non_string_url():
    """Assert validation fails when URL is empty, whitespace, or not a string."""
    base = {
        "id": 1,
        "title": "Resource Title",
        "tags": ["tag"],
        "format": "video",
    }

    # Empty string
    err_empty = validate_fixture_entry(dict(base, url=""))
    assert any("url" in e.lower() and "empty" in e.lower() for e in err_empty)
    with pytest.raises(AssertionError) as exc_info:
        assert_valid_fixture_entry(dict(base, url=""))
    assert "url" in str(exc_info.value).lower()

    # Whitespace-only string
    err_ws = validate_fixture_entry(dict(base, url="   \t\n  "))
    assert any("url" in e.lower() and "empty" in e.lower() for e in err_ws)
    with pytest.raises(AssertionError):
        assert_valid_fixture_entry(dict(base, url="   "))

    # Non-string URL types
    invalid_url_types = [
        None,
        12345,
        ["https://example.com"],
        {"link": "https://example.com"},
        True,
    ]
    for bad_url in invalid_url_types:
        errors = validate_fixture_entry(dict(base, url=bad_url))
        assert any(
            "url" in e.lower() for e in errors
        ), f"Expected URL type error for {bad_url!r}, got: {errors}"
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(dict(base, url=bad_url))


def test_malformed_tags_not_an_array_of_strings():
    """Assert validation fails when tags is not a list or contains non-string items."""
    base = {
        "id": 1,
        "title": "Resource Title",
        "url": "https://example.com/test",
        "format": "interactive",
    }

    # Non-list tag types
    invalid_tag_types = [
        "math, science",  # CSV string instead of array
        None,
        100,
        {"tag1": "math"},
        False,
    ]
    for bad_tags in invalid_tag_types:
        errors = validate_fixture_entry(dict(base, tags=bad_tags))
        assert any(
            "tags" in e.lower() and "array" in e.lower() for e in errors
        ), f"Expected array error for tags={bad_tags!r}, got: {errors}"
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(dict(base, tags=bad_tags))

    # Array with non-string elements
    invalid_elements = [
        [1, 2, 3],
        ["valid-tag", 42, "another-tag"],
        ["math", None],
        ["science", ["nested-list"]],
        [{"name": "tag"}],
    ]
    for bad_elements in invalid_elements:
        errors = validate_fixture_entry(dict(base, tags=bad_elements))
        assert any(
            "non-string" in e.lower() or "must be a string" in e.lower() for e in errors
        ), f"Expected non-string element error for tags={bad_elements!r}, got: {errors}"
        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(dict(base, tags=bad_elements))
        assert "tags" in str(exc_info.value).lower()


def test_malformed_id_and_title_and_format():
    """Assert validation fails when id, title, or format are invalid or empty."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/item",
        "tags": ["tag"],
        "format": "video",
    }

    # Invalid ID
    for bad_id in (None, "", "   ", [1], {"id": 1}):
        errors = validate_fixture_entry(dict(base, id=bad_id))
        assert any("id" in e.lower() for e in errors), f"Expected ID error for {bad_id!r}"
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(dict(base, id=bad_id))

    # Invalid Title
    for bad_title in (None, "", "   ", 12345, ["Title"]):
        errors = validate_fixture_entry(dict(base, title=bad_title))
        assert any("title" in e.lower() for e in errors), f"Expected title error for {bad_title!r}"
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(dict(base, title=bad_title))

    # Invalid Format
    for bad_fmt in (None, "", "   ", 999, ["format"]):
        errors = validate_fixture_entry(dict(base, format=bad_fmt))
        assert any("format" in e.lower() for e in errors), f"Expected format error for {bad_fmt!r}"
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(dict(base, format=bad_fmt))


def test_malformed_entry_non_dict_object():
    """Assert validation fails when entry itself is not a dictionary."""
    non_dicts = ["string-entry", 123, ["list", "of", "items"], None]
    for non_dict in non_dicts:
        errors = validate_fixture_entry(non_dict)
        assert any("object (dict)" in e.lower() for e in errors)
        with pytest.raises(AssertionError):
            assert_valid_fixture_entry(non_dict)


def test_fixture_file_validation_with_temp_files(tmp_path: Path):
    """Verify loading and validating JSON fixture files with valid and invalid entries."""
    # 1. Valid array format
    valid_file = tmp_path / "valid_fixtures.json"
    valid_file.write_text(
        json.dumps(
            [
                {
                    "id": 101,
                    "title": "Hands-on Chemistry Lab",
                    "url": "https://example.edu/chem/lab",
                    "tags": ["chemistry", "lab", "hands-on"],
                    "format": "activity",
                },
                {
                    "id": "geo-map-quiz",
                    "title": "Interactive Geography Map",
                    "url": "https://example.org/geo/quiz",
                    "tags": ["geography", "maps"],
                    "format": "quiz",
                },
            ]
        ),
        encoding="utf-8",
    )
    entries = assert_valid_fixture_file(valid_file)
    assert len(entries) == 2

    # 2. Valid dictionary with 'resources' key
    valid_dict_file = tmp_path / "resources_dict.json"
    valid_dict_file.write_text(
        json.dumps(
            {
                "resources": [
                    {
                        "id": 202,
                        "title": "Poetry Workshop",
                        "url": "https://example.org/english/poetry",
                        "tags": ["english", "poetry"],
                        "format": "lesson",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    dict_entries = assert_valid_fixture_file(valid_dict_file)
    assert len(dict_entries) == 1

    # 3. Malformed entries file
    malformed_file = tmp_path / "malformed_fixtures.json"
    malformed_file.write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "title": "Missing URL and Tags",
                    "format": "video",
                },
                {
                    "id": 2,
                    "title": "Bad Tags and Empty URL",
                    "url": "   ",
                    "tags": "not-a-list",
                    "format": "activity",
                },
            ]
        ),
        encoding="utf-8",
    )
    errors, loaded = validate_fixture_file(malformed_file)
    assert len(errors) >= 3
    assert len(loaded) == 2

    with pytest.raises(AssertionError) as exc_info:
        assert_valid_fixture_file(malformed_file)
    error_msg = str(exc_info.value)
    assert "Missing URL and Tags" in error_msg or "id=1" in error_msg
    assert "Missing required key" in error_msg
    assert "url" in error_msg.lower()
    assert "tags" in error_msg.lower()


def test_fixture_file_syntax_and_structure_errors(tmp_path: Path):
    """Verify handling of invalid JSON syntax and non-resource file structures."""
    # Invalid JSON syntax
    bad_syntax = tmp_path / "syntax_error.json"
    bad_syntax.write_text('{"id": 1, "title": "Unclosed string', encoding="utf-8")
    errors, _ = validate_fixture_file(bad_syntax)
    assert len(errors) == 1
    assert "Malformed JSON syntax" in errors[0]

    with pytest.raises(AssertionError) as exc_info:
        assert_valid_fixture_file(bad_syntax)
    assert "Malformed JSON syntax" in str(exc_info.value)

    # Non-resource dictionary
    bad_dict = tmp_path / "metadata_only.json"
    bad_dict.write_text(json.dumps({"version": "1.0", "author": "admin"}), encoding="utf-8")
    errors_dict, _ = validate_fixture_file(bad_dict)
    assert len(errors_dict) == 1
    assert "Unexpected JSON object format" in errors_dict[0]

    # Non-existent file
    missing = tmp_path / "does_not_exist.json"
    with pytest.raises(AssertionError) as exc_info_missing:
        assert_valid_fixture_file(missing)
    assert "not found" in str(exc_info_missing.value).lower()
