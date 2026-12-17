"""Score UDL principle tag coverage in the seed library.

Reads the seed JSON and reports, for each UDL principle (Engagement,
Representation, Action & Expression), how many resources carry it and in
which formats. It also checks that every resource has a grade band and a
subject, the two tags the standards decision relies on (CLAUDE.md, 2026-12-17).

Lessons and units carry no default UDL tags on purpose (owner, 2026-11-06), so
untagged lessons and units are counted but never a failure. A row with no scope
counts as a lesson, the API default.

Exits 1 if a principle has no tagged resources, if a principle name is unknown,
or if a row has no grade band or subject. With --strict it also exits 1 when
any resource outside lessons and units has no principle, so it can gate a
harvest PR once those rows are tagged.

Usage (from the backend folder):
    .venv/bin/python scripts/udl_score.py [path/to/almanac-seed.json] [--strict]
"""

import argparse
import json
import pathlib
import sys
from collections import Counter

PRINCIPLES = ("engagement", "representation", "action_expression")
# Scopes with no default UDL tags by the owner's 2026-11-06 decision.
UNTAGGED_BY_DECISION_SCOPES = ("lesson", "unit")
SHOW_OTHER_UNTAGGED = 20
DEFAULT_SEED = pathlib.Path(__file__).resolve().parent.parent / "seed" / "almanac-seed.json"


def _blank(value) -> bool:
    return not (value or "").strip()


def score(rows: list[dict]) -> dict:
    """Return per-principle counts, format breakdown, untagged rows, and missing tags."""
    per_principle = {p: 0 for p in PRINCIPLES}
    formats: dict[str, Counter] = {p: Counter() for p in PRINCIPLES}
    untagged_by_decision: list[str] = []
    untagged_other: list[str] = []
    other_titles: dict[str, str] = {}
    no_grade_band: list[str] = []
    no_subject: list[str] = []
    unknown: Counter = Counter()

    for row in rows:
        link = row.get("link", "?")
        if _blank(row.get("grade_band")):
            no_grade_band.append(link)
        if _blank(row.get("subject")):
            no_subject.append(link)

        tags = row.get("udl_principles") or []
        known = [t for t in tags if t in PRINCIPLES]
        for t in tags:
            if t not in PRINCIPLES:
                unknown[t] += 1
        if not known:
            if (row.get("scope") or "lesson") in UNTAGGED_BY_DECISION_SCOPES:
                untagged_by_decision.append(link)
            else:
                untagged_other.append(link)
                other_titles[link] = row.get("title") or link
            continue
        fmt = row.get("resource_type") or "unspecified"
        for p in known:
            per_principle[p] += 1
            formats[p][fmt] += 1

    return {
        "total": len(rows),
        "per_principle": per_principle,
        "formats": formats,
        "untagged_by_decision": untagged_by_decision,
        "untagged_other": untagged_other,
        "other_titles": other_titles,
        "no_grade_band": no_grade_band,
        "no_subject": no_subject,
        "unknown": unknown,
    }


def problems(result: dict, strict: bool = False) -> list[str]:
    """Human-readable reasons the library fails the check."""
    out = []
    for p in PRINCIPLES:
        if result["per_principle"][p] == 0:
            out.append(f"no resources tagged {p}")
    if strict and result["untagged_other"]:
        out.append(f"{len(result['untagged_other'])} resources outside lessons and units have no UDL principle")
    if result["unknown"]:
        out.append(f"unknown principle names: {dict(result['unknown'])}")
    if result["no_grade_band"]:
        out.append(f"{len(result['no_grade_band'])} resources have no grade band")
    if result["no_subject"]:
        out.append(f"{len(result['no_subject'])} resources have no subject")
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Score UDL tag coverage in the seed library.")
    parser.add_argument("seed", nargs="?", type=pathlib.Path, default=DEFAULT_SEED)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="also fail when a resource outside lessons and units has no UDL principle",
    )
    args = parser.parse_args(argv[1:])

    rows = json.loads(args.seed.read_text(encoding="utf-8"))
    result = score(rows)
    total = result["total"]
    print(f"{total} resources in {args.seed.name}")
    for p in PRINCIPLES:
        n = result["per_principle"][p]
        pct = (100 * n / total) if total else 0.0
        top = ", ".join(f"{f} {c}" for f, c in result["formats"][p].most_common(3))
        print(f"  {p:<20} {n:>5} ({pct:4.1f}%)  top formats: {top or '-'}")

    by_decision = len(result["untagged_by_decision"])
    other = result["untagged_other"]
    print(f"untagged by owner decision (lessons and units, 2026-11-06): {by_decision}")
    print(f"untagged elsewhere, needs a tag or a decision: {len(other)}")
    for link in other[:SHOW_OTHER_UNTAGGED]:
        print(f"    - {result['other_titles'][link]}")
    if len(other) > SHOW_OTHER_UNTAGGED:
        print(f"    ... and {len(other) - SHOW_OTHER_UNTAGGED} more")
    print(
        f"missing grade band: {len(result['no_grade_band'])}, "
        f"missing subject: {len(result['no_subject'])}"
    )

    issues = problems(result, strict=args.strict)
    for issue in issues:
        print(f"FAIL: {issue}")
    if not issues:
        note = "" if args.strict or not other else f" ({len(other)} untagged rows outside lessons and units; --strict fails on them)"
        print(f"PASS: every principle is covered and every resource has a grade band and subject{note}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
