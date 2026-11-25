import os

# Default to in-memory SQLite for test execution if no explicit DATABASE_URL is set.
# This prevents OperationalErrors when tests are invoked from workspace root.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.db.base import Base
from app.main import app
from app.models.udl import seed_udl_principles


@pytest.fixture()
def db_session():
    """A fresh in-memory SQLite database per test — never touches data/almanac.db."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    import app.models  # noqa: F401  (register every model on Base.metadata)

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    seed_udl_principles(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # base_url must be https: the login cookie is Secure (matches production,
    # which is always behind TLS), and a Secure cookie is never resent over
    # plain http — the default TestClient base_url — even within one client.
    with TestClient(app, base_url="https://testserver") as c:
        yield c
    app.dependency_overrides.clear()
