from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.resource import Resource

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Perform a lightweight health check and database ping.

    Executes a fast warmup ping on the SQLite database to verify connectivity
    and returns the total count of stored resources without loading full search
    indices or heavy models. Does not require authentication.

    Query Parameters:
        None.

    Response:
        dict: Health status payload:
            - status (str): Service status ("healthy").
            - resources (int): Total count of resources currently stored in the database.
    """
    db.execute(text("SELECT 1"))
    count = db.query(func.count(Resource.id)).scalar() or 0
    return {
        "status": "healthy",
        "resources": count,
    }
