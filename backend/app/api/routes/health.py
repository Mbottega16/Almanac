from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.resource import Resource

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Open (no login). Fast warmup ping on SQLite database that returns
    resource count without loading search models."""
    db.execute(text("SELECT 1"))
    count = db.query(func.count(Resource.id)).scalar() or 0
    return {
        "status": "healthy",
        "resources": count,
    }
