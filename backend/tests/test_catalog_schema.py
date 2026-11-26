"""Automated schema regression tests and offline JSON fixture validator.

Executes an offline JSON fixture validator across all catalog resource seed fixtures
in data/ (and backend/data/) to assert:
- All required fields (id, title, url, tags, level) are present and conform strictly to the schema
- All fixture entries have valid URL formats (http, https, almanac-original) verified completely offline
- Tags are non-empty lists of valid, non-empty strings
- Level values conform to supported educational grade bands and levels
- Operates 100% offline without making network requests or database connections
- Generates informative diffs and clear failure diagnostics when schemas are violated

Running `pytest backend/tests/test_catalog_schema.py` validates all seed fixtures locally and exits 0.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import socket
import sys
from typing import Any
import urllib.parse
import urllib.request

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

# Core required fields specified by the schema regression brief
REQUIRED_FIELDS: tuple[str, ...] = ("id", "title", "url", "tags", "level")

# Supported grade bands and levels
SUPPORTED_GRADE_BANDS: set[str] = {
    "PreK",
    "K-2",
    "3-5",
    "6-8",
    "9-12",
    "HigherEd/Adult",
    "All",
    "Pre-K",
    "HigherEd",
    "Adult",
}

INDIVIDUAL_GRADE_LEVELS: set[str] = {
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
}

SUPPORTED_LEVELS: set[str] = SUPPORTED_GRADE_BANDS | INDIVIDUAL_GRADE_LEVELS

# Supported URL schemes for offline validation
VALID_URL_SCHEMES: tuple[str, ...] = ("http", "https", "almanac-original")

# Regex pattern for standard HTTP/HTTPS URLs: valid scheme, host/netloc, optional port/path/query/fragment, no spaces
HTTP_URL_REGEX = re.compile(
    r"^(?:https?://(?:[a-zA-Z0-9\-._~%!$&'()*+,;=]+(?::[0-9]+)?)"
    r"(?:/[a-zA-Z0-9\-._~%!$&'()*+,;=:@/]*)*"
    r"(?:\?[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?"
    r"(?:#[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?)$"
)

# Regex pattern for Almanac Originals internal URIs: almanac-original://<slug-or-path>
ORIGINAL_URL_REGEX = re.compile(r"^almanac-original://[a-zA-Z0-9_\-\./]+$")

# Tag regex: lowercase kebab-case (e.g. 'math', 'fractions', 'k-12-math', 'hands-on')
TAG_KEBAB_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_url_format(url: Any) -> str:
    """Validate a resource URL strictly offline without making network requests.

    Supports schemes: 'http', 'https', 'almanac-original'.
    Enforces valid host/netloc, no whitespace, and conforming pattern.
    Raises ValueError with descriptive diagnostics if invalid.
    """
    if url is None:
        raise ValueError("Field 'url' cannot be null/None")
    if not isinstance(url, str):
        raise ValueError(f"Field 'url' must be a string, got {type(url).__name__}")
    v_stripped = url.strip()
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
            f"Must be one of: {', '.join(VALID_URL_SCHEMES)}."
        )
    return v_stripped


class CatalogResourceSchema(BaseModel):
    """Pydantic model schema for validating offline catalog resource fixtures.

    Enforces required fields:
    - id: positive integer or non-empty string identifier
    - title: non-empty string title
    - url: conforming URL (http, https, almanac-original), alias 'link' supported
    - tags: non-empty list of non-empty strings
    - level: supported educational grade band or level specification (aliases: grade_band, grade_levels, grade_level, grade)
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    id: int | str
    title: str
    url: str = Field(..., validation_alias=AliasChoices("url", "link"))
    tags: list[str]
    level: str | list[str] = Field(
        ...,
        validation_alias=AliasChoices(
            "level", "grade_band", "grade_levels", "grade_level", "grade"
        ),
    )
    description: str | None = None
    subject: str | None = None
    udl: Any = None
    format: str | None = None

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
        return validate_url_format(v)

    @field_validator("tags", mode="before")
    @classmethod
    def validate_tags(cls, v: Any) -> list[str]:
        if v is None:
            raise ValueError("Field 'tags' cannot be null/None")
        if not isinstance(v, list):
            raise ValueError(f"Field 'tags' must be a list of strings, got {type(v).__name__}")
        if len(v) == 0:
            raise ValueError("Field 'tags' list cannot be empty; at least one tag is required")

        cleaned_tags: list[str] = []
        for i, item in enumerate(v):
            if not isinstance(item, str):
                raise ValueError(
                    f"Field 'tags' item at index {i} must be a string, got {type(item).__name__} ({item!r})"
                )
            item_stripped = item.strip()
            if not item_stripped:
                raise ValueError(f"Field 'tags' item at index {i} cannot be empty or whitespace")
            if not TAG_KEBAB_REGEX.match(item_stripped):
                raise ValueError(
                    f"Field 'tags' item at index {i} '{item_stripped}' is not normalized lowercase kebab-case"
                )
            cleaned_tags.append(item_stripped)
        return cleaned_tags

    @field_validator("level", mode="before")
    @classmethod
    def validate_level(cls, v: Any) -> str | list[str]:
        if v is None:
            raise ValueError("Field 'level' cannot be null/None")
        if isinstance(v, list):
            if not v:
                raise ValueError("Field 'level' list cannot be empty")
            for item in v:
                if not isinstance(item, str) or not item.strip():
                    raise ValueError(f"Field 'level' list item must be a non-empty string, got {item!r}")
                if item.strip() not in SUPPORTED_LEVELS:
                    raise ValueError(
                        f"Field 'level' item '{item}' not in supported levels: {sorted(SUPPORTED_LEVELS)}"
                    )
            return v
        if not isinstance(v, str):
            raise ValueError(f"Field 'level' must be a string or list of strings, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("Field 'level' cannot be empty or whitespace")
        if v_stripped not in SUPPORTED_LEVELS:
            raise ValueError(
                f"Field 'level' '{v_stripped}' not in supported levels: {sorted(SUPPORTED_LEVELS)}"
            )
        return v_stripped


def generate_schema_diff(
    entry: Any,
    required_fields: tuple[str, ...] = REQUIRED_FIELDS,
) -> str:
    """Generate an informative diff comparing a record against expected schema fields and types."""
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
    if any(k in entry for k in ("level", "grade_band", "grade_levels", "grade_level", "grade")):
        canonical_keys.add("level")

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

    # Present field values & types
    diff_lines.append("  Present field values & types:")
    for rf in required_fields:
        val = None
        has_val = False
        if rf in entry:
            val = entry[rf]
            has_val = True
        elif rf == "url" and "link" in entry:
            val = entry["link"]
            has_val = True
        elif rf == "level":
            for alias in ("level", "grade_band", "grade_levels", "grade_level", "grade"):
                if alias in entry:
                    val = entry[alias]
                    has_val = True
                    break

        if has_val:
            type_name = type(val).__name__
            val_repr = repr(val)
            if len(val_repr) > 60:
                val_repr = val_repr[:57] + "..."
            diff_lines.append(f"    [+] {rf}: {val_repr} (type: {type_name})")

    if extra_fields:
        diff_lines.append(f"  Additional field(s) (+): {', '.join(extra_fields)}")

    return "\n".join(diff_lines)


def validate_catalog_entry(
    entry: Any,
    index: int | None = None,
    file_path: str | Path = "",
) -> list[str]:
    """Validate a single catalog resource entry against the required schema.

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
        elif req == "level":
            if not any(k in entry for k in ("level", "grade_band", "grade_levels", "grade_level", "grade")):
                missing_fields.append("level")
        elif req not in entry:
            missing_fields.append(req)

    if missing_fields:
        errors.append(f"Missing required field(s): {', '.join(missing_fields)}")

    # Validate against Pydantic schema for detailed type, constraint, and format checks
    try:
        CatalogResourceSchema(**entry)
    except ValidationError as exc:
        for err in exc.errors():
            loc = " -> ".join(str(p) for p in err["loc"])
            msg = err["msg"]
            errors.append(f"Field '{loc}': {msg}")
    except Exception as exc:
        errors.append(f"Unexpected schema validation error: {str(exc)}")

    return errors


def assert_valid_catalog_entry(
    entry: Any,
    index: int | None = None,
    file_path: str | Path = "",
) -> None:
    """Assert that a catalog fixture entry is valid according to schema rules.

    Raises AssertionError with informative diffs and details if malformed.
    """
    errors = validate_catalog_entry(entry, index=index, file_path=file_path)
    if errors:
        loc = f"Entry {index}" if index is not None else "Entry"
        if file_path:
            loc = f"[{file_path}] {loc}"
        id_info = f" (id={entry.get('id')!r})" if isinstance(entry, dict) and "id" in entry else ""
        diff_str = generate_schema_diff(entry)
        error_details = "\n  * ".join(errors)
        raise AssertionError(
            f"Catalog resource entry schema validation failed for {loc}{id_info}:\n"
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
        if any(k in data for k in REQUIRED_FIELDS):
            return [data]
        raise ValueError(
            f"Unexpected JSON object format in fixture file '{path}': "
            "expected array of resources or object with 'resources' key"
        )
    else:
        raise ValueError(
            f"Unexpected top-level JSON data type in fixture file '{path}': "
            f"expected array or object, got {type(data).__name__}"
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
        entry_errors = validate_catalog_entry(entry, index=idx, file_path=path.name)
        for err in entry_errors:
            id_val = entry.get("id") if isinstance(entry, dict) else "<non-dict>"
            all_errors.append(f"[{path.name}] Entry {idx} (id={id_val!r}): {err}")

    return all_errors, entries


def assert_valid_fixture_file(file_path: Path | str) -> list[dict[str, Any]]:
    """Assert all entries in a fixture file conform to the required catalog schema.

    Raises AssertionError with informative diffs if any violations are found.
    """
    errors, entries = validate_fixture_file(file_path)
    if errors:
        diff_reports: list[str] = []
        for idx, entry in enumerate(entries):
            e_errs = validate_catalog_entry(entry, index=idx, file_path=Path(file_path).name)
            if e_errs:
                entry_id = entry.get("id") if isinstance(entry, dict) else "?"
                diff_reports.append(
                    f"--- Entry {idx} (id={entry_id!r}) ---\n"
                    + generate_schema_diff(entry)
                )
        diff_section = "\n\n".join(diff_reports)
        report = "\n  * ".join(errors)
        raise AssertionError(
            f"Schema validation failed for fixture file '{file_path}':\n"
            f"Errors:\n  * {report}\n\n"
            f"Informative Diffs:\n{diff_section}\n"
        )
    return entries


def get_data_directories() -> list[Path]:
    """Return all discovered directories containing resource seed fixtures in data/."""
    candidates = [
        _BACKEND_DIR / "data",
        _BACKEND_DIR.parent / "data",
        Path.cwd() / "data",
        Path.cwd() / "backend" / "data",
    ]
    seen: set[Path] = set()
    dirs: list[Path] = []
    for c in candidates:
        resolved = c.resolve()
        if resolved.exists() and resolved.is_dir() and resolved not in seen:
            seen.add(resolved)
            dirs.append(c)
    return dirs


def find_all_seed_fixtures(target_dirs: list[Path] | None = None) -> list[Path]:
    """Discover all JSON fixture files in data/ and data/fixtures/."""
    dirs_to_check = target_dirs if target_dirs is not None else get_data_directories()
    discovered: list[Path] = []
    seen: set[Path] = set()

    for d in dirs_to_check:
        search_locations = [d, d / "fixtures"]
        for loc in search_locations:
            if loc.exists() and loc.is_dir():
                for f in sorted(loc.glob("*.json")):
                    resolved = f.resolve()
                    if resolved not in seen and not f.name.startswith("."):
                        if f.name in ("link-status.json", "vercel.json"):
                            continue
                        seen.add(resolved)
                        discovered.append(f)

    return sorted(discovered)


# Global discovery of seed fixture files for parametrization
SEED_FIXTURE_FILES = find_all_seed_fixtures()


def load_all_data_seed_records() -> list[tuple[Path, int, dict[str, Any]]]:
    """Load all records from all discovered seed fixtures in data/."""
    records: list[tuple[Path, int, dict[str, Any]]] = []
    for fpath in SEED_FIXTURE_FILES:
        entries = load_fixture_file(fpath)
        for idx, entry in enumerate(entries):
            if isinstance(entry, dict):
                records.append((fpath, idx, entry))
    return records


# ==============================================================================
# PYTEST TEST SUITE: Catalog Schema Regression Tests
# ==============================================================================


def test_seed_fixtures_discovered_in_data():
    """Verify that seed fixture JSON files are discovered in data/ and are not empty."""
    assert len(SEED_FIXTURE_FILES) > 0, "No seed fixture JSON files discovered in data/"
    for fpath in SEED_FIXTURE_FILES:
        assert fpath.exists(), f"Fixture file does not exist: {fpath}"
        assert fpath.stat().st_size > 0, f"Fixture file is empty (0 bytes): {fpath}"


@pytest.mark.parametrize(
    "fixture_path",
    SEED_FIXTURE_FILES,
    ids=[f.name for f in SEED_FIXTURE_FILES],
)
def test_catalog_seed_fixtures_validate_against_schema(fixture_path: Path):
    """Execute the offline JSON fixture validator on each seed fixture file in data/.

    Asserts that:
    - The file loads cleanly into resource entries
    - validate_fixture_file returns zero errors
    - assert_valid_fixture_file succeeds without raising AssertionError
    """
    errors, entries = validate_fixture_file(fixture_path)
    assert not errors, (
        f"Validation failed on seed fixture '{fixture_path.name}':\n"
        + "\n  * ".join(errors)
    )
    assert len(entries) > 0, f"No entries found in seed fixture file '{fixture_path.name}'"
    validated = assert_valid_fixture_file(fixture_path)
    assert len(validated) == len(entries)


def test_all_seed_records_in_data_have_required_fields():
    """Assert that every resource record in data/ contains required fields (id, title, url, tags, level).

    Enforces required fields:
    - id: positive integer or non-empty string identifier
    - title: non-empty string
    - url: non-empty URL string (or alias 'link')
    - tags: non-empty list of non-empty strings
    - level: supported educational grade band or level specification (or alias 'grade_band')
    """
    records = load_all_data_seed_records()
    assert len(records) > 0, "Zero resource records found across data/ fixtures"

    failures: list[str] = []
    for fpath, idx, entry in records:
        entry_id = entry.get("id", idx)
        for field in REQUIRED_FIELDS:
            if field == "url":
                if "url" not in entry and "link" not in entry:
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Missing required field 'url'/'link'")
                else:
                    url_val = entry.get("url", entry.get("link"))
                    if not isinstance(url_val, str) or not url_val.strip():
                        failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Empty or invalid 'url'/'link'")
            elif field == "level":
                level_val = None
                for alias in ("level", "grade_band", "grade_levels", "grade_level", "grade"):
                    if alias in entry:
                        level_val = entry[alias]
                        break
                if level_val is None:
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Missing required field 'level'")
                elif isinstance(level_val, str) and not level_val.strip():
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field 'level' is empty string")
                elif isinstance(level_val, list) and not level_val:
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field 'level' list is empty")
            elif field not in entry:
                failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Missing required field '{field}'")
            elif entry[field] is None:
                failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field '{field}' is null/None")
            elif isinstance(entry[field], str) and not entry[field].strip():
                failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field '{field}' is empty string")
            elif field == "tags":
                if not isinstance(entry["tags"], list):
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field 'tags' must be a list")
                elif len(entry["tags"]) == 0:
                    failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field 'tags' list is empty")
                else:
                    for t_idx, tag in enumerate(entry["tags"]):
                        if not isinstance(tag, str) or not tag.strip():
                            failures.append(
                                f"[{fpath.name}] Entry {idx} (id={entry_id!r}): Field 'tags' item at index {t_idx} is empty or not string"
                            )

    assert not failures, (
        f"Missing or invalid required fields in data/ seed fixtures:\n"
        + "\n  * ".join(failures)
    )


def test_all_seed_records_in_data_url_conformance_offline():
    """Assert all URLs in data/ fixtures conform to offline format specifications.

    Enforces:
    - Supported scheme ('http', 'https', or 'almanac-original')
    - Valid host/netloc (no missing domain)
    - No whitespace within URL
    - Conforms completely offline via validate_url_format
    """
    records = load_all_data_seed_records()
    assert len(records) > 0, "No records loaded"

    failures: list[str] = []
    for fpath, idx, entry in records:
        entry_id = entry.get("id", idx)
        raw_url = entry.get("url", entry.get("link"))
        try:
            validated = validate_url_format(raw_url)
            assert validated == raw_url.strip()
        except Exception as exc:
            failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}, url={raw_url!r}): {str(exc)}")

    assert not failures, (
        f"Invalid URL formats found in data/ fixtures:\n"
        + "\n  * ".join(failures)
    )


def test_all_seed_records_in_data_tags_conformance():
    """Assert all tags in data/ fixtures are non-empty lists of valid non-empty strings."""
    records = load_all_data_seed_records()
    assert len(records) > 0

    failures: list[str] = []
    for fpath, idx, entry in records:
        entry_id = entry.get("id", idx)
        tags = entry.get("tags")
        if not isinstance(tags, list) or len(tags) == 0:
            failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): invalid tags: {tags!r}")
            continue
        for t_idx, tag in enumerate(tags):
            if not isinstance(tag, str) or not tag.strip():
                failures.append(
                    f"[{fpath.name}] Entry {idx} (id={entry_id!r}): tag at index {t_idx} is empty: {tag!r}"
                )

    assert not failures, (
        f"Invalid tags found in data/ fixtures:\n"
        + "\n  * ".join(failures)
    )


def test_all_seed_records_in_data_level_conformance():
    """Assert all level specifications in data/ fixtures belong to supported educational bands/levels."""
    records = load_all_data_seed_records()
    assert len(records) > 0

    failures: list[str] = []
    for fpath, idx, entry in records:
        entry_id = entry.get("id", idx)
        level_val = None
        for alias in ("level", "grade_band", "grade_levels", "grade_level", "grade"):
            if alias in entry:
                level_val = entry[alias]
                break

        if level_val is None:
            failures.append(f"[{fpath.name}] Entry {idx} (id={entry_id!r}): missing level")
        elif isinstance(level_val, str):
            if level_val.strip() not in SUPPORTED_LEVELS:
                failures.append(
                    f"[{fpath.name}] Entry {idx} (id={entry_id!r}): unsupported level '{level_val}'"
                )
        elif isinstance(level_val, list):
            for item in level_val:
                if not isinstance(item, str) or item.strip() not in SUPPORTED_LEVELS:
                    failures.append(
                        f"[{fpath.name}] Entry {idx} (id={entry_id!r}): unsupported level list item '{item}'"
                    )
        else:
            failures.append(
                f"[{fpath.name}] Entry {idx} (id={entry_id!r}): invalid level type {type(level_val).__name__}"
            )

    assert not failures, (
        f"Invalid level specifications in data/ fixtures:\n"
        + "\n  * ".join(failures)
    )


def test_no_network_calls_during_fixture_validation(monkeypatch):
    """Verify that fixture validation executes strictly offline without attempting network operations.

    Monkeypatches socket.socket.connect and urllib.request.urlopen to raise RuntimeError if called.
    """
    def forbidden_network(*args, **kwargs):
        raise RuntimeError("Network operation attempted during offline fixture validation")

    monkeypatch.setattr(socket.socket, "connect", forbidden_network)
    monkeypatch.setattr(urllib.request, "urlopen", forbidden_network)

    # Validate all discovered fixture files with network blocked
    for fpath in SEED_FIXTURE_FILES:
        errors, entries = validate_fixture_file(fpath)
        assert not errors, f"Offline validation failed on {fpath.name}: {errors}"
        assert len(entries) > 0


def test_all_seed_records_batch_regression_suite():
    """Batch execute the JSON fixture validator across all seed fixture files in data/.

    Asserts zero schema regression failures across all discovered seed fixtures.
    """
    all_files = find_all_seed_fixtures()
    assert len(all_files) > 0, "No seed fixture files found in data/"

    failures: dict[str, list[str]] = {}
    total_entries_checked = 0

    for fixture_file in all_files:
        errors, entries = validate_fixture_file(fixture_file)
        total_entries_checked += len(entries)
        if errors:
            failures[str(fixture_file)] = errors
        assert_valid_fixture_file(fixture_file)

    assert total_entries_checked > 0, "Zero entries validated across seed fixtures"
    assert not failures, f"Schema regression detected across seed fixtures: {failures}"


# ==============================================================================
# REGRESSION FAILURE TESTS: Verifies validator rejects invalid inputs with diffs
# ==============================================================================


def test_regression_missing_required_fields_fails_with_diff():
    """Assert that omitting any required field (id, title, url, tags, level) triggers an informative diff."""
    base_entry = {
        "id": 901,
        "title": "Middle School Physical Science",
        "url": "https://example.edu/science/physics",
        "tags": ["physics", "forces", "motion"],
        "level": "6-8",
        "description": "Interactive physics exploration on forces and motion.",
    }

    for req_field in REQUIRED_FIELDS:
        malformed = {k: v for k, v in base_entry.items() if k != req_field}
        errors = validate_catalog_entry(malformed)
        assert any(req_field in err.lower() for err in errors), (
            f"Expected error for omitted '{req_field}', got: {errors}"
        )

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(malformed)
        err_msg = str(exc_info.value)
        assert "Informative Diff:" in err_msg
        assert f"[-] {req_field}: <MISSING FROM FIXTURE>" in err_msg


def test_regression_invalid_id_type_or_value_fails_with_diff():
    """Assert that invalid ID types and non-positive numbers fail validation."""
    base = {
        "title": "Valid Title",
        "url": "https://example.com/res",
        "tags": ["tag-one"],
        "level": "3-5",
    }

    invalid_ids = [0, -1, -99, "", "   ", None, True, False, 3.14, [], {}]
    for bad_id in invalid_ids:
        malformed = dict(base, id=bad_id)
        errors = validate_catalog_entry(malformed)
        assert any("id" in e.lower() for e in errors), f"Expected id error for {bad_id!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(malformed)
        assert "id" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_regression_invalid_url_scheme_fails_with_diff():
    """Assert that unsupported URL schemes fail validation with informative diffs."""
    base = {
        "id": 902,
        "title": "History Resource",
        "tags": ["history"],
        "level": "9-12",
    }

    invalid_urls = [
        "ftp://example.com/file",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "not-a-url",
        "https://",
        "https://example .com/spaces in url",
        "almanac-original:// bad-spaces",
        "",
        "   ",
        None,
    ]

    for bad_url in invalid_urls:
        malformed = dict(base, url=bad_url)
        errors = validate_catalog_entry(malformed)
        assert any("url" in e.lower() for e in errors), f"Expected URL error for {bad_url!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(malformed)
        assert "url" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_regression_invalid_tags_fails_with_diff():
    """Assert that invalid tags (empty list, non-list, non-string items) fail validation."""
    base = {
        "id": 903,
        "title": "Math Lab",
        "url": "https://example.com/math",
        "level": "K-2",
    }

    invalid_tag_sets = [
        [],
        None,
        "single-tag-string",
        12345,
        ["valid-tag", ""],
        ["valid-tag", "   "],
        ["valid-tag", None],
        ["valid-tag", 123],
        [[]],
    ]

    for bad_tags in invalid_tag_sets:
        malformed = dict(base, tags=bad_tags)
        errors = validate_catalog_entry(malformed)
        assert any("tags" in e.lower() for e in errors), f"Expected tags error for {bad_tags!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(malformed)
        assert "tags" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_regression_invalid_level_fails_with_diff():
    """Assert that unsupported or malformed educational levels fail validation."""
    base = {
        "id": 904,
        "title": "Reading Workshop",
        "url": "https://example.com/ela",
        "tags": ["reading", "ela"],
    }

    invalid_levels = [
        "Grade 99",
        "Elementary",
        "Middle School",
        "K-14",
        "Toddler",
        "",
        "   ",
        None,
        123,
        [],
        ["K-2", "InvalidLevel"],
    ]

    for bad_level in invalid_levels:
        malformed = dict(base, level=bad_level)
        errors = validate_catalog_entry(malformed)
        assert any("level" in e.lower() for e in errors), f"Expected level error for {bad_level!r}"

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(malformed)
        assert "level" in str(exc_info.value).lower()
        assert "Informative Diff:" in str(exc_info.value)


def test_regression_non_dict_entry_fails_with_diff():
    """Assert that non-dict entries fail validation with an informative diff."""
    for invalid_entry in ("a string", 12345, ["list"], True, None):
        errors = validate_catalog_entry(invalid_entry)
        assert any("object (dict)" in e.lower() for e in errors)

        with pytest.raises(AssertionError) as exc_info:
            assert_valid_catalog_entry(invalid_entry)
        assert "Expected entry type: dict" in str(exc_info.value)


def test_regression_corrupted_json_syntax_fails(tmp_path: Path):
    """Assert that malformed JSON files raise ValueError with clear syntax diagnostics."""
    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{ unquoted_key: 123, broken... ", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        load_fixture_file(bad_json)
    assert "Malformed JSON syntax" in str(exc_info.value)

    errors, entries = validate_fixture_file(bad_json)
    assert len(errors) > 0
    assert "Failed to load fixture file" in errors[0]


def test_pydantic_schema_direct_model_validation():
    """Verify that CatalogResourceSchema validates cleanly and aliases work as expected."""
    # Using 'link' for url and 'grade_band' for level
    aliased_data = {
        "id": "res-direct-001",
        "title": "Direct Pydantic Model Test",
        "link": "https://example.org/resource",
        "tags": ["testing", "schema"],
        "grade_band": "3-5",
    }
    model = CatalogResourceSchema(**aliased_data)
    assert model.id == "res-direct-001"
    assert model.title == "Direct Pydantic Model Test"
    assert model.url == "https://example.org/resource"
    assert model.tags == ["testing", "schema"]
    assert model.level == "3-5"

    # Using 'url' and 'level' directly
    canonical_data = {
        "id": 42,
        "title": "Canonical Field Names Test",
        "url": "almanac-original://prek/sensory-activity",
        "tags": ["early-childhood", "sensory"],
        "level": "PreK",
    }
    model2 = CatalogResourceSchema(**canonical_data)
    assert model2.id == 42
    assert model2.title == "Canonical Field Names Test"
    assert model2.url == "almanac-original://prek/sensory-activity"
    assert model2.tags == ["early-childhood", "sensory"]
    assert model2.level == "PreK"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
