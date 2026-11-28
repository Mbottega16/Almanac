"""Unit tests for flag_dead_links.py ensuring uncheckable and Almanac Original links are bypassed."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch

import pytest

# Ensure backend root is on sys.path
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from scripts.check_links import _checkable as check_links_checkable, SEED_FILE
from scripts.flag_dead_links import _checkable, main


def test_imports_checkable():
    """Verify flag_dead_links imports and re-uses _checkable from scripts.check_links."""
    assert _checkable is check_links_checkable
    assert _checkable("https://example.com/valid") is True
    assert _checkable("http://example.org/valid") is True
    assert _checkable("almanac-original://prek/all-about-me/day-1") is False
    assert _checkable("/internal/relative-path") is False
    assert _checkable("") is False
    assert _checkable(None) is False


def test_flag_dead_links_bypasses_originals_and_internal_links():
    """Verify that flag_dead_links.main() never dispatches Almanac Original or internal URLs to classify."""
    sample_seed_rows = [
        {"title": "Valid HTTPS Resource", "link": "https://example.com/lesson-1"},
        {"title": "Valid HTTP Resource", "link": "http://example.org/activity-2"},
        {"title": "Almanac Original PreK", "link": "almanac-original://prek/all-about-me/day-1"},
        {"title": "Almanac Original Kindergarten", "link": "almanac-original://kindergarten/social-studies/lesson-1"},
        {"title": "Internal Path", "link": "/internal/docs"},
        {"title": "Empty URL", "link": ""},
        {"title": "FTP Resource", "link": "ftp://files.example.com/guide.pdf"},
        {"title": "Mailto Link", "link": "mailto:contact@example.com"},
    ]

    dispatched_links: list[str] = []

    def fake_classify(link: str, timeout: int):
        dispatched_links.append(link)
        return "ok", ""

    mock_write_status = MagicMock()

    mock_seed = MagicMock()
    mock_seed.read_text.return_value = json.dumps(sample_seed_rows)

    with (
        patch("scripts.flag_dead_links.SEED_FILE", mock_seed),
        patch("scripts.flag_dead_links.classify", side_effect=fake_classify),
        patch("scripts.flag_dead_links.write_status", mock_write_status),
    ):
        main()

    # Verify that only valid web links (http / https) were dispatched
    assert dispatched_links == [
        "https://example.com/lesson-1",
        "http://example.org/activity-2",
    ]

    # Verify none of the original or internal links were dispatched
    for uncheckable in [
        "almanac-original://prek/all-about-me/day-1",
        "almanac-original://kindergarten/social-studies/lesson-1",
        "/internal/docs",
        "",
        "ftp://files.example.com/guide.pdf",
        "mailto:contact@example.com",
    ]:
        assert uncheckable not in dispatched_links

    # Verify write_status received only the checkable results
    assert mock_write_status.called
    results = mock_write_status.call_args[0][0]
    written_links = [r["link"] for r in results]
    assert written_links == [
        "https://example.com/lesson-1",
        "http://example.org/activity-2",
    ]


def test_flag_dead_links_dispatches_no_originals_from_actual_seed():
    """Verify against the actual seed file that zero Almanac Original URLs are dispatched."""
    dispatched_links: list[str] = []

    def fake_classify(link: str, timeout: int):
        dispatched_links.append(link)
        return "ok", ""

    mock_write_status = MagicMock()

    with (
        patch("scripts.flag_dead_links.classify", side_effect=fake_classify),
        patch("scripts.flag_dead_links.write_status", mock_write_status),
    ):
        main()

    all_seed_rows = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    original_links = [r["link"] for r in all_seed_rows if r.get("link", "").startswith("almanac-original://")]
    expected_checkable_count = sum(1 for r in all_seed_rows if _checkable(r.get("link")))

    assert len(original_links) > 0, "Seed must contain Almanac Original links"
    assert len(dispatched_links) == expected_checkable_count
    assert all(_checkable(link) for link in dispatched_links)
    assert not any(link.startswith("almanac-original://") for link in dispatched_links)
