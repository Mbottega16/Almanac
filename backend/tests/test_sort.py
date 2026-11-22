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
        "tags": ["Fractions"],
        "udl_principles": ["representation"],
    }
    base.update(over)
    return base


def test_default_sort_is_newest(client):
    client.post("/api/resources", json=_payload(link="https://ex.com/1", title="First"))
    client.post("/api/resources", json=_payload(link="https://ex.com/2", title="Second"))
    client.post("/api/resources", json=_payload(link="https://ex.com/3", title="Third"))

    resp = client.get("/api/resources")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 3
    # Newest item inserted last should be first
    assert [i["title"] for i in items] == ["Third", "Second", "First"]


def test_explicit_sort_newest(client):
    client.post("/api/resources", json=_payload(link="https://ex.com/1", title="First"))
    client.post("/api/resources", json=_payload(link="https://ex.com/2", title="Second"))

    resp = client.get("/api/resources", params={"sort": "newest"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [i["title"] for i in items] == ["Second", "First"]


def test_sort_age_asc_with_nulls_last(client):
    # Resource with explicit older age
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/older", title="Older", age_min=14, age_max=18),
    )
    # Resource with explicit younger age
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/younger", title="Younger", age_min=5, age_max=8),
    )
    # Resource with middle age
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/mid", title="Middle", age_min=9, age_max=11),
    )
    # Resource with null age (grade_band="Other" so no back-fill)
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/noage", title="No Age", grade_band="Other", age_min=None, age_max=None),
    )

    resp = client.get("/api/resources", params={"sort": "age_asc"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    titles = [i["title"] for i in items]
    assert titles == ["Younger", "Middle", "Older", "No Age"]


def test_sort_age_desc_with_nulls_last(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/older", title="Older", age_min=14, age_max=18),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/younger", title="Younger", age_min=5, age_max=8),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/mid", title="Middle", age_min=9, age_max=11),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/noage", title="No Age", grade_band="Other", age_min=None, age_max=None),
    )

    resp = client.get("/api/resources", params={"sort": "age_desc"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    titles = [i["title"] for i in items]
    assert titles == ["Older", "Middle", "Younger", "No Age"]


def test_sort_duration_asc_with_nulls_last(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/long", title="Long", duration_minutes=90),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/short", title="Short", duration_minutes=15),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/mid", title="Medium", duration_minutes=45),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/nodur", title="No Duration", duration_minutes=None),
    )

    resp = client.get("/api/resources", params={"sort": "duration_asc"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    titles = [i["title"] for i in items]
    assert titles == ["Short", "Medium", "Long", "No Duration"]


def test_sort_title_asc_with_nulls_last_case_insensitive(client):
    client.post("/api/resources", json=_payload(link="https://ex.com/c", title="Charlie"))
    client.post("/api/resources", json=_payload(link="https://ex.com/a", title="apple"))
    client.post("/api/resources", json=_payload(link="https://ex.com/b", title="Banana"))
    client.post("/api/resources", json=_payload(link="https://ex.com/none", title=None))

    resp = client.get("/api/resources", params={"sort": "title_asc"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    titles = [i["title"] for i in items]
    assert titles == ["apple", "Banana", "Charlie", None]


def test_sort_with_filter_and_pagination(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/m1", title="Math A", subject="Math", duration_minutes=60),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/m2", title="Math B", subject="Math", duration_minutes=20),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/m3", title="Math C", subject="Math", duration_minutes=40),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/s1", title="Science", subject="Science", duration_minutes=10),
    )

    # Filter subject=Math, sort=duration_asc, limit=2, offset=0
    resp1 = client.get(
        "/api/resources",
        params={"subject": "Math", "sort": "duration_asc", "limit": 2, "offset": 0},
    )
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert body1["total"] == 3
    assert [i["title"] for i in body1["items"]] == ["Math B", "Math C"]

    # Offset=2
    resp2 = client.get(
        "/api/resources",
        params={"subject": "Math", "sort": "duration_asc", "limit": 2, "offset": 2},
    )
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert [i["title"] for i in body2["items"]] == ["Math A"]


def test_sort_with_keyword_search(client):
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/f1", title="Fractions Advanced", duration_minutes=80),
    )
    client.post(
        "/api/resources",
        json=_payload(link="https://ex.com/f2", title="Fractions Intro", duration_minutes=20),
    )
    client.post(
        "/api/resources",
        json=_payload(
            link="https://ex.com/other",
            title="Decimals Lesson",
            description="Learning about decimals",
            materials="base ten blocks",
            learning_outcomes=["Understand decimals"],
            duration_minutes=10,
            tags=["Decimals"],
        ),
    )

    resp = client.get(
        "/api/resources",
        params={"q": "fractions", "sort": "duration_asc"},
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 2
    assert [i["title"] for i in items] == ["Fractions Intro", "Fractions Advanced"]


def test_invalid_sort_defaults_to_newest(client):
    client.post("/api/resources", json=_payload(link="https://ex.com/1", title="First"))
    client.post("/api/resources", json=_payload(link="https://ex.com/2", title="Second"))

    resp = client.get("/api/resources", params={"sort": "unsupported_order"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [i["title"] for i in items] == ["Second", "First"]
