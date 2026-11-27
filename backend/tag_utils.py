"""Tag normalization utilities for resource catalog entries.

Provides helper functions to normalize individual tag strings and tag lists:
- Lowercase characters
- Strip surrounding whitespace
- Replace hyphens and underscores with single spaces
- Deduplicate identical tags while preserving insertion order
"""

from __future__ import annotations

import re


def normalize_tag(tag: str) -> str:
    """Normalize a single tag string.

    Transformations:
    - Lowercases all characters.
    - Replaces hyphens and underscores with single spaces.
    - Collapses multiple whitespace characters (including Unicode spaces) into single spaces.
    - Strips leading and trailing whitespace.
    - Returns an empty string for non-string, empty, or whitespace-only inputs.

    Examples:
    - "Math" -> "math"
    - "Hands-On" -> "hands on"
    - "science_experiments" -> "science experiments"
    - "  K-12   Math  " -> "k 12 math"
    - "math\\u00a0education" -> "math education"
    """
    if not isinstance(tag, str):
        return ""
    s = tag.lower()
    s = re.sub(r"[-_]+", " ", s)
    s = re.sub(r"[\s\u200b\ufeff]+", " ", s).strip()
    return s


def normalize_tag_list(tags: list[str]) -> list[str]:
    """Normalize a list of tags.

    Applies normalize_tag to each element, discards empty results,
    and deduplicates identical normalized tags while preserving original order.

    Examples:
    - ["Math", "SCIENCE", "math"] -> ["math", "science"]
    - ["hands-on", "hands_on"] -> ["hands on"]
    - ["", "   ", "biology"] -> ["biology"]
    """
    if not tags or isinstance(tags, (str, bytes)) or not hasattr(tags, "__iter__"):
        return []
    seen: set[str] = set()
    result: list[str] = []
    for t in tags:
        if not isinstance(t, str):
            continue
        norm = normalize_tag(t)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(norm)
    return result
