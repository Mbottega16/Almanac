import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from udl_score import PRINCIPLES, main, problems, score  # noqa: E402


def row(link, principles, scope="lesson", rtype="video", grade="3-5", subject="Math"):
    return {
        "link": link,
        "title": f"Title {link}",
        "resource_type": rtype,
        "scope": scope,
        "grade_band": grade,
        "subject": subject,
        "udl_principles": principles,
    }


def test_counts_each_principle_and_format():
    rows = [
        row("a", ["engagement", "representation"]),
        row("b", ["representation"]),
        row("c", list(PRINCIPLES), rtype="worksheet"),
    ]
    result = score(rows)
    assert result["total"] == 3
    assert result["per_principle"] == {"engagement": 2, "representation": 3, "action_expression": 1}
    assert result["formats"]["representation"]["video"] == 2
    assert problems(result) == []


def test_flags_missing_principle_unknown_names_and_untagged_rows_outside_lessons():
    rows = [
        row("a", ["representation"]),
        row("b", ["made_up"], scope="course"),
        row("c", [], scope="course"),
    ]
    result = score(rows)
    found = problems(result, strict=True)
    assert "no resources tagged engagement" in found
    assert "no resources tagged action_expression" in found
    assert "2 resources outside lessons and units have no UDL principle" in found
    assert any("made_up" in p for p in found)


def test_untagged_lessons_and_units_are_the_owner_decision_not_a_failure():
    # Owner, 2026-11-06: no default UDL tags on lessons and units. A missing scope
    # means "lesson" (the API default).
    rows = [
        row("a", list(PRINCIPLES)),
        row("b", [], scope="lesson"),
        row("c", [], scope="unit"),
        row("d", [], scope=None),
    ]
    result = score(rows)
    assert len(result["untagged_by_decision"]) == 3
    assert result["untagged_other"] == []
    assert problems(result, strict=True) == []


def test_untagged_rows_elsewhere_are_listed_but_only_fail_in_strict_mode():
    rows = [row("a", list(PRINCIPLES)), row("b", [], scope="course"), row("c", [], scope="curriculum")]
    result = score(rows)
    assert result["untagged_other"] == ["b", "c"]
    assert problems(result) == []
    assert problems(result, strict=True) == ["2 resources outside lessons and units have no UDL principle"]


def test_rows_without_a_grade_band_or_subject_always_fail():
    # Owner, 2026-12-17: tag by grade level and primary skill category, nothing deeper.
    rows = [
        row("a", list(PRINCIPLES)),
        row("b", list(PRINCIPLES), grade=""),
        row("c", list(PRINCIPLES), grade=None),
        row("d", list(PRINCIPLES), subject="  "),
    ]
    result = score(rows)
    assert result["no_grade_band"] == ["b", "c"]
    assert result["no_subject"] == ["d"]
    found = problems(result)
    assert "2 resources have no grade band" in found
    assert "1 resources have no subject" in found


def test_main_exit_codes_and_report(tmp_path, capsys):
    seed = tmp_path / "seed.json"
    rows = [row("a", list(PRINCIPLES)), row("b", [], scope="unit"), row("c", [], scope="course")]
    seed.write_text(json.dumps(rows), encoding="utf-8")

    assert main(["udl_score.py", str(seed)]) == 0
    out = capsys.readouterr().out
    assert "untagged by owner decision" in out and "lessons and units" in out
    assert "needs a tag" in out and "Title c" in out
    assert "PASS" in out

    assert main(["udl_score.py", str(seed), "--strict"]) == 1
    assert "FAIL: 1 resources outside lessons and units have no UDL principle" in capsys.readouterr().out

    seed.write_text(json.dumps([row("a", list(PRINCIPLES), grade="")]), encoding="utf-8")
    assert main(["udl_score.py", str(seed)]) == 1
    assert "FAIL: 1 resources have no grade band" in capsys.readouterr().out


def test_seed_library_loads_and_scores():
    seed = pathlib.Path(__file__).resolve().parent.parent / "seed" / "almanac-seed.json"
    rows = json.loads(seed.read_text(encoding="utf-8"))
    result = score(rows)
    assert result["total"] == len(rows)
    assert all(result["per_principle"][p] > 0 for p in PRINCIPLES)
    # Every row carries the two tags the standards decision relies on.
    assert result["no_grade_band"] == [] and result["no_subject"] == []
    assert problems(result) == []
