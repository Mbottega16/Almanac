"""Offline pytest validation suite for JSON resource fixtures.

Validates all resource JSON fixture files in backend/tests/fixtures/ (and equivalent
fixture directories such as backend/data/) against the Pydantic Resource schema.

Enforces required fields:
- id: integer or non-empty string identifier (positive int or non-empty trimmed string)
- title: non-empty string title
- url: valid URL string (http, https, almanac-original), alias 'link' supported
- subject: non-empty string subject
- grade_band: supported grade band or level specification
- udl: universal design for learning alignment (non-empty list of principles, dict, or string)

Provides informative diffs when required fields are missing or have invalid types.
Runs completely offline without network or database access.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any
import urllib.parse

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)
import pytest

# Ensure backend root is on sys.path so app imports work consistently
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

FIXTURES_DIR = _TESTS_DIR / "fixtures"
DATA_DIR = _BACKEND_DIR / "data"

REQUIRED_FIELDS = ("id", "title", "url", "subject", "grade_band", "udl")

# Supported grade bands and levels
SUPPORTED_GRADE_BANDS = {
    "PreK",
    "K-2",
    "3-5",
    "6-8",
    "9-12",
    "HigherEd/Adult",
    "All",
    "Pre-K",
    "K",
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "10",
    "11",
    "12",
    "HigherEd",
    "Adult",
}

# URL regex for standard web URLs: requires http or https, valid host/netloc, no whitespace
HTTP_URL_REGEX = re.compile(
    r"^(?:https?://(?:[a-zA-Z0-9\-._~%!$&'()*+,;=]+(?::[0-9]+)?)"
    r"(?:/[a-zA-Z0-9\-._~%!$&'()*+,;=:@/]*)*"
    r"(?:\?[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?"
    r"(?:#[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?)$"
)

# Almanac Originals regex: almanac-original://<path>
ORIGINAL_URL_REGEX = re.compile(r"^almanac-original://[a-zA-Z0-9_\-\./]+$")


class ResourceFixtureSchema(BaseModel):
    """Pydantic model schema for validating offline resource fixture entries.

    Required fields:
    - id: positive integer or non-empty string identifier
    - title: non-empty string title
    - url: normalized URL conforming to http/https/almanac-original schemes
    - subject: non-empty string subject
    - grade_band: supported grade band or level specification
    - udl: UDL principle alignment (list of strings, dict, or string)
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    id: int | str
    title: str
    url: str = Field(..., validation_alias=AliasChoices("url", "link"))
    subject: str
    grade_band: str | list[str] = Field(
        ...,
        validation_alias=AliasChoices(
            "grade_band", "grade_levels", "grade_level", "grade"
        ),
    )
    udl: list[str] | dict[str, Any] | str = Field(
        ...,
        validation_alias=AliasChoices("udl", "udl_principles"),
    )

    @field_validator("id", mode="before")
    @classmethod
    def validate_id(cls, v: Any) -> int | str:
        if v is None:
            raise ValueError("Field 'id' cannot be null/None")
        if isinstance(v, bool):
            raise ValueError("Field 'id' cannot be a boolean")
        if isinstance(v, str):
            v_stripped = v.strip()
            if not v_stripped:
                raise ValueError("Field 'id' cannot be empty or whitespace")
            return v_stripped
        if isinstance(v, int):
            if v <= 0:
                raise ValueError(f"Field 'id' must be a positive integer, got {v}")
            return v
        raise ValueError(f"Field 'id' must be an integer or non-empty string, got {type(v).__name__}")

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, v: Any) -> str:
        if v is None:
            raise ValueError("Field 'title' cannot be null/None")
        if not isinstance(v, str):
            raise ValueError(f"Field 'title' must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'title' cannot be empty or whitespace")
        return v_stripped

    @field_validator("url", mode="before")
    @classmethod
    def validate_url(cls, v: Any) -> str:
        if v is None:
            raise ValueError("Field 'url' cannot be null/None")
        if not isinstance(v, str):
            raise ValueError(f"Field 'url' must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'url' cannot be empty or whitespace")

        parsed = urllib.parse.urlparse(v_stripped)
        if parsed.scheme == "almanac-original":
            if not ORIGINAL_URL_REGEX.match(v_stripped):
                raise ValueError(
                    f"Invalid almanac-original URL format: '{v_stripped}'. "
                    "Must be 'almanac-original://<path>'."
                )
        elif parsed.scheme in ("http", "https"):
            if not parsed.netloc:
                raise ValueError(f"URL missing host/netloc: '{v_stripped}'")
            if " " in v_stripped:
                raise ValueError(f"URL cannot contain whitespace: '{v_stripped}'")
            if not HTTP_URL_REGEX.match(v_stripped):
                raise ValueError(f"Malformed HTTP/HTTPS URL pattern: '{v_stripped}'")
        else:
            raise ValueError(
                f"Unsupported URL scheme '{parsed.scheme}' in '{v_stripped}'. "
                "Must be 'https://', 'http://', or 'almanac-original://'."
            )
        return v_stripped

    @field_validator("subject", mode="before")
    @classmethod
    def validate_subject(cls, v: Any) -> str:
        if v is None:
            raise ValueError("Field 'subject' cannot be null/None")
        if not isinstance(v, str):
            raise ValueError(f"Field 'subject' must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'subject' cannot be empty or whitespace")
        return v_stripped

    @field_validator("grade_band", mode="before")
    @classmethod
    def validate_grade_band(cls, v: Any) -> str | list[str]:
        if v is None:
            raise ValueError("Field 'grade_band' cannot be null/None")
        if isinstance(v, list):
            if not v:
                raise ValueError("Field 'grade_band' list cannot be empty")
            for item in v:
                if not isinstance(item, str) or not item.strip():
                    raise ValueError(
                        f"Field 'grade_band' list item must be a non-empty string, got {item!r}"
                    )
                if item.strip() not in SUPPORTED_GRADE_BANDS:
                    raise ValueError(
                        f"Field 'grade_band' item '{item}' not in supported grade bands"
                    )
            return v
        if not isinstance(v, str):
            raise ValueError(f"Field 'grade_band' must be a string or list of strings, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'grade_band' cannot be empty or whitespace")
        if v_stripped not in SUPPORTED_GRADE_BANDS:
            raise ValueError(
                f"Field 'grade_band' '{v_stripped}' not in supported grade bands"
            )
        return v_stripped

    @field_validator("udl", mode="before")
    @classmethod
    def validate_udl(cls, v: Any) -> list[str] | dict[str, Any] | str:
        if v is None:
            raise ValueError("Field 'udl' cannot be null/None")
        if isinstance(v, bool):
            raise ValueError("Field 'udl' cannot be a boolean")
        if isinstance(v, list):
            if not v:
                raise ValueError("Field 'udl' list cannot be empty")
            for i, item in enumerate(v):
                if not isinstance(item, str):
                    raise ValueError(
                        f"Field 'udl' item at index {i} must be a string, got {type(item).__name__} ({item!r})"
                    )
                if not item.strip():
                    raise ValueError(f"Field 'udl' item at index {i} cannot be empty or whitespace")
            return v
        elif isinstance(v, dict):
            if not v:
                raise ValueError("Field 'udl' dictionary cannot be empty")
            return v
        elif isinstance(v, str):
            v_stripped = v.strip()
            if not v_stripped:
                raise ValueError("Field 'udl' cannot be empty or whitespace")
            return v_stripped
        raise ValueError(
            f"Field 'udl' must be a list of strings, dictionary, or string, got {type(v).__name__}"
        )


def generate_fixture_diff(
    entry: Any,
    required_fields: tuple[str, ...] = REQUIRED_FIELDS,
) -> str:
    """Generate an informative schema diff comparing an entry against expected fields and types.

    Highlights:
    - Expected required fields vs missing fields (-)
    - Type mismatches and invalid values
    - Extra fields present (+)
    """
    if not isinstance(entry, dict):
        return (
            "Schema Diff (Type Mismatch):\n"
            "  - Expected entry type: dict (JSON object)\n"
            f"  + Actual entry type:   {type(entry).__name__} (value: {entry!r})"
        )

    # Normalize aliases to canonical field names for comparison
    canonical_keys = set(entry.keys())
    if "link" in entry:
        canonical_keys.add("url")
    if any(k in entry for k in ("grade_levels", "grade_level", "grade")):
        canonical_keys.add("grade_band")
    if "udl_principles" in entry:
        canonical_keys.add("udl")

    expected_set = set(required_fields)
    missing_fields = sorted(expected_set - canonical_keys)
    extra_fields = sorted(set(entry.keys()) - expected_set)

    diff_lines: list[str] = [
        "Schema Field Comparison:",
        f"  Expected required fields: {', '.join(required_fields)}",
    ]

    # Missing fields diff
    if missing_fields:
        diff_lines.append(f"  Missing required field(s) (-): {', '.join(missing_fields)}")
        for mf in missing_fields:
            diff_lines.append(f"    [-] {mf}: <MISSING FROM FIXTURE>")
    else:
        diff_lines.append("  Missing required field(s) (-): None (all required keys present)")

    # Present fields inspection
    diff_lines.append("  Present field values & types:")
    for rf in required_fields:
        # Check canonical or alias
        val = None
        has_val = False
        if rf in entry:
            val = entry[rf]
            has_val = True
        elif rf == "url" and "link" in entry:
            val = entry["link"]
            has_val = True
        elif rf == "grade_band":
            for alias in ("grade_levels", "grade_level", "grade"):
                if alias in entry:
                    val = entry[alias]
                    has_val = True
                    break
        elif rf == "udl" and "udl_principles" in entry:
            val = entry["udl_principles"]
            has_val = True

        if has_val:
            type_name = type(val).__name__
            val_repr = repr(val)
            if len(val_repr) > 60:
                val_repr = val_repr[:57] + "..."
            diff_lines.append(f"    [+] {rf}: {val_repr} (type: {type_name})")

    # Extra fields
    if extra_fields:
        diff_lines.append(f"  Additional field(s) (+): {', '.join(extra_fields)}")

    return "\n".join(diff_lines)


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

    # Check for missing required fields (considering aliases)
    missing_fields: list[str] = []
    for req in REQUIRED_FIELDS:
        if req == "url":
            if "url" not in entry and "link" not in entry:
                missing_fields.append("url")
        elif req == "grade_band":
            if not any(k in entry for k in ("grade_band", "grade_levels", "grade_level", "grade")):
                missing_fields.append("grade_band")
        elif req == "udl":
            if "udl" not in entry and "udl_principles" not in entry:
                missing_fields.append("udl")
        elif req not in entry:
            missing_fields.append(req)

    if missing_fields:
        errors.append(f"Missing required field(s): {', '.join(missing_fields)}")

    # Validate against Pydantic schema for detailed type and constraint checks
    try:
        ResourceFixtureSchema(**entry)
    except ValidationError as exc:
        for err in exc.errors():
            loc = " -> ".join(str(p) for p in err["loc"])
            msg = err["msg"]
            errors.append(f"Field '{loc}': {msg}")
    except Exception as exc:
        errors.append(f"Unexpected schema validation error: {str(exc)}")

    return errors


def assert_valid_fixture_entry(
    entry: Any,
    index: int | None = None,
    file_path: str | Path = "",
) -> None:
    """Assert that a fixture entry is valid according to schema rules.

    Raises AssertionError with informative diffs and details if malformed.
    """
    errors = validate_fixture_entry(entry, index=index, file_path=file_path)
    if errors:
        loc = f"Entry {index}" if index is not None else "Entry"
        if file_path:
            loc = f"[{file_path}] {loc}"
        id_info = f" (id={entry.get('id')!r})" if isinstance(entry, dict) and "id" in entry else ""
        diff_str = generate_fixture_diff(entry)
        error_details = "\n  * ".join(errors)
        raise AssertionError(
            f"Fixture entry schema validation failed for {loc}{id_info}:\n"
            f"Errors:\n  * {error_details}\n\n"
            f"Informative Diff:\n{diff_str}\n"
        )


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
        if any(k in data for k in REQUIRED_FIELDS):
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

    Raises AssertionError with informative diffs and error reports if any violations are found.
    """
    errors, entries = validate_fixture_file(file_path)
    if errors:
        diff_reports: list[str] = []
        for idx, entry in enumerate(entries):
            e_errs = validate_fixture_entry(entry, index=idx, file_path=Path(file_path).name)
            if e_errs:
                entry_id = entry.get("id") if isinstance(entry, dict) else "?"
                diff_reports.append(
                    f"--- Entry {idx} (id={entry_id!r}) ---\n"
                    + generate_fixture_diff(entry)
                )
        diff_section = "\n\n".join(diff_reports)
        report = "\n  * ".join(errors)
        raise AssertionError(
            f"Schema validation failed for fixture file '{file_path}':\n"
            f"Errors:\n  * {report}\n\n"
            f"Informative Diffs:\n{diff_section}\n"
        )
    return entries


def get_fixture_directories() -> list[Path]:
    """Return all directories where JSON fixture files are stored.

    Checks backend/tests/fixtures/ and equivalent directories such as backend/data/.
    """
    dirs: list[Path] = []
    if FIXTURES_DIR.exists() and FIXTURES_DIR.is_dir():
        dirs.append(FIXTURES_DIR)
    if DATA_DIR.exists() and DATA_DIR.is_dir() and DATA_DIR not in dirs:
        dirs.append(DATA_DIR)
    data_fixtures = DATA_DIR / "fixtures"
    if data_fixtures.exists() and data_fixtures.is_dir() and data_fixtures not in dirs:
        dirs.append(data_fixtures)
    return dirs


def find_all_fixture_files(target_dirs: list[Path] | None = None) -> list[Path]:
    """Discover all JSON fixture files across target fixture directories."""
    dirs_to_check = target_dirs if target_dirs is not None else get_fixture_directories()
    files: list[Path] = []
    for d in dirs_to_check:
        if d.exists() and d.is_dir():
            for f in sorted(d.glob("*.json")):
                if not f.name.startswith("."):
                    files.append(f)
    return files


def validate_all_fixtures_in_directory(target_dir: Path | str) -> dict[str, list[str]]:
    """Scan target_dir and validate all .json files.

    Returns a mapping of {file_path: [error_messages]}.
    """
    path = Path(target_dir)
    results: dict[str, list[str]] = {}
    if not path.exists():
        return results

    for json_file in sorted(path.glob("*.json")):
        errors, _ = validate_fixture_file(json_file)
        if errors:
            results[str(json_file)] = errors
    return results


# ==============================================================================
# PYTEST TEST SUITE
# ==============================================================================


def test_resource_fixtures_in_tests_fixtures_directory():
    """Validate all JSON resource fixture files in backend/tests/fixtures/.

    Asserts that:
    - The backend/tests/fixtures/ directory exists
    - At least one JSON fixture file is present
    - 100% of fixture entries conform to the Resource schema (id, title, url, subject, grade_band, udl)
    """
    assert FIXTURES_DIR.exists(), f"Fixtures directory does not exist: {FIXTURES_DIR}"
    json_files = sorted(FIXTURES_DIR.glob("*.json"))
    assert len(json_files) > 0, f"No JSON fixture files found in {FIXTURES_DIR}"

    failures: dict[str, list[str]] = {}
    total_entries = 0

    for jfile in json_files:
        errors, entries = validate_fixture_file(jfile)
        total_entries += len(entries)
        if errors:
            failures[str(jfile)] = errors

    assert total_entries > 0, f"No resource entries found in {FIXTURES_DIR}"

    if failures:
        report_lines = [f"\n{'='*70}", "FIXTURE SCHEMA VALIDATION FAILED IN backend/tests/fixtures/:"]
        for fpath, errs in failures.items():
            report_lines.append(f"\nFile: {fpath} ({len(errs)} issues)")
            for e in errs:
                report_lines.append(f"  * {e}")
        report_lines.append(f"{'='*70}\n")
        pytest.fail("\n".join(report_lines))


def test_resource_fixtures_in_backend_data_directory():
    """Validate all JSON resource fixture files in backend/data/ (equivalent fixture directory).

    Asserts that 100% of fixture entries in backend/data/ conform to the Resource schema.
    """
    if not DATA_DIR.exists():
        pytest.skip(f"Backend data directory does not exist: {DATA_DIR}")

    json_files = sorted(DATA_DIR.glob("*.json"))
    if not json_files:
        pytest.skip(f"No JSON fixture files found in {DATA_DIR}")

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


def test_all_discovered_fixture_files_conform_to_schema():
    """Validate all JSON fixture files found across all registered fixture directories.

    Asserts 100% of discovered fixtures conform to the Resource schema without network/DB.
    """
    all_files = find_all_fixture_files()
    assert len(all_files) > 0, "No fixture files discovered across fixture directories"

    failures: dict[str, list[str]] = {}
    for f in all_files:
        errors, entries = validate_fixture_file(f)
        if errors:
            failures[str(f)] = errors
        assert_valid_fixture_file(f)

    assert not failures, f"Discovered fixtures have schema failures: {failures}"


def test_valid_mock_resource_entries():
    """Verify that conforming mock resource entries pass schema validation."""
    valid_entries = [
        {
            "id": 1,
            "title": "Introduction to Fractions and Ratios",
            "url": "https://example.com/math/fractions",
            "subject": "Math",
            "grade_band": "3-5",
            "udl": ["representation", "action_expression"],
            "tags": ["math", "fractions", "grade-3"],
            "format": "interactive",
        },
        {
            "id": "res-solar-system",
            "title": "Solar System 3D Planetary Simulation",
            "url": "https://example.org/science/space",
            "subject": "Science",
            "grade_band": "6-8",
            "udl": ["engagement", "representation"],
            "tags": ["astronomy", "space"],
            "format": "simulation",
        },
        {
            "id": 105,
            "title": "Civil Rights Movement Primary Sources",
            "url": "almanac-original://social-studies/civil-rights",
            "subject": "Social Studies",
            "grade_band": "9-12",
            "udl": "multiple_means_of_representation",
            "tags": ["history", "civil-rights"],
            "format": "lesson",
        },
        {
            "id": "prek-colors-01",
            "title": "Early Color Recognition Activity",
            "url": "almanac-original://prek/color-recognition",
            "subject": "Art",
            "grade_band": "PreK",
            "udl": {"principles": ["engagement", "action_expression"]},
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
        assert schema_model.subject == entry["subject"]


def test_missing_required_fields_produces_informative_diff():
    """Assert validation fails with an informative diff when required fields are missing."""
    base_entry = {
        "id": 1,
        "title": "Valid Resource Title",
        "url": "https://example.com/resource",
        "subject": "Math",
        "grade_band": "3-5",
        "udl": ["representation"],
    }

    # Verify each required field generates an informative diff when omitted
    for req_field in REQUIRED_FIELDS:
        malformed = {k: v for k, v in base_entry.items() if k != req_field}
        errors = validate_fixture_entry(malformed)
        assert any(
            req_field in err for err in errors
        ), f"Expected missing field error for '{req_field}', got: {errors}"

        # Assert that assert_valid_fixture_entry raises AssertionError with informative diff
        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        err_str = str(exc_info.value)
        assert "Missing required field" in err_str
        assert req_field in err_str
        assert "Informative Diff:" in err_str
        assert f"[-] {req_field}: <MISSING FROM FIXTURE>" in err_str

    # Completely empty entry
    empty_errors = validate_fixture_entry({})
    assert len(empty_errors) > 0
    assert any("Missing required field(s)" in e for e in empty_errors)
    with pytest.raises(AssertionError) as exc_empty:
        assert_valid_fixture_entry({})
    assert "Informative Diff:" in str(exc_empty.value)


def test_invalid_id_type_produces_informative_diff():
    """Assert validation fails with informative diff for invalid id types and values."""
    base = {
        "title": "Title",
        "url": "https://example.com/res",
        "subject": "Science",
        "grade_band": "K-2",
        "udl": ["engagement"],
    }

    invalid_ids = [None, "", "   ", 0, -5, 3.14, True, False, [1, 2], {"id": 1}]
    for bad_id in invalid_ids:
        malformed = dict(base, id=bad_id)
        errors = validate_fixture_entry(malformed)
        assert any("id" in e.lower() for e in errors), f"Expected id error for {bad_id!r}, got: {errors}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "id" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_invalid_title_produces_informative_diff():
    """Assert validation fails with informative diff when title is non-string or empty."""
    base = {
        "id": 1,
        "url": "https://example.com/res",
        "subject": "Science",
        "grade_band": "K-2",
        "udl": ["engagement"],
    }

    invalid_titles = [None, "", "   ", 123, 4.56, ["title"], {"name": "title"}]
    for bad_title in invalid_titles:
        malformed = dict(base, title=bad_title)
        errors = validate_fixture_entry(malformed)
        assert any("title" in e.lower() for e in errors), f"Expected title error for {bad_title!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "title" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_invalid_url_pattern_and_types_produce_informative_diff():
    """Assert validation fails with informative diff when URL is malformed or invalid type."""
    base = {
        "id": 1,
        "title": "Resource Title",
        "subject": "Math",
        "grade_band": "6-8",
        "udl": ["representation"],
    }

    invalid_urls = [
        None,
        "",
        "   ",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "https://",
        "https://example .com/spaces",
        "almanac-original://",
        "almanac-original:// bad-spaces",
        12345,
        ["https://example.com"],
    ]
    for bad_url in invalid_urls:
        malformed = dict(base, url=bad_url)
        errors = validate_fixture_entry(malformed)
        assert any("url" in e.lower() for e in errors), f"Expected URL error for {bad_url!r}, got: {errors}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "url" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_invalid_subject_produces_informative_diff():
    """Assert validation fails with informative diff when subject is empty or invalid type."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/res",
        "grade_band": "3-5",
        "udl": ["representation"],
    }

    invalid_subjects = [None, "", "   ", 999, ["Math"], {"subject": "Math"}]
    for bad_subj in invalid_subjects:
        malformed = dict(base, subject=bad_subj)
        errors = validate_fixture_entry(malformed)
        assert any("subject" in e.lower() for e in errors), f"Expected subject error for {bad_subj!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "subject" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_invalid_grade_band_produces_informative_diff():
    """Assert validation fails with informative diff for unsupported or empty grade bands."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/res",
        "subject": "Math",
        "udl": ["representation"],
    }

    invalid_grades = [
        None,
        "",
        "   ",
        "Grade 99",
        "Kindergarten-To-College",
        123,
        [],
        ["Invalid Grade Band"],
    ]
    for bad_grade in invalid_grades:
        malformed = dict(base, grade_band=bad_grade)
        errors = validate_fixture_entry(malformed)
        assert any("grade_band" in e.lower() or "grade" in e.lower() for e in errors), (
            f"Expected grade_band error for {bad_grade!r}"
        )

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "grade_band" in str(exc_info.value).lower() or "grade" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_invalid_udl_types_and_values_produce_informative_diff():
    """Assert validation fails with informative diff when UDL is empty or invalid type."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/res",
        "subject": "Science",
        "grade_band": "9-12",
    }

    invalid_udls = [
        None,
        "",
        "   ",
        [],  # Empty list
        {},  # Empty dict
        123,  # Integer
        3.14,  # Float
        True,  # Boolean
        ["valid-principle", ""],  # Empty string element
        ["valid-principle", 123],  # Non-string element
        [None],  # Null element
    ]
    for bad_udl in invalid_udls:
        malformed = dict(base, udl=bad_udl)
        errors = validate_fixture_entry(malformed)
        assert any("udl" in e.lower() for e in errors), f"Expected udl error for {bad_udl!r}, got: {errors}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(malformed)
        assert "udl" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_non_dict_entry_produces_informative_diff():
    """Assert validation fails with informative diff when entry itself is not a dictionary."""
    non_dicts = ["string-entry", 123, ["list", "of", "items"], None]
    for non_dict in non_dicts:
        errors = validate_fixture_entry(non_dict)
        assert any("object (dict)" in e.lower() for e in errors)
        with pytest.raises(AssertionError) as exc_info:
            assert_valid_fixture_entry(non_dict)
        assert "Informative Diff:" in str(exc_info.value)
        assert "Expected entry type: dict" in str(exc_info.value)


def test_fixture_file_loader_various_structures(tmp_path: Path):
    """Verify loading and validating JSON fixture files with valid array and dict structures."""
    # 1. Valid array format
    valid_array_file = tmp_path / "valid_array.json"
    valid_array_file.write_text(
        json.dumps(
            [
                {
                    "id": 101,
                    "title": "Hands-on Chemistry Lab",
                    "url": "https://example.edu/chem/lab",
                    "subject": "Science",
                    "grade_band": "9-12",
                    "udl": ["action_expression"],
                },
                {
                    "id": "geo-quiz",
                    "title": "Interactive Geography Quiz",
                    "url": "https://example.org/geo/quiz",
                    "subject": "Social Studies",
                    "grade_band": "6-8",
                    "udl": ["engagement", "representation"],
                },
            ]
        ),
        encoding="utf-8",
    )
    entries = assert_valid_fixture_file(valid_array_file)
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
                        "subject": "English Language Arts",
                        "grade_band": "3-5",
                        "udl": ["representation"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    dict_entries = assert_valid_fixture_file(valid_dict_file)
    assert len(dict_entries) == 1

    # 3. Malformed entries file raises AssertionError with diff
    malformed_file = tmp_path / "malformed_fixtures.json"
    malformed_file.write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "title": "Missing required fields",
                    "url": "https://example.com/item",
                }
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError) as exc_info:
        assert_valid_fixture_file(malformed_file)
    assert "Missing required field" in str(exc_info.value)
    assert "Informative Diffs:" in str(exc_info.value)
    assert "[-] subject: <MISSING FROM FIXTURE>" in str(exc_info.value)


def test_fixture_file_syntax_and_missing_errors(tmp_path: Path):
    """Verify handling of invalid JSON syntax, non-resource structures, and missing files."""
    # Syntax error
    bad_syntax = tmp_path / "syntax_error.json"
    bad_syntax.write_text('{"id": 1, "title": "Unclosed', encoding="utf-8")
    errors, _ = validate_fixture_file(bad_syntax)
    assert len(errors) == 1
    assert "Malformed JSON syntax" in errors[0]

    with pytest.raises(AssertionError) as exc_syntax:
        assert_valid_fixture_file(bad_syntax)
    assert "Malformed JSON syntax" in str(exc_syntax.value)

    # Missing file
    missing = tmp_path / "does_not_exist.json"
    with pytest.raises(AssertionError) as exc_missing:
        assert_valid_fixture_file(missing)
    assert "not found" in str(exc_missing.value).lower()


def test_diff_formatting_output_structure():
    """Verify that generate_fixture_diff produces the expected structured diff output."""
    partial_entry = {
        "id": 10,
        "title": "Fractions Lesson",
        "url": "https://example.com/math",
        "format": "activity",
    }
    diff = generate_fixture_diff(partial_entry)

    assert "Schema Field Comparison:" in diff
    assert "Expected required fields:" in diff
    assert "Missing required field(s) (-): grade_band, subject, udl" in diff
    assert "[-] subject: <MISSING FROM FIXTURE>" in diff
    assert "[-] grade_band: <MISSING FROM FIXTURE>" in diff
    assert "[-] udl: <MISSING FROM FIXTURE>" in diff
    assert "[+] id: 10 (type: int)" in diff
    assert "[+] title: 'Fractions Lesson' (type: str)" in diff
    assert "[+] url: 'https://example.com/math' (type: str)" in diff
    assert "Additional field(s) (+): format" in diff


def test_pydantic_schema_direct_validation_and_alias_support():
    """Verify ResourceFixtureSchema model direct validation and alias resolution."""
    # Using aliases: 'link' for 'url', 'grade_levels' for 'grade_band', 'udl_principles' for 'udl'
    aliased_data = {
        "id": "aliased-res-1",
        "title": "Aliased Fields Resource",
        "link": "https://example.org/resource",
        "subject": "Music",
        "grade_levels": "All",
        "udl_principles": ["engagement"],
    }
    model = ResourceFixtureSchema(**aliased_data)
    assert model.id == "aliased-res-1"
    assert model.url == "https://example.org/resource"
    assert model.grade_band == "All"
    assert model.udl == ["engagement"]
