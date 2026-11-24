"""Ranked keyword search.

The behaviour these pin down is what the old single-LIKE search couldn't do:
match several keywords at once, look inside tags, weight rare words above
common ones, and still answer a query containing a word the library has
nothing for.
"""

import pytest


@pytest.fixture(params=["fts5", "python"])
def backend(request, monkeypatch):
    """Run a ranking test on both paths: the FTS5 index and the no-FTS fallback."""
    from app.services import search

    if request.param == "python":
        monkeypatch.setattr(search, "_FTS5", False)
    elif not search._FTS5:
        pytest.skip("this SQLite build has no FTS5")
    return request.param


def _make(client, link, **over):
    body = {
        "link": link,
        "title": "Untitled",
        "description": "",
        "subject": "Science",
        "grade_band": "3-5",
        "resource_type": "lesson plan",
        "cost": "free",
        "tags": [],
        "udl_principles": [],
    }
    body.update(over)
    resp = client.post("/api/resources", json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_multi_keyword_query_matches_without_exact_phrase(client, backend):
    """The whole point: these words never appear together as one substring."""
    _make(
        client,
        "https://ex.com/volcano",
        title="Volcano Eruption Model",
        subject="Science",
        grade_band="K-2",
        resource_type="activity",
        tags=["volcano", "earth science", "hands-on"],
    )
    _make(client, "https://ex.com/algebra", title="Algebra Basics", subject="Math")

    resp = client.get("/api/resources", params={"q": "volcano kindergarten activity"})
    body = resp.json()
    assert body["total"] >= 1
    assert body["items"][0]["link"] == "https://ex.com/volcano"


def test_tags_are_searchable(client, backend):
    """Tags hold the most specific words and the old search ignored them."""
    _make(client, "https://ex.com/tagged", title="Untitled Lesson", tags=["photosynthesis"])
    _make(client, "https://ex.com/other", title="Something Else")

    body = client.get("/api/resources", params={"q": "photosynthesis"}).json()
    assert body["total"] == 1
    assert body["items"][0]["link"] == "https://ex.com/tagged"


def test_rare_term_outranks_common_one(client, backend):
    """Every row is 'free', so 'free' must not decide the ranking."""
    for i in range(6):
        _make(client, f"https://ex.com/common{i}", title="Free Science Lesson", cost="free")
    _make(
        client,
        "https://ex.com/rare",
        title="Free Tessellation Workshop",
        cost="free",
        tags=["tessellation"],
    )

    body = client.get("/api/resources", params={"q": "free tessellation"}).json()
    assert body["items"][0]["link"] == "https://ex.com/rare"


def test_unmatched_term_is_reported(client, backend):
    _make(client, "https://ex.com/sel", subject="SEL", grade_band="K-2", tags=["feelings"])

    body = client.get("/api/resources", params={"q": "cheetah SEL"}).json()
    assert "cheetah" in body["unmatched_terms"]
    assert "sel" in body["matched_terms"]


def test_dead_term_still_returns_the_rest(client, backend):
    """A micro question the library can't answer exactly should still get a
    macro answer rather than an empty page."""
    _make(
        client,
        "https://ex.com/movement",
        title="Movement Games",
        subject="SEL",
        grade_band="K-2",
        resource_type="activity",
        tags=["movement", "gross motor"],
        granularity="collection",
    )

    body = client.get(
        "/api/resources", params={"q": "cheetah kinesthetic SEL activity"}
    ).json()
    assert body["total"] >= 1
    assert body["items"][0]["link"] == "https://ex.com/movement"
    assert body["unmatched_terms"] == ["cheetah"]


def test_synonym_finds_differently_worded_resource(client, backend):
    """'kinesthetic' is teacher vocabulary; the resource says 'movement'."""
    _make(client, "https://ex.com/move", title="Movement Break Cards", tags=["movement"])
    _make(client, "https://ex.com/quiet", title="Silent Reading Log", tags=["reading"])

    body = client.get("/api/resources", params={"q": "kinesthetic"}).json()
    assert body["total"] == 1
    assert body["items"][0]["link"] == "https://ex.com/move"


def test_filters_still_apply_alongside_a_query(client, backend):
    _make(client, "https://ex.com/k2", title="Weather Unit", grade_band="K-2", tags=["weather"])
    _make(client, "https://ex.com/hs", title="Weather Unit", grade_band="9-12", tags=["weather"])

    body = client.get("/api/resources", params={"q": "weather", "grade_band": "9-12"}).json()
    assert body["total"] == 1
    assert body["items"][0]["link"] == "https://ex.com/hs"


def test_empty_query_browses_everything(client):
    _make(client, "https://ex.com/a")
    _make(client, "https://ex.com/b")

    body = client.get("/api/resources", params={"q": "  "}).json()
    assert body["total"] == 2
    assert body["broadened"] is False


def test_index_follows_edits_and_deletes(client):
    """The index is a separate table — it must never serve stale text."""
    made = _make(client, "https://ex.com/edit", title="Tadpole Life Cycle", tags=["frogs"])
    assert client.get("/api/resources", params={"q": "tadpole"}).json()["total"] == 1

    client.put(f"/api/resources/{made['id']}", json={"title": "Seed Germination"})
    assert client.get("/api/resources", params={"q": "tadpole"}).json()["total"] == 0
    assert client.get("/api/resources", params={"q": "germination"}).json()["total"] == 1

    client.delete(f"/api/resources/{made['id']}")
    assert client.get("/api/resources", params={"q": "germination"}).json()["total"] == 0


def test_pages_cover_every_result_once(client, backend):
    """Browsing all 385 used to show 50 and stop. Pages must add up."""
    for i in range(7):
        _make(client, f"https://ex.com/p{i}", title=f"Lesson {i}", tags=["pagination"])

    seen = []
    for offset in (0, 3, 6):
        body = client.get(
            "/api/resources", params={"q": "pagination", "limit": 3, "offset": offset}
        ).json()
        assert body["total"] == 7
        seen += [r["link"] for r in body["items"]]
    assert len(seen) == 7 and len(set(seen)) == 7

    browse = client.get("/api/resources", params={"limit": 5, "offset": 5}).json()
    assert browse["total"] == 7 and len(browse["items"]) == 2


def test_audience_separates_lessons_from_professional_learning(client):
    _make(client, "https://ex.com/lesson", title="UDL Fractions Lesson", tags=["udl"])
    _make(
        client,
        "https://ex.com/course",
        title="UDL for Educators",
        tags=["udl"],
        audience="educators",
        resource_type="course",
        credit_type="ceu",
        credit_hours=2,
    )

    lessons = client.get("/api/resources", params={"q": "udl", "audience": "students"}).json()
    assert [r["link"] for r in lessons["items"]] == ["https://ex.com/lesson"]

    pd = client.get("/api/resources", params={"q": "udl", "audience": "educators"}).json()
    assert [r["link"] for r in pd["items"]] == ["https://ex.com/course"]
    assert pd["items"][0]["credit_type"] == "ceu"


def test_credit_filter_and_normalisation(client):
    _make(client, "https://ex.com/ceu", title="Course A", audience="Educators", credit_type="CEU")
    _make(client, "https://ex.com/none", title="Course B", audience="educators",
          credit_type="none", credit_hours=3)

    body = client.get("/api/resources", params={"credit_type": "any"}).json()
    assert [r["link"] for r in body["items"]] == ["https://ex.com/ceu"]
    none_row = client.get("/api/resources", params={"audience": "educators"}).json()["items"]
    by_link = {r["link"]: r for r in none_row}
    assert by_link["https://ex.com/ceu"]["audience"] == "educators"
    assert by_link["https://ex.com/none"]["credit_type"] is None
    assert by_link["https://ex.com/none"]["credit_hours"] is None


def test_search_by_credit_words(client, backend):
    _make(client, "https://ex.com/pd", title="Classroom Management Webinar",
          audience="educators", credit_type="pd_hours", credit_hours=1)
    _make(client, "https://ex.com/plain", title="Classroom Jobs Chart")

    body = client.get("/api/resources", params={"q": "classroom professional development"}).json()
    assert body["items"][0]["link"] == "https://ex.com/pd"


def test_fallback_scorer_matches_when_fts5_is_missing(client, db_session, monkeypatch):
    """A host SQLite without FTS5 must degrade to slower search, not break."""
    from app.services import search

    _make(client, "https://ex.com/fb", title="Volcano Model", tags=["volcano"])
    _make(client, "https://ex.com/other", title="Algebra Tiles")
    monkeypatch.setattr(search, "_FTS5", False)

    body = client.get("/api/resources", params={"q": "volcano"}).json()
    assert [r["link"] for r in body["items"]] == ["https://ex.com/fb"]
    assert search.backend_name(db_session) == "python"


def test_dead_link_ranks_below_live_row_with_equal_match(client, db_session, backend):
    """A confirmed-dead link sinks below an equally matching live one, but
    stays in the results. The dead row is created first so id order alone
    would put it on top."""
    from app.models.resource import Resource

    _make(client, "https://ex.com/dead", title="Volcano Model", tags=["volcano"])
    _make(client, "https://ex.com/live", title="Volcano Model", tags=["volcano"])
    db_session.query(Resource).filter(Resource.link == "https://ex.com/dead").update(
        {"link_status": "dead"}
    )
    db_session.commit()

    body = client.get("/api/resources", params={"q": "volcano"}).json()
    assert [r["link"] for r in body["items"]] == ["https://ex.com/live", "https://ex.com/dead"]
    assert body["total"] == 2


def test_coverage_strip_counts(client):
    """The UDL strip and the grid under it must never disagree, including
    when filters (cost, resource_type, scope, granularity, standard, age) are active."""
    _make(
        client,
        "https://ex.com/w1",
        title="Weather Lesson",
        tags=["weather"],
        resource_type="lesson plan",
        cost="free",
        scope="lesson",
        granularity="specific",
        standards="NGSS.MS-ESS2-5",
        age_min=11,
        age_max=14,
        udl_principles=["engagement"],
    )
    _make(
        client,
        "https://ex.com/w2",
        title="Cloud Types Video",
        tags=["weather"],
        resource_type="video",
        cost="paid",
        scope="unit",
        granularity="collection",
        standards="NGSS.MS-ESS2-6",
        age_min=11,
        age_max=14,
        udl_principles=["representation"],
    )
    _make(
        client,
        "https://ex.com/w3",
        title="Rain Activity",
        tags=["weather"],
        resource_type="activity",
        cost="free",
        scope="lesson",
        granularity="specific",
        age_min=3,
        age_max=5,
        udl_principles=["action_expression"],
    )
    _make(client, "https://ex.com/nope", title="Algebra", subject="Math", tags=["algebra"])

    # Base query without filters
    results = client.get("/api/resources", params={"q": "weather"}).json()
    coverage = client.get("/api/udl-coverage", params={"q": "weather"}).json()
    assert coverage["total"] == results["total"] == 3
    assert coverage["engagement"] == 1
    assert coverage["representation"] == 1
    assert coverage["action_expression"] == 1
    assert coverage["by_type"] == {"lesson plan": 1, "video": 1, "activity": 1}

    # Filter by cost
    free_results = client.get("/api/resources", params={"q": "weather", "cost": "free"}).json()
    free_cov = client.get("/api/udl-coverage", params={"q": "weather", "cost": "free"}).json()
    assert free_cov["total"] == free_results["total"] == 2
    assert free_cov["engagement"] == 1
    assert free_cov["action_expression"] == 1
    assert free_cov["representation"] == 0
    assert free_cov["by_type"] == {"lesson plan": 1, "activity": 1}

    paid_results = client.get("/api/resources", params={"q": "weather", "cost": "paid"}).json()
    paid_cov = client.get("/api/udl-coverage", params={"q": "weather", "cost": "paid"}).json()
    assert paid_cov["total"] == paid_results["total"] == 1
    assert paid_cov["representation"] == 1
    assert paid_cov["engagement"] == 0
    assert paid_cov["by_type"] == {"video": 1}

    # Filter by resource_type
    video_results = client.get("/api/resources", params={"q": "weather", "resource_type": "video"}).json()
    video_cov = client.get("/api/udl-coverage", params={"q": "weather", "resource_type": "video"}).json()
    assert video_cov["total"] == video_results["total"] == 1
    assert video_cov["representation"] == 1
    assert video_cov["engagement"] == 0
    assert video_cov["by_type"] == {"video": 1}

    # Filter by scope
    scope_results = client.get("/api/resources", params={"q": "weather", "scope": "lesson"}).json()
    scope_cov = client.get("/api/udl-coverage", params={"q": "weather", "scope": "lesson"}).json()
    assert scope_cov["total"] == scope_results["total"] == 2
    assert scope_cov["by_type"] == {"lesson plan": 1, "activity": 1}

    # Filter by granularity
    gran_results = client.get("/api/resources", params={"q": "weather", "granularity": "specific"}).json()
    gran_cov = client.get("/api/udl-coverage", params={"q": "weather", "granularity": "specific"}).json()
    assert gran_cov["total"] == gran_results["total"] == 2

    # Filter by standard
    std_results = client.get("/api/resources", params={"q": "weather", "standard": "MS-ESS2-5"}).json()
    std_cov = client.get("/api/udl-coverage", params={"q": "weather", "standard": "MS-ESS2-5"}).json()
    assert std_cov["total"] == std_results["total"] == 1
    assert std_cov["engagement"] == 1

    # Filter by age
    age_results = client.get("/api/resources", params={"q": "weather", "age": 4}).json()
    age_cov = client.get("/api/udl-coverage", params={"q": "weather", "age": 4}).json()
    assert age_cov["total"] == age_results["total"] == 1
    assert age_cov["action_expression"] == 1

    # Unranked tag browsing with active cost filter
    tag_results = client.get("/api/resources", params={"tag": "weather", "cost": "free"}).json()
    tag_cov = client.get("/api/udl-coverage", params={"tag": "weather", "cost": "free"}).json()
    assert tag_cov["total"] == tag_results["total"] == 2
    assert tag_cov["by_type"] == {"lesson plan": 1, "activity": 1}


def test_coverage_strip_counts_match_the_result_list(client):
    """The UDL strip and the grid under it must never disagree."""
    return test_coverage_strip_counts(client)


def test_sanitize_query_strips_special_characters():
    from app.services.search import build_fts_query, sanitize_fts5_query, sanitize_fts_query, sanitize_query

    # Mismatched quotes and asterisks
    assert sanitize_query('"python*') == "python"
    assert sanitize_query('python*') == "python"
    assert sanitize_query('*python') == "python"
    assert sanitize_query('"unclosed') == "unclosed"
    assert sanitize_query('unclosed"') == "unclosed"

    # Operators and proximity syntax
    assert sanitize_query('NEAR/3') == "near"
    assert sanitize_query('NEAR / 5') == "near"
    assert sanitize_query('NEAR') == "near"
    assert sanitize_query('python AND') == "python and"
    assert sanitize_query('AND') == "and"
    assert sanitize_query('OR') == "or"
    assert sanitize_query('NOT python') == "not python"

    # Brackets and column filters
    assert sanitize_query('[bracket]') == "bracket"
    assert sanitize_query('{col}:val') == "col val"
    assert sanitize_query('title:python') == "title python"
    assert sanitize_query('foo:bar') == "foo bar"
    assert sanitize_query('col:*') == "col"

    # Empty / whitespace / wildcard-only queries
    assert sanitize_query('*') == ""
    assert sanitize_query('***') == ""
    assert sanitize_query('""') == ""
    assert sanitize_query('"   "') == ""
    assert sanitize_query('   ') == ""
    assert sanitize_query(None) == ""

    # Aliases and helper
    assert sanitize_fts_query('"python*') == "python"
    assert sanitize_fts5_query('NEAR/3') == "near"
    assert build_fts_query('NEAR/3') == "near"


def test_unescaped_fts5_queries_match_without_syntax_errors(client, backend):
    """Proving unescaped queries like '\"python*' and 'NEAR/3' return matching
    results without raising database syntax errors."""
    _make(
        client,
        "https://ex.com/python-lesson",
        title="Python Programming for Beginners",
        tags=["python", "coding"],
    )
    _make(
        client,
        "https://ex.com/near-space",
        title="Near Space Exploration",
        tags=["near", "astronomy"],
    )

    # 1. Unescaped query with mismatched quote and asterisk: '"python*'
    resp_python = client.get("/api/resources", params={"q": '"python*'})
    assert resp_python.status_code == 200
    body_python = resp_python.json()
    assert body_python["total"] >= 1
    assert any(r["link"] == "https://ex.com/python-lesson" for r in body_python["items"])
    assert "python" in body_python["matched_terms"]

    # Also check coverage endpoint with '"python*'
    cov_python = client.get("/api/udl-coverage", params={"q": '"python*'})
    assert cov_python.status_code == 200
    assert cov_python.json()["total"] >= 1

    # 2. Unescaped query with FTS5 proximity operator: 'NEAR/3'
    resp_near = client.get("/api/resources", params={"q": "NEAR/3"})
    assert resp_near.status_code == 200
    body_near = resp_near.json()
    assert body_near["total"] >= 1
    assert any(r["link"] == "https://ex.com/near-space" for r in body_near["items"])
    assert "near" in body_near["matched_terms"]

    # Also check coverage endpoint with 'NEAR/3'
    cov_near = client.get("/api/udl-coverage", params={"q": "NEAR/3"})
    assert cov_near.status_code == 200
    assert cov_near.json()["total"] >= 1


def test_special_syntax_queries_in_api_and_fts_backend(client, backend):
    """Verify various FTS5 syntax edge cases return matching results without raising
    database syntax errors."""
    _make(
        client,
        "https://ex.com/volcano-activity",
        title="Volcano Model Eruption",
        tags=["volcano", "hands-on"],
    )

    queries = [
        "[volcano]",
        "{title}: volcano",
        "nonexistent_column:volcano",
        "volcano*",
        "*volcano",
        "volcano AND",
        "NOT volcano",
        '"volcano',
        'volcano"',
        "NEAR/5",
        "volcano + eruption",
        "^volcano",
        "***",
        '""',
    ]

    for q in queries:
        resp = client.get("/api/resources", params={"q": q})
        assert resp.status_code == 200, f"Query {q!r} failed with status {resp.status_code}: {resp.text}"
        body = resp.json()
        assert isinstance(body["items"], list)


def test_direct_fts5_match_query_builder_with_sanitized_inputs(db_session):
    """Ensure sanitized inputs never raise SQLite FTS5 syntax errors even when
    executed directly in raw MATCH statements."""
    from sqlalchemy import text
    from app.services import search
    from app.services.search import sanitize_query

    if not search._FTS5:
        pytest.skip("this SQLite build has no FTS5")

    search.ensure_index(db_session)

    raw_queries = [
        '"python*',
        "NEAR/3",
        "NEAR / 5",
        "NEAR",
        "[bracket]",
        "{col}:val",
        "title:python",
        "foo:bar",
        "col:*",
        "*",
        "***",
        '""',
        '"   "',
        '"unclosed',
        'unclosed"',
        "python AND",
        "AND",
        "OR",
        "NOT",
        "NOT python",
        "python + basics",
        "^python",
        "pre-k / early childhood",
        "teacher's guide",
        "math: algebra (fractions)",
    ]

    for raw in raw_queries:
        clean = sanitize_query(raw)
        if clean:
            # Must execute without sqlite3.OperationalError: syntax error
            res = db_session.execute(
                text(f"SELECT rowid FROM {search._TABLE} WHERE {search._TABLE} MATCH :q"),
                {"q": clean},
            ).fetchall()
            assert isinstance(res, list)


def test_api_search_module_reexports():
    from api.search import (
        build_fts_query,
        rank,
        sanitize_fts5_query,
        sanitize_fts_query,
        sanitize_query,
        search_resources,
        tokenize,
    )

    assert callable(sanitize_query)
    assert callable(sanitize_fts_query)
    assert callable(sanitize_fts5_query)
    assert callable(build_fts_query)
    assert callable(rank)
    assert callable(tokenize)
    assert callable(search_resources)
    assert sanitize_query('"python*') == "python"
    assert sanitize_query("NEAR/3") == "near"


def test_sanitize_query_preserves_standard_codes():
    from app.services.search import sanitize_query

    # CCSS full form
    assert sanitize_query("CCSS.ELA-LITERACY.RI.4.1") == "CCSS.ELA-LITERACY.RI.4.1"
    assert sanitize_query("ccss.math.content.6.rp.a.3") == "ccss.math.content.6.rp.a.3"
    assert sanitize_query("[CCSS.ELA-LITERACY.RI.4.1]") == "CCSS.ELA-LITERACY.RI.4.1"
    assert sanitize_query("standards: CCSS.ELA-LITERACY.RI.4.1") == "standards CCSS.ELA-LITERACY.RI.4.1"
    assert sanitize_query("CCSS.ELA-LITERACY.RI.4.1*") == "CCSS.ELA-LITERACY.RI.4.1"
    assert sanitize_query('"CCSS.ELA-LITERACY.RI.4.1"') == '"CCSS.ELA-LITERACY.RI.4.1"'

    # NGSS performance expectations
    assert sanitize_query("MS-LS1-1") == "MS-LS1-1"
    assert sanitize_query("3-LS1-1") == "3-LS1-1"
    assert sanitize_query("HS-PS2-4") == "HS-PS2-4"
    assert sanitize_query("NGSS.MS-ESS2-5") == "NGSS.MS-ESS2-5"
    assert sanitize_query("[MS-LS1-1]") == "MS-LS1-1"

    # C3 Framework
    assert sanitize_query("D2.Civ.1.6-8") == "D2.Civ.1.6-8"
    assert sanitize_query("D2.His.3.9-12") == "D2.His.3.9-12"

    # CCSS loose form
    assert sanitize_query("6.RP.A.3") == "6.RP.A.3"
    assert sanitize_query("RI.4.1") == "RI.4.1"

    # Combined queries with standard codes and keywords
    assert sanitize_query("reading CCSS.ELA-LITERACY.RI.4.1 lesson") == "reading CCSS.ELA-LITERACY.RI.4.1 lesson"
    assert sanitize_query("weather MS-LS1-1 activity") == "weather MS-LS1-1 activity"


def test_tokenize_preserves_standard_code_tokens():
    from app.services.search import tokenize

    assert tokenize("CCSS.ELA-LITERACY.RI.4.1") == ["ccss.ela-literacy.ri.4.1"]
    assert tokenize("MS-LS1-1") == ["ms-ls1-1"]
    assert tokenize("D2.Civ.1.6-8") == ["d2.civ.1.6-8"]
    assert tokenize("reading CCSS.ELA-LITERACY.RI.4.1") == ["reading", "ccss.ela-literacy.ri.4.1"]
    assert tokenize("weather MS-LS1-1 activity") == ["weather", "ms-ls1-1", "activity"]


def test_search_by_standard_code_exact_match(client, backend):
    """Searching for a curriculum standard code like 'CCSS.ELA-LITERACY.RI.4.1'
    returns matching indexed resources and distinguishes between different standards."""
    _make(
        client,
        "https://ex.com/ri-4-1",
        title="Grade 4 Reading Comprehension",
        subject="ELA",
        grade_band="3-5",
        standards="Aligned to CCSS.ELA-LITERACY.RI.4.1",
    )
    _make(
        client,
        "https://ex.com/ri-4-2",
        title="Grade 4 Main Idea and Details",
        subject="ELA",
        grade_band="3-5",
        standards="Aligned to CCSS.ELA-LITERACY.RI.4.2",
    )
    _make(
        client,
        "https://ex.com/ngss-cells",
        title="Cell Structure Investigation",
        subject="Science",
        grade_band="6-8",
        standards="NGSS MS-LS1-1 and 3-LS1-1",
    )
    _make(
        client,
        "https://ex.com/c3-civics",
        title="Civic Participation Unit",
        subject="Social Studies",
        grade_band="6-8",
        standards="D2.Civ.1.6-8",
    )

    # 1. Exact full CCSS code search matches target resource and not the adjacent standard
    resp = client.get("/api/resources", params={"q": "CCSS.ELA-LITERACY.RI.4.1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["link"] == "https://ex.com/ri-4-1"
    assert "ccss.ela-literacy.ri.4.1" in body["matched_terms"]

    # 2. Case-insensitive query matching
    resp_lower = client.get("/api/resources", params={"q": "ccss.ela-literacy.ri.4.1"})
    assert resp_lower.status_code == 200
    body_lower = resp_lower.json()
    assert body_lower["total"] == 1
    assert body_lower["items"][0]["link"] == "https://ex.com/ri-4-1"

    # 3. NGSS standard code query
    resp_ngss = client.get("/api/resources", params={"q": "MS-LS1-1"})
    assert resp_ngss.status_code == 200
    body_ngss = resp_ngss.json()
    assert body_ngss["total"] == 1
    assert body_ngss["items"][0]["link"] == "https://ex.com/ngss-cells"
    assert "ms-ls1-1" in body_ngss["matched_terms"]

    # 4. C3 standard code query
    resp_c3 = client.get("/api/resources", params={"q": "D2.Civ.1.6-8"})
    assert resp_c3.status_code == 200
    body_c3 = resp_c3.json()
    assert body_c3["total"] == 1
    assert body_c3["items"][0]["link"] == "https://ex.com/c3-civics"
    assert "d2.civ.1.6-8" in body_c3["matched_terms"]

    # 5. Combined keyword + standard code query
    resp_combo = client.get("/api/resources", params={"q": "comprehension CCSS.ELA-LITERACY.RI.4.1"})
    assert resp_combo.status_code == 200
    body_combo = resp_combo.json()
    assert body_combo["total"] == 1
    assert body_combo["items"][0]["link"] == "https://ex.com/ri-4-1"


def test_field_text_includes_parsed_standard_codes(db_session):
    from app.models.resource import Resource
    from app.models.standard import Standard
    from app.services.search import _field_text

    std = Standard(code="CCSS.ELA-LITERACY.RI.4.1", framework="CCSS")
    db_session.add(std)
    db_session.flush()

    res = Resource(
        link="https://ex.com/field-text-test",
        title="Field Text Test",
        subject="ELA",
        standards="Aligned to reading standard",
        standards_rel=[std],
    )
    fields = _field_text(res)
    assert "CCSS.ELA-LITERACY.RI.4.1" in fields["standards"]
    assert "Aligned to reading standard" in fields["standards"]


