from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import settings
from app.schemas.capture import BatchImportRequest, BatchImportResult
from app.schemas.resource import ResourceCreate
from app.services import capture, capture_service

router = APIRouter()


@router.post("/resources/batch", response_model=BatchImportResult)
def batch_import(items: list[BatchImportRequest], db: Session = Depends(get_db)):
    """Batch import and upsert teaching resources by canonical URL.

    Imports a collection of candidate teaching resources. Upserts each record
    using its canonical link as the unique identifier; re-importing an existing
    URL updates its fields in place rather than creating duplicate entries.
    Both manual capture workflows and automated intake pipelines commit through
    this endpoint.

    Request Body:
        items (list[BatchImportRequest]): List of resource import records to insert or update.

    Response:
        BatchImportResult: Import execution statistics:
            - inserted (int): Number of newly added resources.
            - updated (int): Number of existing resources updated in place.
            - errors (list[str]): Error messages for items that failed import or validation.
    """
    return capture.batch_import(items, db)


class ResearchRequest(BaseModel):
    links: list[str]
    notes: str | None = None


class ResearchResponse(BaseModel):
    # Draft, UNSAVED resources — review them, then POST the ones you want to
    # /api/resources/batch to actually store them.
    drafts: list[ResourceCreate]


@router.get("/capture/enabled")
def capture_enabled():
    """Check if automated AI-assisted resource research is enabled.

    Determines whether an Anthropic API key is configured to allow live,
    agent-assisted URL analysis and metadata generation. Powers the frontend
    capture UI visibility toggle.

    Query Parameters:
        None.

    Response:
        dict: Feature enablement flag:
            - enabled (bool): True if live AI research is available, False otherwise.
    """
    return {"enabled": bool(settings.anthropic_api_key)}


@router.post("/capture/research", response_model=ResearchResponse)
def research(body: ResearchRequest):
    """Research candidate URLs and generate draft resource metadata using AI.

    Inspects external URLs and extracts structured educational metadata (title,
    summary, pedagogical subject, grade band, and UDL alignments). Generates
    draft, unsaved resources for teacher review. Nothing is written to the
    database until explicitly approved and posted to the batch import endpoint.
    Returns HTTP 503 if AI research capability is not configured.

    Request Body:
        body (ResearchRequest): Research input options:
            - links (list[str]): Non-empty list of candidate web URLs to analyze.
            - notes (str | None): Optional instructional context or search hints.

    Response:
        ResearchResponse: Draft resource proposals:
            - drafts (list[ResourceCreate]): Unsaved resource drafts ready for review.
    """
    if not body.links:
        raise HTTPException(status_code=422, detail="Provide at least one link")
    try:
        drafts = capture_service.research_links(body.links, body.notes)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return ResearchResponse(drafts=drafts)
