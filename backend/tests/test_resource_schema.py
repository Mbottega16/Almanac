"""Offline pytest validation suite for catalog Resource schema.

Validates that all catalog entries adhere to the Resource schema:
- Non-empty id: integer or non-empty string identifier (positive integer or trimmed string)
- Valid title: non-empty string title (trimmed length > 0)
- Normalized URL format: conforming URL scheme (http, https, almanac-original), valid
  host/netloc, no whitespace, matching standard URI pattern
- Valid non-empty tags array: list of non-empty strings with at least one element
- Supported grade levels: valid grade band or grade level conforming to supported standards

Ensures that:
- The entire catalog dataset passes schema validation with zero violations
- Clear assertion failure reports are generated for malformed entries
- Comprehensive edge-case unit tests verify individual validation rules
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sqlite3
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

from app.services.links import canonical_link

SEED_DIR = _BACKEND_DIR / "seed"
CANONICAL_SEED_JSON = SEED_DIR / "almanac-seed.json"
CANONICAL_SEED_DB = SEED_DIR / "almanac-seed.db"
DATA_DIR = _BACKEND_DIR / "data"

# Supported grade specifications
SUPPORTED_GRADE_BANDS = {
    "PreK",
    "K-2",
    "3-5",
    "6-8",
    "9-12",
    "HigherEd/Adult",
    "All",
}

INDIVIDUAL_GRADE_LEVELS = {
    "PreK",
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

SUPPORTED_GRADE_LEVELS = SUPPORTED_GRADE_BANDS | INDIVIDUAL_GRADE_LEVELS

# URL regex for standard web URLs: requires http or https, valid host/netloc, no whitespace
HTTP_URL_REGEX = re.compile(
    r"^(?:https?://(?:[a-zA-Z0-9\-._~%!$&'()*+,;=]+(?::[0-9]+)?)"
    r"(?:/[a-zA-Z0-9\-._~%!$&'()*+,;=:@/]*)*"
    r"(?:\?[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?"
    r"(?:#[a-zA-Z0-9\-._~%!$&'()*+,;=:@/?]*)?)$"
)

# Almanac Originals regex: almanac-original://<path>
ORIGINAL_URL_REGEX = re.compile(r"^almanac-original://[a-zA-Z0-9_\-\./]+$")


class ResourceSchema(BaseModel):
    """Pydantic model validating catalog resource entries.

    Enforces:
    - id: non-empty integer or string
    - title: valid non-empty string
    - url: normalized URL conforming to http/https/almanac-original schemes
    - tags: non-empty list of non-empty strings
    - grade_levels: supported grade band or level specification
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    id: int | str
    title: str
    url: str = Field(..., validation_alias=AliasChoices("url", "link"))
    tags: list[str]
    grade_levels: str | list[str] = Field(
        ...,
        validation_alias=AliasChoices(
            "grade_levels", "grade_band", "grade_level", "grade"
        ),
    )

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: Any) -> int | str:
        if v is None:
            raise ValueError("id cannot be null/None")
        if isinstance(v, str):
            v_stripped = v.strip()
            if not v_stripped:
                raise ValueError("id cannot be empty or whitespace")
            return v_stripped
        if isinstance(v, int):
            if v <= 0:
                raise ValueError(f"id must be a positive integer, got {v}")
            return v
        raise ValueError(
            f"id must be an integer or non-empty string, got {type(v).__name__}"
        )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Any) -> str:
        if v is None:
            raise ValueError("title cannot be null/None")
        if not isinstance(v, str):
            raise ValueError(f"title must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("title cannot be empty or whitespace")
        return v_stripped

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: Any) -> str:
        if v is None:
            raise ValueError("url cannot be null/None")
        if not isinstance(v, str):
            raise ValueError(f"url must be a string, got {type(v).__name__}")
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("url cannot be empty or whitespace")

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

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v: Any) -> list[str]:
        if not isinstance(v, list):
            raise ValueError(
                f"tags must be an array (list) of strings, got {type(v).__name__}"
            )
        if len(v) == 0:
            raise ValueError("tags array cannot be empty")
        for i, tag in enumerate(v):
            if not isinstance(tag, str):
                raise ValueError(
                    f"tag item at index {i} must be a string, got {type(tag).__name__} ({tag!r})"
                )
            if not tag.strip():
                raise ValueError(
                    f"tag item at index {i} cannot be empty or whitespace"
                )
        return v

    @field_validator("grade_levels")
    @classmethod
    def validate_grade_levels(cls, v: Any) -> str | list[str]:
        if v is None:
            raise ValueError("grade_levels cannot be null/None")
        if isinstance(v, list):
            if not v:
                raise ValueError("grade_levels list cannot be empty")
            for item in v:
                if not isinstance(item, str) or not item.strip():
                    raise ValueError(
                        f"grade_levels item must be a non-empty string, got {item!r}"
                    )
                if item.strip() not in SUPPORTED_GRADE_LEVELS:
                    raise ValueError(
                        f"grade_levels item '{item}' not in supported grade levels: "
                        f"{sorted(SUPPORTED_GRADE_LEVELS)}"
                    )
            return v
        if not isinstance(v, str):
            raise ValueError(
                f"grade_levels must be a string or list of strings, got {type(v).__name__}"
            )
        v_stripped = v.strip()
        if not v_stripped:
            raise ValueError("grade_levels cannot be empty or whitespace")
        if v_stripped not in SUPPORTED_GRADE_LEVELS:
            raise ValueError(
                f"grade_levels '{v_stripped}' not in supported grade levels: "
                f"{sorted(SUPPORTED_GRADE_LEVELS)}"
            )
        return v_stripped


def validate_resource_entry(entry: Any, index: int | None = None) -> list[str]:
    """Validate a single resource entry dict against ResourceSchema.

    Returns a list of error strings, or an empty list if valid.
    """
    errors: list[str] = []
    if not isinstance(entry, dict):
        return [f"Entry must be a dict/object, got {type(entry).__name__}"]

    try:
        ResourceSchema(**entry)
    except ValidationError as exc:
        for err in exc.errors():
            loc = " -> ".join(str(p) for p in err["loc"])
            msg = err["msg"]
            errors.append(f"Field '{loc}': {msg}")
    except Exception as exc:
        errors.append(f"Unexpected validation error: {str(exc)}")
    return errors


def load_catalog_entries_from_db(
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Load all catalog entries with tags and grades from SQLite database."""
    target_path = Path(db_path) if db_path else CANONICAL_SEED_DB
    if not target_path.exists():
        # Check fallback data path
        alt_path = DATA_DIR / "almanac.db"
        if alt_path.exists():
            target_path = alt_path
        else:
            return []

    conn = sqlite3.connect(str(target_path))
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT r.id, r.title, r.link, r.grade_band,
                   GROUP_CONCAT(t.name, '|||') as tags_str
            FROM resources r
            LEFT JOIN resource_tags rt ON r.id = rt.resource_id
            LEFT JOIN tags t ON rt.tag_id = t.id
            GROUP BY r.id
            ORDER BY r.id ASC
            """
        )
        rows = cur.fetchall()
        entries = []
        for row in rows:
            tags = [t.strip() for t in (row[4] or "").split("|||") if t.strip()]
            entries.append(
                {
                    "id": row[0],
                    "title": row[1],
                    "url": row[2],
                    "grade_levels": row[3],
                    "tags": tags,
                }
            )
        return entries
    finally:
        conn.close()


def load_catalog_entries_from_json(
    json_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Load catalog entries from seed JSON file, supplying 1-based index as id if absent."""
    target_path = Path(json_path) if json_path else CANONICAL_SEED_JSON
    if not target_path.exists():
        return []

    raw_data = json.loads(target_path.read_text(encoding="utf-8"))
    if not isinstance(raw_data, list):
        return []

    entries = []
    for idx, item in enumerate(raw_data):
        if not isinstance(item, dict):
            continue
        entry = dict(item)
        if "id" not in entry or entry["id"] is None:
            entry["id"] = idx + 1
        entries.append(entry)
    return entries


def load_all_catalog_entries() -> list[dict[str, Any]]:
    """Load the complete catalog resource dataset (preferring DB, fallback to seed JSON)."""
    db_entries = load_catalog_entries_from_db()
    if db_entries:
        return db_entries
    return load_catalog_entries_from_json()


# ==============================================================================
# PYTEST TEST SUITE
# ==============================================================================


def test_entire_catalog_dataset_conforms_to_resource_schema():
    """Verify that all catalog entries adhere to the Resource schema.

    Enforces:
    - Non-empty id
    - Valid title
    - Normalized URL format
    - Valid non-empty tags array
    - Supported grade levels
    """
    entries = load_all_catalog_entries()
    assert len(entries) >= 2000, f"Expected full catalog dataset (>= 2000 items), got {len(entries)}"

    failures = []
    for idx, entry in enumerate(entries):
        errors = validate_resource_entry(entry, index=idx)
        if errors:
            entry_id = entry.get("id", f"index-{idx}")
            title = entry.get("title", "<missing title>")
            failures.append(f"Entry {idx} (id={entry_id}, title={title!r}): " + "; ".join(errors))

    assert not failures, (
        f"Resource schema validation failed on {len(failures)} catalog entries:\n"
        + "\n".join(failures[:20])
    )


def test_canonical_seed_json_catalog_conformance():
    """Verify that all entries in backend/seed/almanac-seed.json adhere to the Resource schema."""
    assert CANONICAL_SEED_JSON.exists(), f"Missing seed JSON file: {CANONICAL_SEED_JSON}"
    entries = load_catalog_entries_from_json(CANONICAL_SEED_JSON)
    assert len(entries) >= 2000, f"Expected >= 2000 seed entries, got {len(entries)}"

    failures = []
    for idx, entry in enumerate(entries):
        errors = validate_resource_entry(entry, index=idx)
        if errors:
            failures.append(
                f"Seed row {idx} (id={entry.get('id')}, title={entry.get('title')!r}): "
                + "; ".join(errors)
            )

    assert not failures, (
        f"Seed JSON schema validation failed on {len(failures)} entries:\n"
        + "\n".join(failures[:20])
    )


def test_canonical_seed_db_catalog_conformance():
    """Verify that all entries in backend/seed/almanac-seed.db adhere to the Resource schema."""
    if not CANONICAL_SEED_DB.exists():
        pytest.skip(f"Database build artifact {CANONICAL_SEED_DB} not present")

    entries = load_catalog_entries_from_db(CANONICAL_SEED_DB)
    assert len(entries) >= 2000, f"Expected >= 2000 DB entries, got {len(entries)}"

    failures = []
    for idx, entry in enumerate(entries):
        errors = validate_resource_entry(entry, index=idx)
        if errors:
            failures.append(
                f"DB row {idx} (id={entry.get('id')}, title={entry.get('title')!r}): "
                + "; ".join(errors)
            )

    assert not failures, (
        f"Seed DB schema validation failed on {len(failures)} entries:\n"
        + "\n".join(failures[:20])
    )


def test_resource_schema_valid_entry():
    """Verify that a fully specified, compliant resource entry instantiates successfully."""
    valid_data = {
        "id": 101,
        "title": "Fraction Foundations: Visualizing Parts and Wholes",
        "url": "https://example.edu/lessons/fractions",
        "tags": ["math", "fractions", "visual models"],
        "grade_levels": "3-5",
    }
    resource = ResourceSchema(**valid_data)
    assert resource.id == 101
    assert resource.title == "Fraction Foundations: Visualizing Parts and Wholes"
    assert resource.url == "https://example.edu/lessons/fractions"
    assert resource.tags == ["math", "fractions", "visual models"]
    assert resource.grade_levels == "3-5"


def test_resource_schema_alias_handling():
    """Verify alias support: 'link' for 'url' and 'grade_band' for 'grade_levels'."""
    data_with_aliases = {
        "id": "res-unique-42",
        "title": "Plate Tectonics Interactive Simulation",
        "link": "https://example.org/sims/tectonics",
        "tags": ["earth science", "geology", "interactive"],
        "grade_band": "6-8",
    }
    resource = ResourceSchema(**data_with_aliases)
    assert resource.id == "res-unique-42"
    assert resource.url == "https://example.org/sims/tectonics"
    assert resource.grade_levels == "6-8"


def test_resource_schema_non_empty_id():
    """Verify that id must be a positive integer or non-empty string."""
    base = {
        "title": "Valid Title",
        "url": "https://example.com/item",
        "tags": ["tag1"],
        "grade_levels": "PreK",
    }

    # Valid IDs
    assert ResourceSchema(id=1, **base).id == 1
    assert ResourceSchema(id=9999, **base).id == 9999
    assert ResourceSchema(id="res_01", **base).id == "res_01"
    assert ResourceSchema(id="  almanac-entry-1  ", **base).id == "almanac-entry-1"

    # Invalid IDs
    invalid_ids = [None, "", "   ", 0, -1, -100, [], {}, 3.14]
    for bad_id in invalid_ids:
        with pytest.raises(ValidationError) as exc_info:
            ResourceSchema(id=bad_id, **base)
        assert "id" in str(exc_info.value).lower()


def test_resource_schema_valid_title():
    """Verify that title must be a non-empty, non-whitespace string."""
    base = {
        "id": 1,
        "url": "https://example.com/item",
        "tags": ["tag1"],
        "grade_levels": "K-2",
    }

    # Valid titles
    assert ResourceSchema(title="Math Quest", **base).title == "Math Quest"
    assert ResourceSchema(title="  Trimmed Title  ", **base).title == "Trimmed Title"

    # Invalid titles
    invalid_titles = [None, "", "   ", 1234, [], {}]
    for bad_title in invalid_titles:
        with pytest.raises(ValidationError) as exc_info:
            ResourceSchema(title=bad_title, **base)
        assert "title" in str(exc_info.value).lower()


def test_resource_schema_normalized_url_format():
    """Verify normalized URL format requirements: valid scheme, host, and structure."""
    base = {
        "id": 1,
        "title": "Title",
        "tags": ["tag"],
        "grade_levels": "9-12",
    }

    # Valid URLs
    valid_urls = [
        "https://example.com/path",
        "http://sub.domain.org/activity?grade=3#section",
        "almanac-original://prek/all-about-me",
        "almanac-original://k/science/weather-chart",
    ]
    for url in valid_urls:
        res = ResourceSchema(url=url, **base)
        assert res.url == url

    # Invalid URLs
    invalid_urls = [
        None,
        "",
        "   ",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "not-a-valid-url",
        "https://",
        "https://example .com/lesson",
        "almanac-original://",
        "almanac-original:// has spaces",
        12345,
    ]
    for bad_url in invalid_urls:
        with pytest.raises(ValidationError) as exc_info:
            ResourceSchema(url=bad_url, **base)
        assert "url" in str(exc_info.value).lower() or "link" in str(exc_info.value).lower()


def test_resource_schema_valid_non_empty_tags_array():
    """Verify that tags must be an array of non-empty strings with at least one tag."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/resource",
        "grade_levels": "All",
    }

    # Valid tags
    assert ResourceSchema(tags=["science"], **base).tags == ["science"]
    assert ResourceSchema(tags=["math", "fractions", "visuals"], **base).tags == [
        "math",
        "fractions",
        "visuals",
    ]

    # Invalid tags
    invalid_tags = [
        [],  # Empty array
        None,  # Null
        "single-tag-string",  # Not a list
        123,  # Integer
        ["valid", ""],  # Empty string item
        ["valid", "   "],  # Whitespace-only string item
        ["valid", None],  # Null item
        ["valid", 123],  # Non-string item
        [[]],  # Nested list
    ]
    for bad_tags in invalid_tags:
        with pytest.raises(ValidationError) as exc_info:
            ResourceSchema(tags=bad_tags, **base)
        assert "tags" in str(exc_info.value).lower()


def test_resource_schema_supported_grade_levels():
    """Verify that grade_levels must belong to supported grade bands or levels."""
    base = {
        "id": 1,
        "title": "Title",
        "url": "https://example.com/item",
        "tags": ["social studies"],
    }

    # All standard supported grade bands
    for band in SUPPORTED_GRADE_BANDS:
        res = ResourceSchema(grade_levels=band, **base)
        assert res.grade_levels == band

    # Individual grade levels
    for grade in ("PreK", "K", "1", "5", "8", "12", "HigherEd", "Adult"):
        res = ResourceSchema(grade_levels=grade, **base)
        assert res.grade_levels == grade

    # Supported list of grades
    res_list = ResourceSchema(grade_levels=["3-5", "6-8"], **base)
    assert res_list.grade_levels == ["3-5", "6-8"]

    # Invalid grade levels
    invalid_grades = [
        None,
        "",
        "   ",
        "Grade 99",
        "Elementary",
        "Middle School",
        "K-14",
        "Toddler",
        123,
        [],
        ["Valid Band", "Invalid Level 99"],
    ]
    for bad_grade in invalid_grades:
        with pytest.raises(ValidationError) as exc_info:
            ResourceSchema(grade_levels=bad_grade, **base)
        assert (
            "grade" in str(exc_info.value).lower()
            or "band" in str(exc_info.value).lower()
        )


def test_validate_resource_entry_helper_returns_clear_errors():
    """Verify that validate_resource_entry returns descriptive error messages."""
    malformed_entry = {
        "id": 0,  # Invalid id <= 0
        "title": "   ",  # Whitespace title
        "url": "ftp://unsupported.com",  # Bad scheme
        "tags": [],  # Empty tags
        "grade_levels": "NonExistentGrade",  # Unsupported grade
    }
    errors = validate_resource_entry(malformed_entry, index=5)
    assert len(errors) >= 5
    err_str = " ".join(errors).lower()
    assert "id" in err_str
    assert "title" in err_str
    assert "url" in err_str
    assert "tags" in err_str
    assert "grade" in err_str
