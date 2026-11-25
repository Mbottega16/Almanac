"""Tests for resource tag normalization in offline JSON fixtures."""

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

from scripts.normalize_tags import (
    find_default_data_dir,
    main,
    normalize_fixture_data,
    normalize_fixture_file,
    normalize_resource_entry,
    normalize_tags,
    scan_and_normalize_fixtures,
    to_kebab_case,
)


# ==============================================================================
# Unit Tests: to_kebab_case
# ==============================================================================


def test_to_kebab_case_standard_cases():
    """Verify standard tag transformations to lowercase kebab-case."""
    assert to_kebab_case("K-12 Math") == "k-12-math"
    assert to_kebab_case("Science Experiments") == "science-experiments"
    assert to_kebab_case("Hands-On") == "hands-on"
    assert to_kebab_case("reading comprehension") == "reading-comprehension"
    assert to_kebab_case("STEM/STEAM") == "stem-steam"
    assert to_kebab_case("science_experiments") == "science-experiments"
    assert to_kebab_case("ScienceExperiments") == "science-experiments"
    assert to_kebab_case("HTMLParser") == "html-parser"
    assert to_kebab_case("3D-Printing") == "3d-printing"
    assert to_kebab_case("Pre-K") == "pre-k"
    assert to_kebab_case("u.s. history") == "u-s-history"
    assert to_kebab_case("K-12") == "k-12"
    assert to_kebab_case("math") == "math"


def test_to_kebab_case_whitespace_and_delimiters():
    """Verify handling of irregular whitespace, delimiters, and surrounding punctuation."""
    assert to_kebab_case("  K-12   Math  ") == "k-12-math"
    assert to_kebab_case("---k-12-math---") == "k-12-math"
    assert to_kebab_case("Science & Technology") == "science-technology"
    assert to_kebab_case("Math / Geometry (3D)") == "math-geometry-3d"
    assert to_kebab_case("multiple___underscores") == "multiple-underscores"
    assert to_kebab_case("already-kebab-case") == "already-kebab-case"


def test_to_kebab_case_empty_and_invalid():
    """Verify empty or non-string inputs return empty string."""
    assert to_kebab_case("") == ""
    assert to_kebab_case("   ") == ""
    assert to_kebab_case("---") == ""
    assert to_kebab_case(None) == ""  # type: ignore[arg-type]
    assert to_kebab_case(123) == ""  # type: ignore[arg-type]


# ==============================================================================
# Unit Tests: normalize_tags (deduplication & sorting)
# ==============================================================================


def test_normalize_tags_deduplication():
    """Verify tags are deduplicated case-insensitively per entry."""
    tags = [
        "K-12 Math",
        "k-12-math",
        "K-12-MATH",
        "Science Experiments",
        "science-experiments",
    ]
    result = normalize_tags(tags)
    assert result == ["k-12-math", "science-experiments"]


def test_normalize_tags_sorting():
    """Verify normalized tags are returned in alphabetical order."""
    tags = [
        "Science Experiments",
        "k-12-math",
        "Algebra",
        "Biology",
        "Hands-On",
    ]
    result = normalize_tags(tags)
    assert result == [
        "algebra",
        "biology",
        "hands-on",
        "k-12-math",
        "science-experiments",
    ]


def test_normalize_tags_empty_and_filter():
    """Verify empty and non-string tags are filtered out."""
    tags = ["math", "", "   ", "---", "science", None, 42]  # type: ignore[list-item]
    result = normalize_tags(tags)  # type: ignore[arg-type]
    assert result == ["math", "science"]
    assert normalize_tags([]) == []
    assert normalize_tags(None) == []  # type: ignore[arg-type]


# ==============================================================================
# Unit Tests: normalize_resource_entry (schema preservation)
# ==============================================================================


def test_normalize_resource_entry_preserves_all_other_keys():
    """Verify non-tag fields are untouched and no schema keys are modified."""
    entry = {
        "id": 101,
        "title": "Interactive Geometry and Fractions Lab",
        "url": "https://example.edu/math/fractions-lab",
        "format": "activity",
        "extra_custom_field": {"nested": True, "value": [1, 2, 3]},
        "tags": ["Fractions", "K-12 Math", "fractions"],
    }
    normalized, changed = normalize_resource_entry(entry)
    assert changed is True
    assert normalized["id"] == 101
    assert normalized["title"] == "Interactive Geometry and Fractions Lab"
    assert normalized["url"] == "https://example.edu/math/fractions-lab"
    assert normalized["format"] == "activity"
    assert normalized["extra_custom_field"] == {"nested": True, "value": [1, 2, 3]}
    assert normalized["tags"] == ["fractions", "k-12-math"]


def test_normalize_resource_entry_already_clean():
    """Verify that already clean tags report changed=False."""
    entry = {
        "id": 1,
        "title": "Clean Entry",
        "url": "https://example.org",
        "format": "lesson",
        "tags": ["fractions", "geometry", "k-12-math"],
    }
    _, changed = normalize_resource_entry(entry)
    assert changed is False


# ==============================================================================
# Unit Tests: normalize_fixture_data (list, dict with resources, single dict)
# ==============================================================================


def test_normalize_fixture_data_array_structure():
    """Verify normalization on JSON array of resources."""
    data = [
        {"id": 1, "tags": ["Science Experiments", "hands-on"]},
        {"id": 2, "tags": ["K-12 Math", "K-12 Math"]},
    ]
    normalized, changed, mod_count = normalize_fixture_data(data)
    assert changed is True
    assert mod_count == 2
    assert normalized[0]["tags"] == ["hands-on", "science-experiments"]
    assert normalized[1]["tags"] == ["k-12-math"]


def test_normalize_fixture_data_resources_wrapper_dict():
    """Verify normalization on JSON object with 'resources' array."""
    data = {
        "metadata": {"version": 1},
        "resources": [
            {"id": 1, "tags": ["Reading Comprehension", "reading comprehension"]},
        ],
    }
    normalized, changed, mod_count = normalize_fixture_data(data)
    assert changed is True
    assert mod_count == 1
    assert normalized["resources"][0]["tags"] == ["reading-comprehension"]
    assert normalized["metadata"] == {"version": 1}


# ==============================================================================
# File and CLI Tests
# ==============================================================================


def test_normalize_fixture_file_in_place(tmp_path: Path):
    """Verify normalizing a file in-place preserves 2-space JSON formatting."""
    file_path = tmp_path / "test_fixture.json"
    initial_content = [
        {
            "id": "item-1",
            "title": "Sample Resource",
            "url": "https://example.com/test",
            "tags": ["Science Experiments", "K-12 Math", "science-experiments"],
            "format": "lesson",
        }
    ]
    file_path.write_text(json.dumps(initial_content, indent=4), encoding="utf-8")

    changed, total, mod = normalize_fixture_file(file_path, in_place=True)
    assert changed is True
    assert total == 1
    assert mod == 1

    updated_text = file_path.read_text(encoding="utf-8")
    assert updated_text.endswith("\n")
    # Verify 2-space indentation
    assert '  {\n    "id": "item-1"' in updated_text or '  "id": "item-1"' in updated_text
    reloaded = json.loads(updated_text)
    assert reloaded[0]["tags"] == ["k-12-math", "science-experiments"]

    # Re-running on clean file reports no changes
    changed2, total2, mod2 = normalize_fixture_file(file_path, in_place=True)
    assert changed2 is False
    assert mod2 == 0


def test_cli_check_mode(tmp_path: Path):
    """Verify --check returns exit code 1 on unnormalized files, 0 on clean files."""
    file_path = tmp_path / "check_test.json"
    file_path.write_text(
        json.dumps([{"id": 1, "tags": ["K-12 Math"], "format": "activity"}]),
        encoding="utf-8",
    )

    # In check mode, unnormalized file exits with 1 and does not modify the file
    exit_code_dirty = main([str(file_path), "--check"])
    assert exit_code_dirty == 1
    content_after_check = json.loads(file_path.read_text(encoding="utf-8"))
    assert content_after_check[0]["tags"] == ["K-12 Math"]

    # Normalize file
    exit_code_fix = main([str(file_path)])
    assert exit_code_fix == 0

    # Clean file passes check mode with 0
    exit_code_clean = main([str(file_path), "--check"])
    assert exit_code_clean == 0


def test_existing_data_fixtures_in_backend_data_are_normalized():
    """Verify all offline JSON resource fixtures in backend/data/ have uniform lowercase tags.

    Asserts that:
    - Every tag is lowercase kebab-case (no uppercase, no spaces, no underscores)
    - Tags are deduplicated per entry
    - Tags are sorted alphabetically
    - Valid JSON syntax and structure
    """
    data_dir = find_default_data_dir()
    assert data_dir.exists(), f"Directory not found: {data_dir}"

    json_files = sorted(data_dir.glob("*.json"))
    assert len(json_files) > 0, f"Expected at least one JSON fixture file in {data_dir}"

    for jf in json_files:
        data = json.loads(jf.read_text(encoding="utf-8"))
        entries = (
            data
            if isinstance(data, list)
            else (data.get("resources", []) if isinstance(data, dict) else [data])
        )

        for idx, entry in enumerate(entries):
            tags = entry.get("tags")
            assert isinstance(tags, list), f"[{jf.name}] Entry {idx} tags must be a list"
            for t in tags:
                assert isinstance(t, str), f"[{jf.name}] Entry {idx} tag must be string: {t!r}"
                assert t == t.lower(), f"[{jf.name}] Entry {idx} tag must be lowercase: {t!r}"
                assert " " not in t, f"[{jf.name}] Entry {idx} tag must not contain spaces: {t!r}"
                assert "_" not in t, f"[{jf.name}] Entry {idx} tag must not contain underscores: {t!r}"
                assert to_kebab_case(t) == t, f"[{jf.name}] Entry {idx} tag must be kebab-case: {t!r}"

            # Deduplicated and sorted check
            assert tags == sorted(list(set(tags))), (
                f"[{jf.name}] Entry {idx} tags must be deduplicated and sorted alphabetically: {tags}"
            )


def test_all_fixture_directories_have_normalized_tags():
    """Verify all offline JSON resource fixtures in backend/data/ and backend/tests/fixtures/
    (and backend/data/fixtures/) have uniform lowercase tags.

    Asserts that:
    - Every tag is lowercase kebab-case (no uppercase, no spaces, no underscores)
    - Tags are deduplicated per entry
    - Tags are sorted alphabetically
    - Valid JSON syntax and structure
    """
    target_dirs = [
        _BACKEND_DIR / "data",
        _BACKEND_DIR / "data" / "fixtures",
        _TESTS_DIR / "fixtures",
    ]

    checked_file_count = 0
    for d in target_dirs:
        if not d.exists() or not d.is_dir():
            continue
        for jf in sorted(d.glob("*.json")):
            checked_file_count += 1
            data = json.loads(jf.read_text(encoding="utf-8"))
            entries = (
                data
                if isinstance(data, list)
                else (data.get("resources", []) if isinstance(data, dict) else [data])
            )
            for idx, entry in enumerate(entries):
                tags = entry.get("tags")
                assert isinstance(tags, list), f"[{jf.name}] Entry {idx} tags must be a list"
                for t in tags:
                    assert isinstance(t, str), f"[{jf.name}] Entry {idx} tag must be string: {t!r}"
                    assert t == t.lower(), f"[{jf.name}] Entry {idx} tag must be lowercase: {t!r}"
                    assert " " not in t, f"[{jf.name}] Entry {idx} tag must not contain spaces: {t!r}"
                    assert "_" not in t, f"[{jf.name}] Entry {idx} tag must not contain underscores: {t!r}"
                    assert to_kebab_case(t) == t, f"[{jf.name}] Entry {idx} tag must be kebab-case: {t!r}"

                assert tags == sorted(list(set(tags))), (
                    f"[{jf.name}] Entry {idx} tags must be deduplicated and sorted alphabetically: {tags}"
                )

    assert checked_file_count >= 5, f"Expected at least 5 fixture files checked, found {checked_file_count}"
