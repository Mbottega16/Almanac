import os
from pathlib import Path
import sys

# Default to in-memory SQLite for test execution if no explicit DATABASE_URL is set.
# This prevents OperationalErrors when tests are invoked from workspace root.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

# Ensure backend root is on sys.path so app and tests imports work consistently
_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.db.base import Base
from app.main import app
from app.models.udl import seed_udl_principles

# ==============================================================================
# Offline Fixture Schema Validator (Standard Test Runner Configuration / CI)
# ==============================================================================
try:
    from tests.test_catalog_schema import (
        CatalogResourceSchema,
        REQUIRED_FIELDS as CATALOG_REQUIRED_FIELDS,
        SUPPORTED_LEVELS,
        assert_valid_catalog_entry,
        assert_valid_fixture_file as assert_valid_catalog_fixture_file,
        generate_schema_diff,
        load_fixture_file as load_catalog_fixture_file,
        validate_catalog_entry,
        validate_fixture_file as validate_catalog_fixture_file,
        validate_url_format,
    )
except ImportError:
    from test_catalog_schema import (
        CatalogResourceSchema,
        REQUIRED_FIELDS as CATALOG_REQUIRED_FIELDS,
        SUPPORTED_LEVELS,
        assert_valid_catalog_entry,
        assert_valid_fixture_file as assert_valid_catalog_fixture_file,
        generate_schema_diff,
        load_fixture_file as load_catalog_fixture_file,
        validate_catalog_entry,
        validate_fixture_file as validate_catalog_fixture_file,
        validate_url_format,
    )

try:
    from tests.test_fixture_schema import (
        ResourceFixtureSchema,
        REQUIRED_FIELDS as FIXTURE_REQUIRED_FIELDS,
        assert_valid_fixture_entry,
        assert_valid_fixture_file as assert_valid_resource_fixture_file,
        find_all_fixture_files,
        generate_fixture_diff,
        load_fixture_file as load_resource_fixture_file,
        validate_fixture_entry,
        validate_fixture_file as validate_resource_fixture_file,
        validate_tag_casing,
    )
except ImportError:
    from test_fixture_schema import (
        ResourceFixtureSchema,
        REQUIRED_FIELDS as FIXTURE_REQUIRED_FIELDS,
        assert_valid_fixture_entry,
        assert_valid_fixture_file as assert_valid_resource_fixture_file,
        find_all_fixture_files,
        generate_fixture_diff,
        load_fixture_file as load_resource_fixture_file,
        validate_fixture_entry,
        validate_fixture_file as validate_resource_fixture_file,
        validate_tag_casing,
    )


def get_all_catalog_fixture_files() -> list[Path]:
    """Discover all catalog fixture JSON files across known fixture directories.

    Scans:
    - backend/tests/fixtures/*.json
    - backend/data/fixtures/*.json
    - backend/data/*.json (excluding metadata like link-status and vercel configs)
    """
    search_dirs = [
        _BACKEND_DIR / "tests" / "fixtures",
        _BACKEND_DIR / "data" / "fixtures",
        _BACKEND_DIR / "data",
    ]
    seen: set[Path] = set()
    discovered: list[Path] = []
    for sdir in search_dirs:
        if sdir.exists() and sdir.is_dir():
            for f in sorted(sdir.glob("*.json")):
                resolved = f.resolve()
                if resolved not in seen and not f.name.startswith("."):
                    if f.name in ("link-status.json", "vercel.json"):
                        continue
                    seen.add(resolved)
                    discovered.append(f)
    return discovered


@pytest.fixture()
def catalog_schema_validator():
    """Offline fixture schema validator for JSON catalog resource entries."""
    return validate_catalog_entry


@pytest.fixture()
def offline_fixture_schema_validator():
    """Offline fixture schema validator for resource fixture entries."""
    return validate_fixture_entry


@pytest.fixture()
def assert_catalog_entry_valid():
    """Helper that asserts a catalog resource entry conforms to schema with informative diffs."""
    return assert_valid_catalog_entry


@pytest.fixture()
def assert_fixture_entry_valid():
    """Helper that asserts a fixture entry conforms to schema with informative diffs."""
    return assert_valid_fixture_entry


@pytest.fixture()
def catalog_fixture_file_validator():
    """Offline validator for catalog fixture JSON files returning (errors, entries)."""
    return validate_catalog_fixture_file


@pytest.fixture()
def assert_catalog_fixture_file_valid():
    """Helper that asserts an entire catalog fixture JSON file conforms to schema."""
    return assert_valid_catalog_fixture_file


@pytest.fixture()
def all_catalog_fixture_files():
    """List of all discovered catalog fixture JSON files across data/ and tests/fixtures/."""
    return get_all_catalog_fixture_files()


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

