"""Public read-only mode (READ_ONLY=true).

The public deployment runs with no ADMIN_PASSWORD, so the auth gate is
dormant — without this mode every write route would be wide open. These
tests pin the server-side block: reads keep working with no login, and
every write route is refused before it can change anything.
"""
import pytest

from app.config import settings

PAYLOAD = {
    "link": "https://example.com/lesson",
    "title": "Example Lesson",
    "description": "A lesson for testing",
    "subject": "Math",
    "grade_band": "3-5",
    "resource_type": "lesson plan",
    "cost": "free",
    "source_site": "Example",
    "tags": ["Fractions"],
    "udl_principles": ["representation"],
}


@pytest.fixture
def read_only(client, monkeypatch):
    monkeypatch.setattr(settings, "read_only", True)
    return client


def test_auth_status_reports_read_only(read_only):
    resp = read_only.get("/api/auth-status")
    assert resp.status_code == 200
    assert resp.json() == {"gate_enabled": False, "read_only": True}


def test_reads_stay_open_without_login(read_only, monkeypatch):
    for path in (
        "/api/health",
        "/api/resources",
        "/api/subjects",
        "/api/grade-bands",
        "/api/resource-types",
        "/api/audiences",
        "/api/credit-types",
        "/api/scopes",
        "/api/publishers",
        "/api/sources",
        "/api/tags",
        "/api/standards",
        "/api/udl-coverage",
        "/api/stats",
        "/api/capture/enabled",
    ):
        resp = read_only.get(path)
        assert resp.status_code == 200, path
    # Detail + random need a row: create one with the mode briefly off.
    monkeypatch.setattr(settings, "read_only", False)
    rid = read_only.post("/api/resources", json=PAYLOAD).json()["id"]
    monkeypatch.setattr(settings, "read_only", True)
    assert read_only.get(f"/api/resources/{rid}").status_code == 200
    assert read_only.get("/api/resources/random").status_code == 200


def test_create_resource_refused(read_only):
    resp = read_only.post("/api/resources", json=PAYLOAD)
    assert resp.status_code == 403
    assert read_only.get("/api/resources").json()["total"] == 0


def test_batch_import_refused(read_only):
    resp = read_only.post("/api/resources/batch", json=[PAYLOAD])
    assert resp.status_code == 403
    assert read_only.get("/api/resources").json()["total"] == 0


def test_capture_research_refused(read_only):
    resp = read_only.post("/api/capture/research", json={"links": ["https://x.com"]})
    assert resp.status_code == 403


def test_update_and_delete_refused(read_only):
    # The middleware refuses before routing, so these are 403 even for
    # an id that does not exist (never 404/405/422).
    resp = read_only.put("/api/resources/1", json=PAYLOAD)
    assert resp.status_code == 403
    resp = read_only.delete("/api/resources/1")
    assert resp.status_code == 403
    resp = read_only.patch("/api/resources/1", json={"title": "x"})
    assert resp.status_code == 403


def test_visit_tracking_refused(read_only):
    resp = read_only.post("/api/resources/1/visit")
    assert resp.status_code == 403


def test_login_and_logout_refused(read_only):
    assert read_only.post("/api/login", json={"password": "x"}).status_code == 403
    assert read_only.post("/api/logout").status_code == 403


def test_read_only_still_blocks_writes_when_password_set(read_only, monkeypatch):
    """Defense in depth: a stray ADMIN_PASSWORD on the public service
    must not reopen writes for anyone, logged in or not."""
    monkeypatch.setattr(settings, "admin_password", "test-password")
    login = read_only.post("/api/login", json={"password": "test-password"})
    assert login.status_code == 403
    resp = read_only.post("/api/resources", json=PAYLOAD)
    assert resp.status_code == 403


def test_writes_work_when_read_only_off(client):
    resp = client.post("/api/resources", json=PAYLOAD)
    assert resp.status_code == 201
    rid = resp.json()["id"]
    assert client.post(f"/api/resources/{rid}/visit").status_code == 200
    assert client.delete(f"/api/resources/{rid}").status_code == 204
