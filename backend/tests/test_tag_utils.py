"""Unit tests for tag normalization utility in backend/tag_utils.py."""

from __future__ import annotations

from pathlib import Path
import sys
import pytest

# Ensure backend root and repo root are on sys.path for clean imports
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
_REPO_ROOT = _BACKEND_DIR.parent

for p in (str(_BACKEND_DIR), str(_REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from tag_utils import normalize_tag, normalize_tag_list
except ImportError:
    from backend.tag_utils import normalize_tag, normalize_tag_list


# ==============================================================================
# Unit Tests: Mixed Cases
# ==============================================================================


def test_normalize_tag_mixed_cases():
    """Verify normalize_tag converts uppercase, TitleCase, camelCase to lowercase."""
    assert normalize_tag("Math") == "math"
    assert normalize_tag("SCIENCE") == "science"
    assert normalize_tag("HandsOn") == "handson"
    assert normalize_tag("STEM") == "stem"
    assert normalize_tag("cOMpUtEr ScIeNcE") == "computer science"


def test_normalize_tag_list_mixed_cases():
    """Verify normalize_tag_list collapses case variations to the lowercase form."""
    tags = ["Math", "MATH", "math", "mAth"]
    assert normalize_tag_list(tags) == ["math"]

    mixed_catalog = ["Algebra", "GEOMETRY", "algebra", "Trigonometry", "geometry"]
    assert normalize_tag_list(mixed_catalog) == ["algebra", "geometry", "trigonometry"]


# ==============================================================================
# Unit Tests: Hyphens, Underscores, and Spacing
# ==============================================================================


def test_normalize_tag_hyphens_and_underscores():
    """Verify hyphens and underscores are replaced with single spaces."""
    assert normalize_tag("hands-on") == "hands on"
    assert normalize_tag("Hands-On") == "hands on"
    assert normalize_tag("science_experiments") == "science experiments"
    assert normalize_tag("k-12_math") == "k 12 math"
    assert normalize_tag("pre-k") == "pre k"
    assert normalize_tag("project_based_learning") == "project based learning"


def test_normalize_tag_consecutive_delimiters():
    """Verify runs of hyphens, underscores, and spaces collapse to a single space."""
    assert normalize_tag("k--12") == "k 12"
    assert normalize_tag("data___science") == "data science"
    assert normalize_tag("deep-_-learning") == "deep learning"
    assert normalize_tag("science - experiments") == "science experiments"
    assert normalize_tag("math _ geometry") == "math geometry"
    assert normalize_tag("  -  spaced  -  out  _  ") == "spaced out"


def test_normalize_tag_surrounding_whitespace():
    """Verify surrounding whitespace is stripped."""
    assert normalize_tag("  math  ") == "math"
    assert normalize_tag("\tscience\n") == "science"
    assert normalize_tag("   algebra   geometry   ") == "algebra geometry"


# ==============================================================================
# Unit Tests: Unicode Spaces
# ==============================================================================


def test_normalize_tag_unicode_spaces():
    """Verify various Unicode whitespace characters are handled, stripped, and collapsed."""
    # \u00a0: Non-breaking space
    assert normalize_tag("math\u00a0education") == "math education"
    assert normalize_tag("\u00a0science\u00a0") == "science"

    # \u2002: En space, \u2003: Em space
    assert normalize_tag("physics\u2002chemistry") == "physics chemistry"
    assert normalize_tag("physics\u2003chemistry") == "physics chemistry"
    assert normalize_tag("\u2003biology\u2003") == "biology"

    # \u3000: Ideographic space
    assert normalize_tag("art\u3000design") == "art design"
    assert normalize_tag("\u3000world history\u3000") == "world history"

    # \u2009: Thin space, \u202f: Narrow no-break space, \u205f: Medium mathematical space
    assert normalize_tag("social\u2009studies") == "social studies"
    assert normalize_tag("reading\u202fcomprehension") == "reading comprehension"
    assert normalize_tag("stem\u205fsteam") == "stem steam"

    # \u200b: Zero-width space, \ufeff: BOM
    assert normalize_tag("\u200bhello\u200b") == "hello"
    assert normalize_tag("\ufeffcivics") == "civics"


def test_normalize_tag_list_unicode_spaces():
    """Verify tag list deduplicates across Unicode space representations."""
    tags = [
        "math\u00a0education",
        "math education",
        "math\u2003education",
        "science\u3000experiments",
        "science experiments",
    ]
    assert normalize_tag_list(tags) == ["math education", "science experiments"]


# ==============================================================================
# Unit Tests: Empty Strings and Invalid Inputs
# ==============================================================================


def test_normalize_tag_empty_and_whitespace():
    """Verify empty string or whitespace-only returns empty string."""
    assert normalize_tag("") == ""
    assert normalize_tag("   ") == ""
    assert normalize_tag("\t\n") == ""
    assert normalize_tag("\u00a0\u2003\u3000") == ""
    assert normalize_tag("---") == ""
    assert normalize_tag("___") == ""
    assert normalize_tag(" - _ - ") == ""


def test_normalize_tag_invalid_types():
    """Verify non-string inputs safely return empty string."""
    assert normalize_tag(None) == ""  # type: ignore[arg-type]
    assert normalize_tag(123) == ""  # type: ignore[arg-type]
    assert normalize_tag(["math"]) == ""  # type: ignore[arg-type]


def test_normalize_tag_list_empty_and_filtered():
    """Verify normalize_tag_list excludes empty, whitespace-only, and invalid tags."""
    assert normalize_tag_list([]) == []
    assert normalize_tag_list([""]) == []
    assert normalize_tag_list(["", "   ", "---", "\u00a0"]) == []
    assert normalize_tag_list(None) == []  # type: ignore[arg-type]
    assert normalize_tag_list("not a list") == []  # type: ignore[arg-type]

    tags = ["math", "", "  ", "science", "---", "biology", None, 42]  # type: ignore[list-item]
    assert normalize_tag_list(tags) == ["math", "science", "biology"]


# ==============================================================================
# Unit Tests: Duplicate Removal & Order Preservation
# ==============================================================================


def test_normalize_tag_list_deduplication_and_order():
    """Verify identical tags are deduplicated while strictly preserving first-seen order."""
    tags = [
        "Physics",
        "Chemistry",
        "Biology",
        "physics",
        "CHEMISTRY",
        "Astronomy",
        "biology",
    ]
    expected = ["physics", "chemistry", "biology", "astronomy"]
    assert normalize_tag_list(tags) == expected


def test_normalize_tag_list_deduplication_across_formats():
    """Verify deduplication works across combinations of case, hyphens, and underscores."""
    tags = [
        "Hands-On",
        "hands_on",
        "hands on",
        "HANDS-ON",
        "Project-Based-Learning",
        "project_based_learning",
        "project based learning",
    ]
    expected = ["hands on", "project based learning"]
    assert normalize_tag_list(tags) == expected


def test_normalize_tag_list_already_normalized():
    """Verify already clean, unique list of tags is returned identically."""
    tags = ["algebra", "calculus", "geometry", "statistics"]
    assert normalize_tag_list(tags) == tags
