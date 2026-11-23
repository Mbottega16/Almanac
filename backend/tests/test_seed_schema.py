"""Offline pytest validation suite for seed resource entries.

Validates all seed JSON and YAML resource entries against the Pydantic Resource
model schema, ensuring that:
- Required fields (link, title, subject) are present and non-empty
- URL format patterns conform to specification (http, https, almanac-original)
- Age ranges are valid integers with age_min <= age_max
- License tags conform to specification
- Categorical attributes (cost, scope, granularity, audience, udl_principles) conform
- Clear assertion messages are produced identifying any invalid rows with their
  file, row index, resource identifier, and specific validation failure.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import urllib.parse
from typing import Any

import pytest
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

# Ensure backend root is on sys.path so app imports work consistently
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.schemas.resource import ResourceCreate

SEED_DIR = _BACKEND_DIR / "seed"
CANONICAL_SEED_JSON = SEED_DIR / "almanac-seed.json"

# Specification constants
VALID_COSTS = {"free", "paid", "freemium"}
VALID_SCOPES = {"lesson", "unit", "course", "curriculum"}
VALID_GRANULARITIES = {"specific", "collection"}
VALID_AUDIENCES = {"students", "educators"}
VALID_GRADE_BANDS = {"PreK", "K-2", "3-5", "6-8", "9-12", "HigherEd/Adult", "All", None, ""}
VALID_UDL_PRINCIPLES = {"engagement", "representation", "action_expression"}

# URL regex for standard web URLs: requires http or https, valid host/netloc, no whitespace
HTTP_URL_REGEX = re.compile(
    r"^(?:https?://(?:[a-zA-Z0-9\-._~%!$&'()*+,;=]+(?::[0-9]+)?)"
    r"(?:/[a-zA-Z0-9\-._~%!$&'()*+,;=:@/]*)*"
    r"(?:\?[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?"
    r"(?:#[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?)$"
)

# Almanac Originals regex: almanac-original://<path>
ORIGINAL_URL_REGEX = re.compile(r"^almanac-original://[a-zA-Z0-9_\-\./]+$")


class SeedResourceSchema(ResourceCreate):
    """Pydantic model schema for validating seed resource entries.

    Inherits from ResourceCreate and enforces strict validation rules for seed entries:
    - Non-empty required fields: link, title, subject
    - Strict URL formatting (https://, http://, almanac-original://)
    - Valid age ranges (0 <= age <= 120 and age_min <= age_max)
    - Conforming license tags (string <= 500 chars)
    - Standard categorical fields
    - Optional link_status field from seed files
    """

    link_status: str | None = None

    @field_validator("link")
    @classmethod
    def validate_link(cls, v: Any) -> str:
        if not isinstance(v, str):
            raise ValueError(f"link must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("link is required and cannot be empty or whitespace")

        parsed = urllib.parse.urlparse(v_stripped)
        if parsed.scheme == "almanac-original":
            if not ORIGINAL_URL_REGEX.match(v_stripped):
                raise ValueError(
                    f"Invalid almanac-original URL format: '{v_stripped}'. "
                    "Must be 'almanac-original://<slug>' with alphanumeric characters, slashes, dashes, or dots."
                )
        elif parsed.scheme in ("http", "https"):
            if not parsed.netloc:
                raise ValueError(f"URL missing host/netloc: '{v_stripped}'")
            if " " in v_stripped:
                raise ValueError(f"URL cannot contain spaces: '{v_stripped}'")
            if not HTTP_URL_REGEX.match(v_stripped):
                raise ValueError(f"Malformed HTTP/HTTPS URL pattern: '{v_stripped}'")
        else:
            raise ValueError(
                f"Unsupported URL scheme '{parsed.scheme}' in '{v_stripped}'. "
                "Must be 'https://', 'http://', or 'almanac-original://'."
            )
        return v_stripped

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Any) -> str:
        if v is None:
            raise ValueError("title is required and cannot be null")
        if not isinstance(v, str):
            raise ValueError(f"title must be a string, got {type(v).__name__}")
        if not v.strip():
            raise ValueError("title is required and cannot be empty or whitespace")
        return v

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: Any) -> str:
        if v is None:
            raise ValueError("subject is required and cannot be null")
        if not isinstance(v, str):
            raise ValueError(f"subject must be a string, got {type(v).__name__}")
        if not v.strip():
            raise ValueError("subject is required and cannot be empty or whitespace")
        return v

    @field_validator("cost")
    @classmethod
    def validate_cost(cls, v: str) -> str:
        if v not in VALID_COSTS:
            raise ValueError(f"cost must be one of {sorted(VALID_COSTS)}, got '{v}'")
        return v

    @field_validator("scope")
    @classmethod
    def validate_scope(cls, v: str) -> str:
        if v not in VALID_SCOPES:
            raise ValueError(f"scope must be one of {sorted(VALID_SCOPES)}, got '{v}'")
        return v

    @field_validator("granularity")
    @classmethod
    def validate_granularity(cls, v: str) -> str:
        if v not in VALID_GRANULARITIES:
            raise ValueError(f"granularity must be one of {sorted(VALID_GRANULARITIES)}, got '{v}'")
        return v

    @field_validator("audience")
    @classmethod
    def validate_audience(cls, v: str) -> str:
        if v not in VALID_AUDIENCES:
            raise ValueError(f"audience must be one of {sorted(VALID_AUDIENCES)}, got '{v}'")
        return v

    @field_validator("grade_band")
    @classmethod
    def validate_grade_band(cls, v: str | None) -> str | None:
        if v is not None and v != "" and v not in VALID_GRADE_BANDS:
            raise ValueError(f"grade_band must be one of {sorted(s for s in VALID_GRADE_BANDS if s)}, got '{v}'")
        return v

    @field_validator("age_min")
    @classmethod
    def validate_age_min(cls, v: Any) -> int | None:
        if v is not None:
            if not isinstance(v, int):
                raise ValueError(f"age_min must be an integer, got {type(v).__name__}")
            if v < 0 or v > 120:
                raise ValueError(f"age_min must be between 0 and 120, got {v}")
        return v

    @field_validator("age_max")
    @classmethod
    def validate_age_max(cls, v: Any) -> int | None:
        if v is not None:
            if not isinstance(v, int):
                raise ValueError(f"age_max must be an integer, got {type(v).__name__}")
            if v < 0 or v > 120:
                raise ValueError(f"age_max must be between 0 and 120, got {v}")
        return v

    @field_validator("license", mode="before")
    @classmethod
    def validate_license(cls, v: Any) -> str | None:
        if v is not None:
            if not isinstance(v, str):
                raise ValueError(f"license must be a string or null, got {type(v).__name__}")
            if len(v) > 500:
                raise ValueError(f"license tag exceeds maximum length of 500 chars (length: {len(v)})")
        return v

    @field_validator("udl_principles")
    @classmethod
    def validate_udl_principles(cls, v: list[str]) -> list[str]:
        if not isinstance(v, list):
            raise ValueError(f"udl_principles must be a list, got {type(v).__name__}")
        for item in v:
            if item not in VALID_UDL_PRINCIPLES:
                raise ValueError(
                    f"udl_principles item must be one of {sorted(VALID_UDL_PRINCIPLES)}, got '{item}'"
                )
        return v

    @model_validator(mode="after")
    def validate_age_ranges(self) -> "SeedResourceSchema":
        if self.age_min is not None and self.age_max is not None:
            if self.age_min > self.age_max:
                raise ValueError(
                    f"age_min ({self.age_min}) cannot be greater than age_max ({self.age_max})"
                )
        return self


class RowValidationError:
    """Encapsulates validation errors for a specific resource row."""

    def __init__(
        self,
        row_index: int,
        link: str | None,
        title: str | None,
        errors: list[str],
        file_path: str = "",
    ):
        self.row_index = row_index
        self.link = link or "<missing link>"
        self.title = title or "<missing title>"
        self.errors = errors
        self.file_path = file_path

    def format_message(self) -> str:
        loc = f"Row {self.row_index}"
        if self.file_path:
            loc = f"[{self.file_path}] {loc}"
        err_details = "\n      * ".join(self.errors)
        return f"{loc} (link='{self.link}', title='{self.title}'):\n      * {err_details}"


def format_assertion_report(invalid_rows: list[RowValidationError], source: str = "") -> str:
    """Format a clear, readable assertion error report for all invalid rows."""
    total_issues = sum(len(r.errors) for r in invalid_rows)
    source_prefix = f" in '{source}'" if source else ""
    lines = [
        f"\n{'='*70}",
        f"SEED RESOURCE SCHEMA VALIDATION FAILED{source_prefix}:",
        f"  Found {len(invalid_rows)} invalid resource row(s) with {total_issues} issue(s):",
        f"{'='*70}",
    ]
    for row_err in invalid_rows:
        lines.append(f"  {row_err.format_message()}")
    lines.append(f"{'='*70}\n")
    return "\n".join(lines)


def _parse_yaml_scalar(val: str) -> Any:
    """Helper to parse a basic YAML scalar token into python native types."""
    if not val:
        return None
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if val.lower() in ("null", "~"):
        return None
    if val.lower() == "true":
        return True
    if val.lower() == "false":
        return False
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    if val.startswith("[") and val.endswith("]"):
        items = val[1:-1].split(",")
        return [_parse_yaml_scalar(it.strip()) for it in items if it.strip()]
    return val


def parse_yaml_content(content: str) -> list[dict[str, Any]]:
    """Parse YAML content into a list of resource dicts.

    Uses PyYAML if installed; falls back to an internal lightweight parser
    for standard YAML list-of-dicts structures.
    """
    try:
        import yaml
        data = yaml.safe_load(content)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        elif isinstance(data, dict):
            if "resources" in data and isinstance(data["resources"], list):
                return [item for item in data["resources"] if isinstance(item, dict)]
            return [data]
        return []
    except ImportError:
        pass

    # Lightweight fallback for YAML lists of dicts
    entries: list[dict[str, Any]] = []
    current_entry: dict[str, Any] | None = None
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line.startswith("- "):
            if current_entry is not None:
                entries.append(current_entry)
            current_entry = {}
            rest = line[2:].strip()
            if ":" in rest:
                k, v = rest.split(":", 1)
                current_entry[k.strip()] = _parse_yaml_scalar(v.strip())
        elif line.startswith("  ") and current_entry is not None and ":" in stripped:
            k, v = stripped.split(":", 1)
            current_entry[k.strip()] = _parse_yaml_scalar(v.strip())
    if current_entry is not None:
        entries.append(current_entry)
    return entries


def load_seed_resource_file(file_path: Path) -> list[dict[str, Any]]:
    """Load resource entries from a JSON or YAML file."""
    text = file_path.read_text(encoding="utf-8")
    suffix = file_path.suffix.lower()

    if suffix == ".json":
        data = json.loads(text)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        elif isinstance(data, dict):
            if "resources" in data and isinstance(data["resources"], list):
                return [item for item in data["resources"] if isinstance(item, dict)]
            # If it's a mapping of URL to status (like link-status.json), it's not a resource seed
            if all(isinstance(v, dict) and "status" in v for v in data.values()):
                return []
            return [data]
        return []
    elif suffix in (".yaml", ".yml"):
        return parse_yaml_content(text)
    return []


def validate_resource_row(
    row: dict[str, Any],
    row_index: int = 0,
    file_name: str = "",
) -> RowValidationError | None:
    """Validate a single resource dict against the SeedResourceSchema.

    Returns a RowValidationError if invalid, or None if valid.
    """
    errors: list[str] = []
    link = row.get("link") if isinstance(row.get("link"), str) else None
    title = row.get("title") if isinstance(row.get("title"), str) else None

    try:
        SeedResourceSchema(**row)
    except ValidationError as exc:
        for err in exc.errors():
            loc = " -> ".join(str(p) for p in err["loc"])
            msg = err["msg"]
            errors.append(f"Field '{loc}': {msg}")
    except Exception as exc:
        errors.append(f"Unexpected validation error: {str(exc)}")

    # Ensure inverted age range is explicitly captured even if field validation
    # on another attribute halted Pydantic model construction
    amin = row.get("age_min")
    amax = row.get("age_max")
    if isinstance(amin, int) and isinstance(amax, int) and amin > amax:
        age_msg = f"Field 'age_min': age_min ({amin}) cannot be greater than age_max ({amax})"
        if not any("greater than age_max" in e for e in errors):
            errors.append(age_msg)

    if errors:
        return RowValidationError(
            row_index=row_index,
            link=link,
            title=title,
            errors=errors,
            file_path=file_name,
        )
    return None


def validate_seed_entries(
    entries: list[dict[str, Any]],
    file_name: str = "",
) -> list[RowValidationError]:
    """Validate a collection of seed entries against the schema."""
    invalid_rows: list[RowValidationError] = []
    for idx, row in enumerate(entries):
        err = validate_resource_row(row, row_index=idx, file_name=file_name)
        if err is not None:
            invalid_rows.append(err)
    return invalid_rows


def find_all_seed_files(directory: Path) -> list[Path]:
    """Find all potential seed resource files in the seed directory."""
    if not directory.exists():
        return []
    found = []
    for ext in ("*.json", "*.yaml", "*.yml"):
        for path in directory.glob(ext):
            # Ignore link status tracking and lock/config files
            if "link-status" in path.name.lower() or path.name.startswith("."):
                continue
            found.append(path)
    return sorted(found)


# ==============================================================================
# PYTEST TEST SUITE
# ==============================================================================


def test_almanac_seed_entries_validate_against_base_resource_create():
    """Verify all seed rows validate against the core Pydantic ResourceCreate model."""
    assert CANONICAL_SEED_JSON.exists(), f"Canonical seed file missing: {CANONICAL_SEED_JSON}"
    entries = load_seed_resource_file(CANONICAL_SEED_JSON)
    assert len(entries) > 0, "No entries found in canonical seed file"

    errors = []
    for idx, row in enumerate(entries):
        try:
            ResourceCreate(**row)
        except Exception as exc:
            errors.append(f"Row {idx} (link='{row.get('link')}', title='{row.get('title')}'): {exc}")
    assert not errors, f"ResourceCreate model validation failed on {len(errors)} rows:\n" + "\n".join(errors[:10])


def test_almanac_seed_json_conforms_to_schema():
    """Validate all entries in backend/seed/almanac-seed.json against SeedResourceSchema.

    Asserts zero schema, required field, URL pattern, age range, or license violations.
    Produces clear assertion failure messages identifying invalid rows if any exist.
    """
    assert CANONICAL_SEED_JSON.exists(), f"Canonical seed file missing: {CANONICAL_SEED_JSON}"

    entries = load_seed_resource_file(CANONICAL_SEED_JSON)
    assert len(entries) > 0, f"Seed file {CANONICAL_SEED_JSON} is empty or contains no entries"

    invalid_rows = validate_seed_entries(entries, file_name=CANONICAL_SEED_JSON.name)
    assert not invalid_rows, format_assertion_report(invalid_rows, source=CANONICAL_SEED_JSON.name)


def test_all_discovered_seed_files_in_directory():
    """Discover and validate all resource seed files (JSON & YAML) in the seed folder."""
    seed_files = find_all_seed_files(SEED_DIR)
    assert len(seed_files) >= 1, f"Expected at least 1 seed file in {SEED_DIR}"

    all_invalid: list[RowValidationError] = []
    total_checked = 0

    for sfile in seed_files:
        entries = load_seed_resource_file(sfile)
        # Skip non-resource files (e.g. metadata dicts)
        if not entries:
            continue
        total_checked += len(entries)
        invalid = validate_seed_entries(entries, file_name=sfile.name)
        all_invalid.extend(invalid)

    assert total_checked > 0, "No seed resource entries found across discovered files"
    assert not all_invalid, format_assertion_report(all_invalid, source="Discovered Seed Files")


def test_validation_required_fields():
    """Verify that missing or whitespace-only required fields produce clear errors."""
    valid_base = {
        "link": "https://example.com/valid-resource",
        "title": "Valid Resource Title",
        "subject": "Math",
    }

    # 1. Missing or empty link
    for bad_link in (None, "", "   "):
        payload = dict(valid_base, link=bad_link)
        err = validate_resource_row(payload, row_index=1, file_name="test.json")
        assert err is not None, f"Expected validation failure for link={bad_link!r}"
        assert any("link" in msg.lower() for msg in err.errors)

    # 2. Missing or empty title
    for bad_title in (None, "", "   "):
        payload = dict(valid_base, title=bad_title)
        err = validate_resource_row(payload, row_index=2, file_name="test.json")
        assert err is not None, f"Expected validation failure for title={bad_title!r}"
        assert any("title" in msg.lower() for msg in err.errors)

    # 3. Missing or empty subject
    for bad_subject in (None, "", "   "):
        payload = dict(valid_base, subject=bad_subject)
        err = validate_resource_row(payload, row_index=3, file_name="test.json")
        assert err is not None, f"Expected validation failure for subject={bad_subject!r}"
        assert any("subject" in msg.lower() for msg in err.errors)


def test_validation_url_format_patterns():
    """Verify URL pattern conformance for http, https, and almanac-original schemes."""
    valid_urls = [
        "https://example.com/lesson",
        "http://example.org/path/to/activity?query=1#hash",
        "https://sub.domain.edu/resource",
        "almanac-original://prek/all-about-me",
        "almanac-original://k/science/weather-chart",
    ]
    for url in valid_urls:
        payload = {"link": url, "title": "Resource", "subject": "Science"}
        err = validate_resource_row(payload)
        assert err is None, f"Valid URL failed validation: {url} (errors: {err.errors if err else ''})"

    invalid_urls = [
        ("ftp://example.com/files", "Unsupported URL scheme"),
        ("javascript:alert(1)", "Unsupported URL scheme"),
        ("https://", "URL missing host/netloc"),
        ("https://example .com", "URL cannot contain spaces"),
        ("not-a-valid-url", "Unsupported URL scheme"),
        ("almanac-original://", "Invalid almanac-original URL format"),
        ("almanac-original:// bad url", "Invalid almanac-original URL format"),
    ]
    for url, reason_hint in invalid_urls:
        payload = {"link": url, "title": "Resource", "subject": "Science"}
        err = validate_resource_row(payload, row_index=10)
        assert err is not None, f"Expected invalid URL failure for: {url}"
        assert any("link" in msg.lower() for msg in err.errors), f"Expected link error for {url}"


def test_validation_age_ranges():
    """Verify age range validation: integers, boundaries, and age_min <= age_max."""
    valid_ranges = [
        (None, None),
        (5, 8),
        (8, 11),
        (14, 18),
        (7, 7),  # Single target age
        (3, 5),
    ]
    for amin, amax in valid_ranges:
        payload = {
            "link": "https://example.com/res",
            "title": "Title",
            "subject": "Math",
            "age_min": amin,
            "age_max": amax,
        }
        err = validate_resource_row(payload)
        assert err is None, f"Valid age range failed: {amin}-{amax}"

    invalid_ranges = [
        (10, 5, "greater than age_max"),
        (-1, 10, "between 0 and 120"),
        (5, 130, "between 0 and 120"),
        ("seven", 10, "integer"),
    ]
    for amin, amax, expected_msg in invalid_ranges:
        payload = {
            "link": "https://example.com/res",
            "title": "Title",
            "subject": "Math",
            "age_min": amin,
            "age_max": amax,
        }
        err = validate_resource_row(payload, row_index=42)
        assert err is not None, f"Expected invalid age range failure for: {amin}-{amax}"
        report = " ".join(err.errors)
        assert expected_msg in report, f"Expected '{expected_msg}' in error report: {report}"


def test_validation_license_tags():
    """Verify license tag conformance: strings of reasonable length or null/empty."""
    valid_licenses = [
        None,
        "",
        "CC BY 4.0",
        "Public Domain",
        "All rights reserved",
        "CC BY-NC-SA 4.0",
        "Not stated on page",
        "Unknown",
    ]
    for lic in valid_licenses:
        payload = {
            "link": "https://example.com/res",
            "title": "Title",
            "subject": "Art",
            "license": lic,
        }
        err = validate_resource_row(payload)
        assert err is None, f"Valid license tag failed: {lic!r}"

    invalid_licenses = [
        (12345, "string"),
        (["CC BY"], "string"),
        ({"type": "CC"}, "string"),
        ("A" * 501, "exceeds maximum length"),
    ]
    for lic, expected_msg in invalid_licenses:
        payload = {
            "link": "https://example.com/res",
            "title": "Title",
            "subject": "Art",
            "license": lic,
        }
        err = validate_resource_row(payload, row_index=55)
        assert err is not None, f"Expected failure for license: {lic!r}"
        report = " ".join(err.errors)
        assert expected_msg in report.lower(), f"Expected '{expected_msg}' in error report: {report}"


def test_validation_categorical_fields():
    """Verify allowed values for cost, scope, granularity, audience, and UDL principles."""
    base = {
        "link": "https://example.com/item",
        "title": "Item",
        "subject": "History",
    }

    # Invalid cost
    err = validate_resource_row(dict(base, cost="super-cheap"))
    assert err is not None and any("cost" in m for m in err.errors)

    # Invalid scope
    err = validate_resource_row(dict(base, scope="semester"))
    assert err is not None and any("scope" in m for m in err.errors)

    # Invalid granularity
    err = validate_resource_row(dict(base, granularity="bundle"))
    assert err is not None and any("granularity" in m for m in err.errors)

    # Invalid audience
    err = validate_resource_row(dict(base, audience="parents"))
    assert err is not None and any("audience" in m for m in err.errors)

    # Invalid UDL principles
    err = validate_resource_row(dict(base, udl_principles=["representation", "invalid_principle"]))
    assert err is not None and any("udl_principles" in m for m in err.errors)


def test_yaml_seed_file_support(tmp_path: Path):
    """Verify that YAML seed files are properly loaded, parsed, and validated."""
    valid_yaml = tmp_path / "extra_seed.yaml"
    valid_yaml.write_text(
        """
- link: "https://example.org/yaml-lesson"
  title: "YAML Test Lesson"
  subject: "Science"
  grade_band: "3-5"
  age_min: 8
  age_max: 11
  cost: "free"
  scope: "lesson"
  license: "CC BY"
- link: "almanac-original://prek/yaml-sensory"
  title: "Sensory Activity"
  subject: "Science"
  age_min: 3
  age_max: 5
  cost: "free"
""",
        encoding="utf-8",
    )

    entries = load_seed_resource_file(valid_yaml)
    assert len(entries) == 2, f"Failed to parse 2 entries from YAML: {entries}"

    errors = validate_seed_entries(entries, file_name=valid_yaml.name)
    assert not errors, f"Unexpected validation errors in valid YAML file: {errors}"


def test_yaml_seed_file_invalid_row_detection(tmp_path: Path):
    """Verify that invalid rows in a YAML seed file produce clear assertion errors."""
    invalid_yaml = tmp_path / "broken_seed.yaml"
    invalid_yaml.write_text(
        """
- link: "https://example.org/good"
  title: "Good Entry"
  subject: "Math"
- link: "ftp://broken-link.com"
  title: "Broken Entry"
  subject: "Math"
  age_min: 15
  age_max: 10
""",
        encoding="utf-8",
    )

    entries = load_seed_resource_file(invalid_yaml)
    assert len(entries) == 2

    errors = validate_seed_entries(entries, file_name=invalid_yaml.name)
    assert len(errors) == 1
    err = errors[0]
    assert err.row_index == 1
    assert err.link == "ftp://broken-link.com"
    assert err.title == "Broken Entry"
    assert any("link" in m.lower() for m in err.errors)
    assert any("age_min" in m.lower() for m in err.errors)

    # Check report format
    report = format_assertion_report(errors, source=invalid_yaml.name)
    assert "broken_seed.yaml" in report
    assert "Row 1" in report
    assert "Broken Entry" in report
    assert "ftp://broken-link.com" in report


def test_clear_assertion_messages_on_failure():
    """Verify that assertion report includes file, row index, link, title, and all errors."""
    synthetic_row = {
        "link": "not-a-valid-scheme://foo",
        "title": "   ",  # Empty whitespace title
        "subject": "",   # Missing subject
        "age_min": 14,
        "age_max": 8,    # Inverted age range
        "license": 999,  # Bad license type
    }

    err = validate_resource_row(synthetic_row, row_index=17, file_name="sample-seed.json")
    assert err is not None
    assert err.row_index == 17
    report = format_assertion_report([err], source="sample-seed.json")

    assert "Row 17" in report
    assert "sample-seed.json" in report
    assert "not-a-valid-scheme://foo" in report
    assert "age_min" in report
    assert "title" in report
    assert "subject" in report
    assert "license" in report
