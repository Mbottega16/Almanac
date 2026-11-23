import time

from app.config import settings
from app.models.resource import Resource


def test_healthcheck(client, db_session):
    """Verify response status 200, latency under 100ms, and accurate resource count."""
    start = time.perf_counter()
    resp = client.get("/api/health")
    latency = time.perf_counter() - start

    assert resp.status_code == 200
    assert latency < 0.1, f"Healthcheck took {latency:.4f}s, expected under 100ms"

    body = resp.json()
    assert body["status"] == "healthy"
    assert body["resources"] == 0

    # Add resources and verify count updates
    res1 = Resource(link="https://example.com/math", subject="Math")
    res2 = Resource(link="https://example.com/science", subject="Science")
    db_session.add_all([res1, res2])
    db_session.commit()

    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["resources"] == 2


def test_healthcheck_without_heavy_search_models():
    """Verify the health route does not import or invoke heavy search models."""
    from app.api.routes import health

    assert not hasattr(health, "search"), "health route should not reference search service"


def test_healthcheck_open_when_auth_active(client, monkeypatch):
    """Healthcheck must stay open and responsive even when auth gate is active."""
    monkeypatch.setattr(settings, "admin_password", "warmup-secret")
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert "resources" in body
