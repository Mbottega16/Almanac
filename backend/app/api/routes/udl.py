from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.routes.resources import SqlInt
from app.schemas.resource import UdlCoverageOut
from app.services import resource_service
from app.services.search import sanitize_query

router = APIRouter()


@router.get("/udl-coverage", response_model=UdlCoverageOut)
def udl_coverage(
    q: str | None = None,
    ids: str | None = None,
    subject: str | None = None,
    grade_band: str | None = None,
    tag: str | None = None,
    audience: str | None = None,
    cost: str | None = None,
    scope: str | None = None,
    resource_type: str | None = None,
    granularity: str | None = None,
    standard: str | None = None,
    age: SqlInt = None,
    duration_min: SqlInt = None,
    duration_max: SqlInt = None,
    db: Session = Depends(get_db),
):
    """Calculate Universal Design for Learning (UDL) coverage for filtered resources.

    Evaluates matching teaching resources against the three core UDL principles
    (Multiple Means of Engagement, Representation, and Action & Expression) and
    resource formats under the specified search criteria. Highlights curriculum
    blind spots so educators can identify missing modalities when assembling lessons.

    Query Parameters:
        q (str | None): Search query for theme, topic, or keyword matching.
        subject (str | None): Academic subject filter (e.g., "Math", "Science").
        grade_band (str | None): Target grade band (e.g., "K-2", "3-5", "6-8", "9-12").
        tag (str | None): Descriptive tag filter.
        audience (str | None): Target audience ("students" for lessons, "educators" for PD).
        cost (str | None): Cost filter ("free", "freemium", "paid").
        scope (str | None): Plan scope ("lesson", "unit", "course", "curriculum").
        resource_type (str | None): Resource format/type (e.g., "video", "worksheet", "simulation").
        granularity (str | None): Resource granularity ("specific" resource vs "collection").
        standard (str | None): Standard code prefix (e.g., "CCSS.MATH.6", "NGSS.MS-LS1").
        age (int | None): Target learner age in years.
        duration_min (int | None): Minimum duration in minutes.
        duration_max (int | None): Maximum duration in minutes.

    Response:
        UdlCoverageOut: Coverage analytics summary:
            - total (int): Total number of matching resources.
            - principles (dict[str, int]): Resource count supporting each UDL principle.
            - formats (dict[str, int]): Resource count broken down by format type.
            - thinnest_principle (str | None): Name of the principle with lowest coverage.
    """
    clean_q = sanitize_query(q) if q else None
    return resource_service.udl_coverage(
        db,
        q=clean_q,
        subject=subject,
        grade_band=grade_band,
        tag=tag,
        audience=audience,
        cost=cost,
        scope=scope,
        resource_type=resource_type,
        granularity=granularity,
        standard=standard,
        age=age,
        ids=ids,
        duration_min=duration_min,
        duration_max=duration_max,
    )


@router.get("/stats")
def library_stats(db: Session = Depends(get_db)):
    """Retrieve catalog-wide coverage statistics, UDL distribution, and grade-band matrices.

    Aggregates library-wide totals grouped by academic subject, cost model,
    curricular scope, link verification status, and grade band. Generates the full
    subject-by-UDL principle coverage matrix and subject-by-grade-band 2D coverage
    matrix, and highlights the thinnest subject/principle and subject/grade-band cells
    to guide collection growth and curation. Powers the Stats dashboard.

    Query Parameters:
        None.

    Response:
        dict: High-level analytics payload:
            - total (int): Overall resource count in the catalog.
            - by_subject (list[dict]): Totals grouped by academic subject.
            - by_cost (list[dict]): Totals grouped by cost tier ("free", "freemium", "paid").
            - by_scope (list[dict]): Totals grouped by plan scope ("lesson", "unit", etc.).
            - by_link_status (list[dict]): Totals grouped by link verification status.
            - by_grade_band (list[dict]): Totals grouped by grade band.
            - subject_udl (dict[str, dict[str, int]]): Two-dimensional subject x UDL principle count grid.
            - subject_grade_band (dict[str, dict[str, int]]): Two-dimensional subject x grade band count grid.
            - thin_cells (list[dict]): Under-represented subject/principle combinations.
            - thin_grade_band_cells (list[dict]): Under-represented subject/grade band combinations.
    """
    return resource_service.library_stats(db)
