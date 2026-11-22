"""Batch import service (atomic transaction for batch capture)."""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.routes.resources import _to_out
from app.schemas.capture import BatchImportRequest, BatchImportResult
from app.services import resource_service


def batch_import(
    items: list[BatchImportRequest], db: Session = Depends(get_db)
) -> BatchImportResult:
    """Upserts each resource on `link` — re-importing an existing link updates
    it in place instead of duplicating. Executes in a single atomic transaction:
    passes commit=False to upsert_resource during loop execution, committing a
    single db.commit() at completion and triggering db.rollback() on exception."""
    created, updated = [], []
    try:
        for item in items:
            resource, was_created = resource_service.upsert_resource(
                db, item, commit=False
            )
            (created if was_created else updated).append(_to_out(resource))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return BatchImportResult(created=created, updated=updated)
