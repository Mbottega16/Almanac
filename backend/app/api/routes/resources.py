from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.resource import Resource
from app.schemas.resource import (
    ResourceCreate,
    ResourceListOut,
    ResourceOut,
    ResourceUpdate,
)
from app.services import resource_service
from app.services.search import (
    build_fts_query,
    sanitize_fts_query,
    sanitize_fts5_query,
    sanitize_query,
)

router = APIRouter()

# Far above the library's planned size; keeps a hostile offset from overflowing SQLite.
MAX_OFFSET = 1_000_000

# SQLite integers are 64-bit. A bigger id or number raises OverflowError in the driver,
# which used to come back as a 500. Out of range now answers 422.
INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1
ResourceId = Annotated[int, Path(ge=INT64_MIN, le=INT64_MAX)]
SqlInt = Annotated[int | None, Query(ge=INT64_MIN, le=INT64_MAX)]


def _to_out(resource: Resource) -> ResourceOut:
    return ResourceOut(
        id=resource.id,
        link=resource.link,
        title=resource.title,
        description=resource.description,
        description_source=resource.description_source,
        subject=resource.subject,
        grade_band=resource.grade_band,
        age_min=resource.age_min,
        age_max=resource.age_max,
        resource_type=resource.resource_type,
        scope=resource.scope,
        publisher=resource.publisher,
        duration_minutes=resource.duration_minutes,
        materials=resource.materials,
        learning_outcomes=resource_service.outcomes_to_list(resource.learning_outcomes),
        cost=resource.cost,
        price_note=resource.price_note,
        source_site=resource.source_site,
        license=resource.license,
        standards=resource.standards,
        granularity=resource.granularity,
        udl_rationale=resource.udl_rationale,
        audience=resource.audience or "students",
        credit_type=resource.credit_type,
        credit_hours=resource.credit_hours,
        credit_note=resource.credit_note,
        plan_text=(
            resource.evidence
            if resource.link.startswith("almanac-original://")
            else None
        ),
        tags=[t.name for t in resource.tags],
        udl_principles=[p.name for p in resource.udl_principles],
        standard_codes=[s.code for s in resource.standards_rel],
        source=resource.source,
        link_status=resource.link_status,
        link_checked_at=resource.link_checked_at,
        visited_at=resource.visited_at,
        created_at=resource.created_at,
        updated_at=resource.updated_at,
    )


@router.get("/resources", response_model=ResourceListOut)
def search_resources(
    q: str | None = None,
    ids: str | None = None,
    subject: str | None = None,
    grade_band: str | None = None,
    resource_type: str | None = None,
    scope: str | None = None,
    publisher: str | None = None,
    granularity: str | None = None,
    cost: str | None = None,
    source_site: str | None = None,
    udl: str | None = None,
    tag: str | None = None,
    standard: str | None = None,
    age: SqlInt = None,
    duration_min: SqlInt = None,
    duration_max: SqlInt = None,
    audience: str | None = None,
    credit_type: str | None = None,
    sort: str = "newest",
    limit: int = Query(60, ge=1, le=200),
    offset: int = Query(0, ge=0, le=MAX_OFFSET),
    db: Session = Depends(get_db),
):
    """Search and filter teaching resources with pagination and full-text ranking.

    Performs multi-criteria faceted queries across the teaching resource catalog.
    Combines SQLite FTS5 full-text keyword indexing across titles, descriptions,
    and tags with relational filters for subject, grade band, format, scope, cost,
    standard codes, and UDL principles. Supports cursor pagination and custom sorting.

    Query Parameters:
        q (str | None): Free-text search terms matching title, description, or tags.
        ids (str | None): Optional comma-separated integer IDs to filter by (e.g. "1,2,3").
        subject (str | None): Academic subject filter (e.g., "Math", "Science").
        grade_band (str | None): Target grade band (e.g., "K-2", "3-5", "6-8", "9-12").
        resource_type (str | None): Resource format/type (e.g., "video", "worksheet", "simulation").
        scope (str | None): Instructional scope ("lesson", "unit", "course", "curriculum").
        publisher (str | None): Content publisher or creator organization name.
        granularity (str | None): Resource granularity ("specific" resource vs "collection").
        cost (str | None): Cost filter ("free", "freemium", "paid").
        source_site (str | None): Origin domain hostname.
        udl (str | None): UDL principle ("Engagement", "Representation", "Action & Expression").
        tag (str | None): Exact tag name filter.
        standard (str | None): Educational standard code prefix or exact match.
        age (int | None): Target student age in years (filters within [age_min, age_max]).
        duration_min (int | None): Minimum duration in minutes.
        duration_max (int | None): Maximum duration in minutes.
        audience (str | None): Target audience ("students" for lesson planning, "educators" for PD).
        credit_type (str | None): Professional credit type filter (or "any" for all credit-bearing).
        sort (str): Result sort order ("newest", "oldest", "title", "score"). Defaults to "newest".
        limit (int): Maximum records to return in this page (1 to 200). Defaults to 60.
        offset (int): Starting record offset for pagination. Defaults to 0.

    Response:
        ResourceListOut: Paginated resource search results:
            - total (int): Total number of matching resources across all pages.
            - items (list[ResourceOut]): Array of detailed resource records for the current page.
            - matched_terms (list[str]): Search terms successfully matched by FTS index.
            - unmatched_terms (list[str]): Search terms not found in indexed documents.
            - broadened (bool): True if strict matching yielded few results and search broadened.
    """
    clean_q = sanitize_query(q) if q else None
    total, items, meta = resource_service.list_resources(
        db, clean_q, subject, grade_band, resource_type, scope, publisher, granularity,
        cost, source_site, udl, tag, standard, age, limit, offset,
        audience=audience, credit_type=credit_type, sort=sort, ids=ids,
        duration_min=duration_min, duration_max=duration_max,
    )
    return ResourceListOut(
        total=total,
        items=[_to_out(r) for r in items],
        matched_terms=meta.get("matched_terms", []),
        unmatched_terms=meta.get("unmatched_terms", []),
        broadened=meta.get("broadened", False),
    )


@router.post("/resources", response_model=ResourceOut, status_code=201)
def create_resource(data: ResourceCreate, db: Session = Depends(get_db)):
    """Create a new teaching resource in the catalog.

    Validates and stores a new teaching resource record, linking its associated tags,
    UDL principles, and parsed curriculum standards. Rejects duplicate URLs with an
    HTTP 409 Conflict error.

    Request Body:
        data (ResourceCreate): Resource attributes including URL, title, description,
            subject, grade band, resource type, cost, and pedagogical metadata.

    Response:
        ResourceOut: Newly created resource record including generated ID and timestamps.
            Status code 201 Created.
    """
    if resource_service.get_resource_by_link(db, data.link) is not None:
        raise HTTPException(status_code=409, detail="A resource with this link already exists")
    return _to_out(resource_service.create_resource(db, data))


@router.get("/resources/random", response_model=ResourceOut)
def random_resource(
    subject: str | None = None,
    tag: str | None = None,
    cost: str | None = None,
    audience: str | None = "students",
    db: Session = Depends(get_db),
):
    """Retrieve a single random resource matching optional filter constraints.

    Picks one random active resource to power the 'Surprise me' discovery button.
    Supports optional narrowing by subject, tag, cost, and audience track. Dead or
    unreachable links are automatically excluded.

    Query Parameters:
        subject (str | None): Optional subject constraint (e.g., "Science").
        tag (str | None): Optional tag constraint.
        cost (str | None): Optional cost tier constraint ("free", "freemium", "paid").
        audience (str | None): Target audience ("students" or "educators"). Defaults to "students".

    Response:
        ResourceOut: Randomly selected resource details. Raises 404 if no resource matches.
    """
    resource = resource_service.random_resource(db, subject, tag, cost, audience=audience)
    if resource is None:
        raise HTTPException(status_code=404, detail="No resources match")
    return _to_out(resource)


@router.get("/resources/{resource_id}", response_model=ResourceOut)
def get_resource(resource_id: ResourceId, db: Session = Depends(get_db)):
    """Retrieve a single teaching resource by its unique identifier.

    Fetches complete resource details, including associated tags, aligned UDL
    principles, and parsed educational standard codes.

    Path Parameters:
        resource_id (int): Primary key identifier of the resource.

    Response:
        ResourceOut: Complete resource detail record. Raises 404 if not found.
    """
    resource = resource_service.get_resource(db, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _to_out(resource)


@router.put("/resources/{resource_id}", response_model=ResourceOut)
def update_resource(resource_id: ResourceId, data: ResourceUpdate, db: Session = Depends(get_db)):
    """Update metadata and relationships for an existing teaching resource.

    Applies partial or full updates to a resource record's fields, refreshes tag
    and UDL principle relationships, re-extracts educational standard codes, and
    updates full-text search index entries.

    Path Parameters:
        resource_id (int): Primary key identifier of the resource to update.

    Request Body:
        data (ResourceUpdate): Resource fields to modify.

    Response:
        ResourceOut: Updated resource detail record. Raises 404 if not found.
    """
    resource = resource_service.get_resource(db, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _to_out(resource_service.update_resource(db, resource, data))


@router.delete("/resources/{resource_id}", status_code=204)
def delete_resource(resource_id: ResourceId, db: Session = Depends(get_db)):
    """Delete a teaching resource from the catalog by ID.

    Permanently removes the resource record, cleans up tag and standard code
    associations, and purges the resource from the full-text search index.

    Path Parameters:
        resource_id (int): Primary key identifier of the resource to remove.

    Response:
        None: Returns HTTP 204 No Content on successful deletion. Raises 404 if not found.
    """
    resource = resource_service.get_resource(db, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    resource_service.delete_resource(db, resource)


@router.post("/resources/{resource_id}/visit", response_model=ResourceOut)
def visit_resource(resource_id: ResourceId, db: Session = Depends(get_db)):
    """Record an outbound visit to an external teaching resource.

    Updates the `visited_at` timestamp when an educator clicks through to an external
    resource URL, enabling the user interface to display visited badges and recency cues.

    Path Parameters:
        resource_id (int): Primary key identifier of the visited resource.

    Response:
        ResourceOut: Resource record with updated `visited_at` timestamp. Raises 404 if not found.
    """
    resource = resource_service.get_resource(db, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _to_out(resource_service.mark_visited(db, resource))

