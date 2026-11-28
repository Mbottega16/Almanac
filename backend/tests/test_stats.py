from app.services import resource_service
from app.services.resource_service import GRADE_BANDS


def _create_resource(client, **overrides):
    payload = {
        "link": "https://example.com/item",
        "title": "Example Item",
        "description": "Item description",
        "subject": "Math",
        "grade_band": "3-5",
        "resource_type": "lesson plan",
        "cost": "free",
        "scope": "lesson",
        "source_site": "example.com",
        "tags": ["testing"],
        "udl_principles": ["representation"],
    }
    payload.update(overrides)
    res = client.post("/api/resources", json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_stats_endpoint_structure(client):
    """GET /api/stats returns complete structure with by_grade_band and subject_grade_band."""
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()

    assert "total" in data
    assert "by_subject" in data
    assert "by_cost" in data
    assert "by_scope" in data
    assert "by_link_status" in data
    assert "by_grade_band" in data
    assert "subject_udl" in data
    assert "subject_grade_band" in data
    assert "thin_cells" in data
    assert "thin_grade_band_cells" in data

    assert isinstance(data["by_grade_band"], list)
    assert isinstance(data["subject_grade_band"], dict)
    assert isinstance(data["thin_grade_band_cells"], list)


def test_stats_grade_band_counts_and_2d_matrix(client):
    """Verify by_grade_band aggregation and subject x grade_band 2D matrix calculation."""
    _create_resource(client, link="https://math1.com", subject="Math", grade_band="3-5")
    _create_resource(client, link="https://math2.com", subject="Math", grade_band="3-5")
    _create_resource(client, link="https://math3.com", subject="Math", grade_band="K-2")
    _create_resource(client, link="https://sci1.com", subject="Science", grade_band="9-12")
    _create_resource(client, link="https://ela1.com", subject="ELA / Reading", grade_band="PreK")

    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()

    assert data["total"] == 5

    # Check by_grade_band counts
    counts_by_gb = {item["name"]: item["count"] for item in data["by_grade_band"]}
    assert counts_by_gb["3-5"] == 2
    assert counts_by_gb["K-2"] == 1
    assert counts_by_gb["9-12"] == 1
    assert counts_by_gb["PreK"] == 1

    # Check subject_grade_band matrix
    matrix = data["subject_grade_band"]
    assert "Math" in matrix
    assert "Science" in matrix
    assert "ELA / Reading" in matrix

    # Math column counts
    assert matrix["Math"]["3-5"] == 2
    assert matrix["Math"]["K-2"] == 1
    assert matrix["Math"]["9-12"] == 0
    assert matrix["Math"]["PreK"] == 0

    # Science column counts
    assert matrix["Science"]["9-12"] == 1
    assert matrix["Science"]["3-5"] == 0

    # ELA column counts
    assert matrix["ELA / Reading"]["PreK"] == 1
    assert matrix["ELA / Reading"]["6-8"] == 0

    # All canonical grade bands must be present as columns in each subject row
    for band in GRADE_BANDS:
        assert band in matrix["Math"]
        assert band in matrix["Science"]
        assert band in matrix["ELA / Reading"]


def test_stats_thinnest_grade_bands(client):
    """Verify thin_grade_band_cells orders lowest-count cells first."""
    _create_resource(client, link="https://m1.com", subject="Math", grade_band="3-5")
    _create_resource(client, link="https://m2.com", subject="Math", grade_band="3-5")
    _create_resource(client, link="https://s1.com", subject="Science", grade_band="9-12")

    resp = client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()

    thin_cells = data["thin_grade_band_cells"]
    assert len(thin_cells) <= 8
    # Cells with count 0 should appear before cells with count > 0
    for cell in thin_cells:
        assert "subject" in cell
        assert "grade_band" in cell
        assert "count" in cell

    # First cells must be 0-count combinations
    assert thin_cells[0]["count"] == 0

    # Alias keys are present
    assert data["subject_by_grade_band"] == data["subject_grade_band"]
    assert data["thinnest_grade_bands"] == data["thin_grade_band_cells"]


def test_library_stats_service_direct(db_session):
    """Direct service call on empty database returns empty valid mappings."""
    stats = resource_service.library_stats(db_session)
    assert stats["total"] == 0
    assert stats["by_grade_band"] == []
    assert stats["subject_grade_band"] == {}
    assert stats["thin_grade_band_cells"] == []
