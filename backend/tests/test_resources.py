from app.models.resource import Resource


def _payload(**over):
    base = {
        "link": "https://example.com/lesson",
        "title": "Example Lesson",
        "description": "A lesson for testing",
        "subject": "Math",
        "grade_band": "3-5",
        "resource_type": "lesson plan",
        "duration_minutes": 45,
        "materials": "fraction tiles",
        "learning_outcomes": ["Students will be able to compare fractions"],
        "cost": "free",
        "source_site": "Example",
        "tags": ["Fractions", "number sense"],
        "udl_principles": ["representation"],
    }
    base.update(over)
    return base


def test_learning_outcomes_and_age_backfill(client):
    body = client.post("/api/resources", json=_payload(link="https://lo.com")).json()
    assert body["learning_outcomes"] == ["Students will be able to compare fractions"]
    # grade_band 3-5 -> ages 8-11 auto-filled
    assert body["age_min"] == 8 and body["age_max"] == 11
    assert body["duration_minutes"] == 45


def test_age_filter(client):
    client.post("/api/resources", json=_payload(link="https://k2.com", grade_band="K-2"))
    client.post("/api/resources", json=_payload(link="https://hs.com", grade_band="9-12"))
    resp = client.get("/api/resources", params={"age": 7})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["link"] == "https://k2.com"


def test_explicit_age_range_kept(client):
    body = client.post(
        "/api/resources",
        json=_payload(link="https://ar.com", grade_band="All", age_min=10, age_max=12),
    ).json()
    assert body["age_min"] == 10 and body["age_max"] == 12


def test_scope_defaults_to_lesson_and_filters(client):
    body = client.post("/api/resources", json=_payload(link="https://one.com")).json()
    assert body["scope"] == "lesson"
    assert body["publisher"] is None

    client.post(
        "/api/resources",
        json=_payload(
            link="https://im.com",
            title="Illustrative Mathematics 6–8",
            scope="curriculum",
            publisher="Illustrative Mathematics",
            cost="free",
        ),
    )
    resp = client.get("/api/resources", params={"scope": "curriculum"})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["publisher"] == "Illustrative Mathematics"

    # publisher name is searchable via q
    assert client.get("/api/resources", params={"q": "Illustrative"}).json()["total"] == 1
    # and filterable exactly
    assert (
        client.get("/api/resources", params={"publisher": "Illustrative Mathematics"})
        .json()["total"]
        == 1
    )


def test_link_canonicalized_on_write_prevents_near_dupes(client):
    a = client.post("/api/resources", json=_payload(link="http://www.dupe.com/lesson/")).json()
    assert a["link"] == "https://dupe.com/lesson"
    # same resource, messier URL -> the batch upsert must land on the same row
    body = client.post(
        "/api/resources/batch",
        json=[_payload(link="https://www.dupe.com/lesson", subject="Arts")],
    ).json()
    assert len(body["created"]) == 0 and len(body["updated"]) == 1
    assert client.get("/api/resources").json()["total"] == 1


def test_granularity_defaults_specific_and_filters(client):
    client.post("/api/resources", json=_payload(link="https://one.com"))
    client.post(
        "/api/resources",
        json=_payload(link="https://portal.com", granularity="collection"),
    )
    assert client.get("/api/resources").json()["items"][0]["granularity"] in ("specific", "collection")
    r = client.get("/api/resources", params={"granularity": "specific"})
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["link"] == "https://one.com"


def test_evidence_is_write_only(client):
    body = client.post(
        "/api/resources",
        json=_payload(link="https://ev.com", evidence="\"A real quoted sentence.\"",
                      udl_rationale="representation: captions + transcript"),
    ).json()
    assert "evidence" not in body  # audit-only, never returned
    assert body["udl_rationale"] == "representation: captions + transcript"
    assert body["link_status"] == "unknown"


def test_standards_parsed_and_filterable(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://ngss.com", subject="Science",
                      standards="Aligned to NGSS MS-LS1-1 and 3-LS1-1."),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ccss.com",
                      standards="CCSS.MATH.CONTENT.6.RP.A.3"),
    )
    body = client.get("/api/resources", params={"standard": "MS-LS1-1"}).json()
    assert body["total"] == 1
    assert body["items"][0]["link"] == "https://ngss.com"
    assert "MS-LS1-1" in body["items"][0]["standard_codes"]
    # case-insensitive on the query
    assert client.get("/api/resources", params={"standard": "ms-ls1-1"}).json()["total"] == 1
    standards_res = client.get("/api/standards").json()
    codes = {c["name"] for c in standards_res}
    assert {"MS-LS1-1", "3-LS1-1", "CCSS.MATH.CONTENT.6.RP.A.3"} <= codes
    by_code = {c["code"]: c for c in standards_res}
    assert by_code["MS-LS1-1"]["framework"] == "NGSS"
    assert by_code["MS-LS1-1"]["count"] == 1
    assert by_code["CCSS.MATH.CONTENT.6.RP.A.3"]["framework"] == "CCSS"


def test_standard_prefix_matching(client):
    """Hierarchical prefix matching for educational standards:
    - Hyphen prefixes (e.g. 'MS-LS1' matching 'MS-LS1-1' and 'MS-LS1-2')
    - Dot prefixes (e.g. 'CCSS.MATH.CONTENT.6.RP' matching 'CCSS.MATH.CONTENT.6.RP.A.1')
    - Exact codes (e.g. 'MS-LS1-1')
    - Multiple matching standards on a single resource are deduplicated
    """
    client.post(
        "/api/resources",
        json=_payload(
            link="https://bio1.com",
            title="Cell Division",
            standards="NGSS MS-LS1-1",
            udl_principles=["representation"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://bio2.com",
            title="Cell Structure",
            standards="NGSS MS-LS1-2",
            udl_principles=["engagement"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://bio-multi.com",
            title="Cell Systems and Diversity",
            standards="Aligned to NGSS MS-LS1-1 and MS-LS1-2.",
            udl_principles=["representation", "action_expression"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://earth.com",
            title="Earth Systems",
            standards="NGSS MS-ESS2-1",
            udl_principles=["action_expression"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://math-ratios-1.com",
            title="Ratios Part 1",
            standards="CCSS.MATH.CONTENT.6.RP.A.1",
            udl_principles=["representation"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://math-ratios-2.com",
            title="Ratios Part 2",
            standards="CCSS.MATH.CONTENT.6.RP.A.3",
            udl_principles=["engagement"],
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://math-prop.com",
            title="Proportions Grade 7",
            standards="CCSS.MATH.CONTENT.7.RP.A.1",
            udl_principles=["representation"],
        ),
    )

    # 1. Parent standard code with hyphen prefix returns all matching child resources
    resp_ngss = client.get("/api/resources", params={"standard": "MS-LS1"}).json()
    assert resp_ngss["total"] == 3
    links_ngss = {r["link"] for r in resp_ngss["items"]}
    assert links_ngss == {"https://bio1.com", "https://bio2.com", "https://bio-multi.com"}

    # Case-insensitivity and whitespace stripping on parent query
    resp_ngss_lower = client.get("/api/resources", params={"standard": "  ms-ls1  "}).json()
    assert resp_ngss_lower["total"] == 3

    # Exact standard code returns only resources matching that specific standard
    resp_exact = client.get("/api/resources", params={"standard": "MS-LS1-1"}).json()
    assert resp_exact["total"] == 2
    links_exact = {r["link"] for r in resp_exact["items"]}
    assert links_exact == {"https://bio1.com", "https://bio-multi.com"}

    # 2. Parent standard code with dot prefix returns matching children
    resp_ccss = client.get("/api/resources", params={"standard": "CCSS.MATH.CONTENT.6.RP"}).json()
    assert resp_ccss["total"] == 2
    links_ccss = {r["link"] for r in resp_ccss["items"]}
    assert links_ccss == {"https://math-ratios-1.com", "https://math-ratios-2.com"}

    resp_ccss_sub = client.get("/api/resources", params={"standard": "CCSS.MATH.CONTENT.6.RP.A"}).json()
    assert resp_ccss_sub["total"] == 2

    # 3. UDL coverage supports standard prefix filtering
    cov = client.get("/api/udl-coverage", params={"standard": "MS-LS1"}).json()
    assert cov["total"] == 3
    assert cov["representation"] == 2
    assert cov["engagement"] == 1
    assert cov["action_expression"] == 1

    # 4. Standard prefix combined with search query ranking
    resp_search = client.get("/api/resources", params={"q": "Diversity", "standard": "MS-LS1"}).json()
    assert resp_search["total"] == 1
    assert resp_search["items"][0]["link"] == "https://bio-multi.com"


def test_base_query_standard_prefix_matching(db_session):
    from app.schemas.resource import ResourceCreate
    from app.services import resource_service

    r1 = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-std1.com", standards="NGSS MS-LS1-1"))
    )
    r2 = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-std2.com", standards="NGSS MS-LS1-2"))
    )
    r3 = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-std3.com", standards="NGSS MS-ESS2-1"))
    )

    # Prefix with hyphen matches children
    stmt = resource_service._base_query(standard="MS-LS1")
    rows = list(db_session.execute(stmt).scalars().all())
    assert {r.id for r in rows} == {r1.id, r2.id}

    # Exact match
    stmt_exact = resource_service._base_query(standard="MS-LS1-1")
    rows_exact = list(db_session.execute(stmt_exact).scalars().all())
    assert {r.id for r in rows_exact} == {r1.id}

    # Non-matching standard prefix
    stmt_none = resource_service._base_query(standard="HS-LS1")
    rows_none = list(db_session.execute(stmt_none).scalars().all())
    assert len(rows_none) == 0


def test_scope_and_publisher_facets(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://c.com", scope="course", publisher="OpenSciEd"),
    )
    assert any(s["name"] == "course" for s in client.get("/api/scopes").json())
    assert any(p["name"] == "OpenSciEd" for p in client.get("/api/publishers").json())


def test_library_stats(client):
    client.post("/api/resources", json=_payload(link="https://s1.com", subject="Math",
                                                udl_principles=["representation"]))
    client.post("/api/resources", json=_payload(link="https://s2.com", subject="Science",
                                                cost="paid", udl_principles=["engagement"]))
    st = client.get("/api/stats").json()
    assert st["total"] == 2
    assert {"name": "Math", "count": 1} in st["by_subject"]
    assert any(c["name"] == "paid" for c in st["by_cost"])
    assert st["subject_udl"]["Math"]["representation"] == 1
    assert st["subject_udl"]["Math"]["engagement"] == 0
    assert len(st["thin_cells"]) >= 1


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert "resources" in body


def test_create_and_get_resource(client):
    resp = client.post("/api/resources", json=_payload())
    assert resp.status_code == 201
    body = resp.json()
    assert body["link"] == "https://example.com/lesson"
    assert sorted(body["tags"]) == ["fractions", "number sense"]  # normalized lowercase
    assert body["udl_principles"] == ["representation"]

    resp = client.get(f"/api/resources/{body['id']}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Example Lesson"


def test_create_duplicate_link_rejected(client):
    assert client.post("/api/resources", json=_payload(link="https://dup.com")).status_code == 201
    assert client.post("/api/resources", json=_payload(link="https://dup.com")).status_code == 409


def test_unknown_udl_principle_is_dropped(client):
    resp = client.post(
        "/api/resources",
        json=_payload(link="https://u.com", udl_principles=["representation", "bogus"]),
    )
    assert resp.json()["udl_principles"] == ["representation"]


def test_search_filters_by_tag_and_subject(client):
    client.post("/api/resources", json=_payload(link="https://a.com", subject="Math", tags=["figures"]))
    client.post("/api/resources", json=_payload(link="https://b.com", subject="Science", tags=["figures"]))
    client.post("/api/resources", json=_payload(link="https://c.com", subject="Science", tags=["cells"]))

    assert client.get("/api/resources", params={"tag": "figures"}).json()["total"] == 2
    resp = client.get("/api/resources", params={"subject": "Science", "tag": "figures"})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["link"] == "https://b.com"


def test_cost_filter(client):
    client.post("/api/resources", json=_payload(link="https://free.com", cost="free"))
    client.post("/api/resources", json=_payload(link="https://paid.com", cost="paid", price_note="subscription"))

    resp = client.get("/api/resources", params={"cost": "paid"})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["link"] == "https://paid.com"


def test_udl_filter(client):
    client.post("/api/resources", json=_payload(link="https://rep.com", udl_principles=["representation"]))
    client.post("/api/resources", json=_payload(link="https://eng.com", udl_principles=["engagement"]))

    resp = client.get("/api/resources", params={"udl": "engagement"})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["link"] == "https://eng.com"


def test_update_resource(client):
    rid = client.post("/api/resources", json=_payload(link="https://up.com", subject="Math")).json()["id"]
    resp = client.put(f"/api/resources/{rid}", json={"subject": "Science", "udl_principles": ["engagement", "action_expression"]})
    assert resp.status_code == 200
    assert resp.json()["subject"] == "Science"
    assert sorted(resp.json()["udl_principles"]) == ["action_expression", "engagement"]


def test_delete_resource(client):
    rid = client.post("/api/resources", json=_payload(link="https://del.com")).json()["id"]
    assert client.delete(f"/api/resources/{rid}").status_code == 204
    assert client.get(f"/api/resources/{rid}").status_code == 404


def test_facet_endpoints(client):
    client.post("/api/resources", json=_payload(link="https://x.com", subject="Arts", grade_band="6-8", resource_type="video", source_site="PBS", tags=["color", "line"]))
    assert any(s["name"] == "Arts" for s in client.get("/api/subjects").json())
    assert any(g["name"] == "6-8" for g in client.get("/api/grade-bands").json())
    assert any(t["name"] == "video" for t in client.get("/api/resource-types").json())
    assert any(s["name"] == "PBS" for s in client.get("/api/sources").json())
    assert {"color", "line"} <= {t["name"] for t in client.get("/api/tags").json()}


def test_visit_marks_visited_at(client):
    rid = client.post("/api/resources", json=_payload(link="https://visit.com")).json()["id"]
    assert client.post(f"/api/resources/{rid}/visit").json()["visited_at"] is not None


def test_favorites_are_gone(client):
    # Cut 2026-10-24: a shared favorites list needs a persistent database, and the
    # owner will not pay for one. Nothing may bring the endpoint or the filter back quietly.
    a = client.post("/api/resources", json=_payload(link="https://fa.com")).json()
    client.post("/api/resources", json=_payload(link="https://fb.com"))
    assert "is_favorite" not in a
    assert client.post(f"/api/resources/{a['id']}/favorite").status_code in (404, 405)
    # An unknown query param is ignored, so the old filter must not narrow the list.
    assert client.get("/api/resources", params={"favorite": True}).json()["total"] == 2


def test_random_resource_scoped(client):
    client.post("/api/resources", json=_payload(link="https://m.com", subject="Math"))
    resp = client.get("/api/resources/random", params={"subject": "Math"})
    assert resp.status_code == 200
    assert resp.json()["subject"] == "Math"
    assert client.get("/api/resources/random", params={"subject": "Nope"}).status_code == 404


def test_random_resource_only_lands_on_live_student_lessons(client, db_session):
    # Surprise me must never open a PD course, a collection page, or a dead link.
    live = client.post("/api/resources", json=_payload(link="https://live.com")).json()
    client.post("/api/resources", json=_payload(link="https://pd.com", audience="educators"))
    client.post(
        "/api/resources", json=_payload(link="https://coll.com", granularity="collection")
    )
    dead = client.post("/api/resources", json=_payload(link="https://dead.com")).json()
    db_session.get(Resource, dead["id"]).link_status = "dead"
    db_session.commit()

    # Only one row can qualify, so 20 draws must all return it.
    for _ in range(20):
        assert client.get("/api/resources/random").json()["id"] == live["id"]

    # An explicit audience still works: the PD course is reachable on request.
    pd = client.get("/api/resources/random", params={"audience": "educators"}).json()
    assert pd["link"] == "https://pd.com"


def test_batch_import_upserts_on_link(client):
    batch = [
        _payload(link="https://batch1.com", subject="Math"),
        _payload(link="https://batch2.com", subject="Science"),
    ]
    body = client.post("/api/resources/batch", json=batch).json()
    assert len(body["created"]) == 2 and len(body["updated"]) == 0

    body = client.post(
        "/api/resources/batch",
        json=[_payload(link="https://batch1.com", subject="Arts")],
    ).json()
    assert len(body["created"]) == 0 and len(body["updated"]) == 1
    assert body["updated"][0]["subject"] == "Arts"
    assert client.get("/api/resources").json()["total"] == 2  # still 2 rows, not 3

    # batch rows are provenance 'capture'
    assert body["updated"][0]["source"] == "capture"


def test_batch_import_atomic_rollback_on_failure(client, monkeypatch):
    import pytest
    from app.services import resource_service

    batch = [
        _payload(link="https://rollback1.com", subject="Math"),
        _payload(link="https://rollback2.com", subject="Science"),
    ]
    real_upsert = resource_service.upsert_resource

    def fail_on_second(db, data, *args, **kwargs):
        if data.link == "https://rollback2.com":
            raise RuntimeError("Simulated failure during import")
        return real_upsert(db, data, *args, **kwargs)

    monkeypatch.setattr(resource_service, "upsert_resource", fail_on_second)

    with pytest.raises(RuntimeError, match="Simulated failure during import"):
        client.post("/api/resources/batch", json=batch)

    # All-or-nothing: zero partial records persisted
    res = client.get("/api/resources").json()
    assert res["total"] == 0
    assert len(res["items"]) == 0


def test_batch_import_rollback_reverts_partial_updates(client, monkeypatch):
    import pytest
    from app.services import resource_service

    # Create an initial resource
    initial = client.post(
        "/api/resources", json=_payload(link="https://existing.com", subject="Math")
    ).json()
    assert initial["subject"] == "Math"

    batch = [
        _payload(link="https://existing.com", subject="Arts"),
        _payload(link="https://failing.com", subject="Science"),
    ]
    real_upsert = resource_service.upsert_resource

    def fail_on_second(db, data, *args, **kwargs):
        if data.link == "https://failing.com":
            raise RuntimeError("Simulated failure on second item")
        return real_upsert(db, data, *args, **kwargs)

    monkeypatch.setattr(resource_service, "upsert_resource", fail_on_second)

    with pytest.raises(RuntimeError, match="Simulated failure on second item"):
        client.post("/api/resources/batch", json=batch)

    # Verify existing record was not modified and second record was not created
    res = client.get("/api/resources").json()
    assert res["total"] == 1
    assert res["items"][0]["link"] == "https://existing.com"
    assert res["items"][0]["subject"] == "Math"


def test_auth_gate_dormant_by_default(client):
    # No ADMIN_PASSWORD in the test env -> every route is open.
    assert client.get("/api/auth-status").json() == {"gate_enabled": False, "read_only": False}
    assert client.get("/api/resources").status_code == 200


def test_capture_research_disabled_without_key(client):
    assert client.get("/api/capture/enabled").json() == {"enabled": False}
    resp = client.post("/api/capture/research", json={"links": ["https://x.com"]})
    assert resp.status_code == 503
    assert "ANTHROPIC_API_KEY" in resp.json()["detail"]


def test_udl_coverage(client):
    client.post("/api/resources", json=_payload(link="https://v.com", resource_type="video", tags=["water cycle"], udl_principles=["representation"]))
    client.post("/api/resources", json=_payload(link="https://lab.com", resource_type="activity", tags=["water cycle"], udl_principles=["action_expression", "engagement"]))
    client.post("/api/resources", json=_payload(link="https://other.com", resource_type="video", tags=["photosynthesis"], udl_principles=["representation"]))

    cov = client.get("/api/udl-coverage", params={"q": "", "tag": "water cycle"}).json()
    assert cov["total"] == 2
    assert cov["representation"] == 1
    assert cov["action_expression"] == 1
    assert cov["engagement"] == 1
    assert cov["by_type"] == {"video": 1, "activity": 1}

    cov_video = client.get("/api/udl-coverage", params={"tag": "water cycle", "resource_type": "video"}).json()
    assert cov_video["total"] == 1
    assert cov_video["representation"] == 1
    assert cov_video["action_expression"] == 0
    assert cov_video["engagement"] == 0
    assert cov_video["by_type"] == {"video": 1}


def _python_loop_coverage(db, ids):
    """The per-request Python loop that udl_coverage used to run over every
    row. Kept here as the reference the SQL GROUP BY has to match."""
    from sqlalchemy import select

    from app.models.resource import Resource, resource_udl
    from app.models.udl import UDL_PRINCIPLES, UdlPrinciple

    per_principle = {name: 0 for name in UDL_PRINCIPLES}
    pairs = select(resource_udl.c.resource_id, UdlPrinciple.name).join(
        UdlPrinciple, UdlPrinciple.id == resource_udl.c.udl_principle_id
    )
    for rid, name in db.execute(pairs):
        if rid in ids and name in per_principle:
            per_principle[name] += 1

    by_type: dict[str, int] = {}
    for rid, rtype in db.execute(select(Resource.id, Resource.resource_type)):
        if rid in ids and rtype:
            by_type[rtype] = by_type.get(rtype, 0) + 1
    return per_principle, dict(sorted(by_type.items(), key=lambda kv: -kv[1]))


def test_udl_coverage_sql_matches_python_loop_on_seed(db_session):
    """Filtered and searched coverage counts from GROUP BY equal the old
    full-table loop, run over the real seed library."""
    from app.db.seed import load_seed_rows
    from app.services import resource_service

    assert load_seed_rows(db_session) > 0
    cases = [
        {"q": "", "subject": "Science"},
        {"q": "", "grade_band": "6-8", "audience": "students"},
        {"q": "", "audience": "educators"},
        {"q": "", "tag": "fractions"},
        {"q": "fractions"},
        {"q": "water cycle", "grade_band": "3-5"},
        {"q": "", "cost": "free", "resource_type": "activity"},
        {"q": "fractions", "cost": "free"},
        {"q": "water cycle", "scope": "lesson"},
    ]
    for case in cases:
        _, rows, _ = resource_service.list_resources(
            db_session, **case, limit=10_000
        )
        ids = {r.id for r in rows}
        assert ids, f"seed matched nothing for {case}; the case proves nothing"

        per_principle, by_type = _python_loop_coverage(db_session, ids)
        cov = resource_service.udl_coverage(db_session, **case)

        assert cov["total"] == len(ids), case
        assert cov["engagement"] == per_principle["engagement"], case
        assert cov["representation"] == per_principle["representation"], case
        assert cov["action_expression"] == per_principle["action_expression"], case
        assert cov["by_type"] == by_type, case


def test_ids_query_parameter_returns_only_matching_resources(client):
    r1 = client.post("/api/resources", json=_payload(link="https://ex1.com", title="R1")).json()
    r2 = client.post("/api/resources", json=_payload(link="https://ex2.com", title="R2")).json()
    r3 = client.post("/api/resources", json=_payload(link="https://ex3.com", title="R3")).json()

    # Query with multiple comma-separated IDs
    resp = client.get(f"/api/resources?ids={r1['id']},{r3['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    returned_ids = {r["id"] for r in data["items"]}
    assert returned_ids == {r1["id"], r3["id"]}

    # Query with single ID
    resp_single = client.get(f"/api/resources?ids={r2['id']}")
    assert resp_single.status_code == 200
    data_single = resp_single.json()
    assert data_single["total"] == 1
    assert data_single["items"][0]["id"] == r2["id"]

    # Query with spaces and non-existent IDs
    resp_mixed = client.get(f"/api/resources?ids= {r1['id']} , 999999 ")
    assert resp_mixed.status_code == 200
    data_mixed = resp_mixed.json()
    assert data_mixed["total"] == 1
    assert data_mixed["items"][0]["id"] == r1["id"]

    # Query with empty ids parameter -> does not filter by IDs
    resp_empty = client.get("/api/resources?ids=")
    assert resp_empty.status_code == 200
    assert resp_empty.json()["total"] >= 3

    # Query with invalid ids (non-numeric) -> matches nothing
    resp_invalid = client.get("/api/resources?ids=abc,def")
    assert resp_invalid.status_code == 200
    assert resp_invalid.json()["total"] == 0
    assert len(resp_invalid.json()["items"]) == 0

    # Query combined with another filter (subject)
    r4 = client.post("/api/resources", json=_payload(link="https://ex4.com", subject="Science", title="R4")).json()
    resp_filtered = client.get(f"/api/resources?ids={r1['id']},{r4['id']}&subject=Science")
    assert resp_filtered.status_code == 200
    assert resp_filtered.json()["total"] == 1
    assert resp_filtered.json()["items"][0]["id"] == r4["id"]


def test_base_query_ids_filtering(db_session):
    from app.schemas.resource import ResourceCreate
    from app.services import resource_service

    r1 = resource_service.create_resource(db_session, ResourceCreate(**_payload(link="https://bq1.com")))
    r2 = resource_service.create_resource(db_session, ResourceCreate(**_payload(link="https://bq2.com")))

    # Passing comma-separated string to _base_query
    stmt = resource_service._base_query(ids=f"{r1.id}")
    rows = list(db_session.execute(stmt).scalars().all())
    assert len(rows) == 1
    assert rows[0].id == r1.id

    # Passing list of integers to _base_query
    stmt2 = resource_service._base_query(ids=[r1.id, r2.id])
    rows2 = list(db_session.execute(stmt2).scalars().all())
    assert len(rows2) == 2


def test_duration_filtering_via_api(client):
    client.post("/api/resources", json=_payload(link="https://dur5.com", duration_minutes=5))
    client.post("/api/resources", json=_payload(link="https://dur15.com", duration_minutes=15))
    client.post("/api/resources", json=_payload(link="https://dur30.com", duration_minutes=30))
    client.post("/api/resources", json=_payload(link="https://dur45.com", duration_minutes=45))
    client.post("/api/resources", json=_payload(link="https://durnull.com", duration_minutes=None))

    # Query range: 10 <= duration <= 30
    resp = client.get("/api/resources?duration_min=10&duration_max=30")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    links = {r["link"] for r in data["items"]}
    assert links == {"https://dur15.com", "https://dur30.com"}

    # Query lower bound only: duration >= 30
    resp_min = client.get("/api/resources?duration_min=30")
    assert resp_min.status_code == 200
    data_min = resp_min.json()
    assert data_min["total"] == 2
    links_min = {r["link"] for r in data_min["items"]}
    assert links_min == {"https://dur30.com", "https://dur45.com"}

    # Query upper bound only: duration <= 15
    resp_max = client.get("/api/resources?duration_max=15")
    assert resp_max.status_code == 200
    data_max = resp_max.json()
    assert data_max["total"] == 2
    links_max = {r["link"] for r in data_max["items"]}
    assert links_max == {"https://dur5.com", "https://dur15.com"}


def test_base_query_duration_filtering(db_session):
    from app.schemas.resource import ResourceCreate
    from app.services import resource_service

    r_short = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-dur5.com", duration_minutes=5))
    )
    r_mid = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-dur25.com", duration_minutes=25))
    )
    r_long = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-dur60.com", duration_minutes=60))
    )
    r_none = resource_service.create_resource(
        db_session, ResourceCreate(**_payload(link="https://bq-durnone.com", duration_minutes=None))
    )

    # _base_query with duration_min and duration_max
    stmt = resource_service._base_query(duration_min=10, duration_max=30)
    rows = list(db_session.execute(stmt).scalars().all())
    assert len(rows) == 1
    assert rows[0].id == r_mid.id

    # _base_query with duration_min only
    stmt_min = resource_service._base_query(duration_min=25)
    rows_min = list(db_session.execute(stmt_min).scalars().all())
    assert {r.id for r in rows_min} == {r_mid.id, r_long.id}

    # _base_query with duration_max only
    stmt_max = resource_service._base_query(duration_max=25)
    rows_max = list(db_session.execute(stmt_max).scalars().all())
    assert {r.id for r in rows_max} == {r_short.id, r_mid.id}


def test_udl_coverage_with_duration_filtering(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://cov-dur10.com", duration_minutes=10, udl_principles=["engagement"]),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://cov-dur20.com", duration_minutes=20, udl_principles=["representation"]),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://cov-dur50.com", duration_minutes=50, udl_principles=["action_expression"]),
    )

    resp = client.get("/api/udl-coverage?duration_min=10&duration_max=30")
    assert resp.status_code == 200
    cov = resp.json()
    assert cov["total"] == 2
    assert cov["engagement"] == 1
    assert cov["representation"] == 1
    assert cov["action_expression"] == 0


def test_duration_filtering_with_search_ranking(client):
    client.post(
        "/api/resources",
        json=_payload(
            link="https://search-dur15.com",
            title="Algebra Basics",
            duration_minutes=15,
        ),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://search-dur45.com",
            title="Algebra Advanced",
            duration_minutes=45,
        ),
    )

    resp = client.get("/api/resources?q=Algebra&duration_min=10&duration_max=30")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["link"] == "https://search-dur15.com"


