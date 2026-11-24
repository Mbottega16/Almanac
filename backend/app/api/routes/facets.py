from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.resource import NameCount, StandardCount
from app.services import resource_service

router = APIRouter()


def _as_counts(rows) -> list[NameCount]:
    return [NameCount(name=name, count=count) for name, count in rows]


@router.get("/subjects", response_model=list[NameCount])
def list_subjects(db: Session = Depends(get_db)):
    """List all academic subjects with associated resource counts.

    Retrieves all distinct academic subjects indexed in the library, along with
    the number of active resources associated with each subject.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Subject facets sorted by count:
            - name (str): Subject name (e.g., "Math", "Science", "Social Studies").
            - count (int): Number of resources in this subject.
    """
    return _as_counts(resource_service.list_subjects_with_counts(db))


@router.get("/grade-bands", response_model=list[NameCount])
def list_grade_bands(db: Session = Depends(get_db)):
    """List all grade bands with associated resource counts.

    Retrieves all distinct grade level band classifications (e.g., "PreK",
    "K-2", "3-5", "6-8", "9-12") and the count of resources available for each band.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Grade band facets:
            - name (str): Grade band identifier.
            - count (int): Number of resources assigned to this grade band.
    """
    return _as_counts(resource_service.list_grade_bands_with_counts(db))


@router.get("/resource-types", response_model=list[NameCount])
def list_resource_types(db: Session = Depends(get_db)):
    """List all resource format types with associated counts.

    Retrieves all distinct format classifications (e.g., "video", "worksheet",
    "lesson_plan", "simulation", "interactive") and the count of resources in each format.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Resource format facets:
            - name (str): Format name or type identifier.
            - count (int): Number of resources matching this format.
    """
    return _as_counts(resource_service.list_resource_types_with_counts(db))


@router.get("/audiences", response_model=list[NameCount])
def list_audiences(db: Session = Depends(get_db)):
    """List all audience tracks with associated resource counts.

    Retrieves distinct target audience categories, distinguishing between
    classroom instructional materials for students and professional development
    materials for educators.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Audience facet items:
            - name (str): Audience identifier ("students" or "educators").
            - count (int): Number of resources cataloged for this audience.
    """
    return _as_counts(resource_service.list_audiences_with_counts(db))


@router.get("/credit-types", response_model=list[NameCount])
def list_credit_types(db: Session = Depends(get_db)):
    """List continuing education credit types with associated counts.

    Retrieves all distinct professional development credit types (e.g., "CEU",
    "clock_hours", "graduate_credit") recognized on educator-facing resources, along
    with available resource counts.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Credit type facet items:
            - name (str): Credit type identifier.
            - count (int): Number of resources offering this credit type.
    """
    return _as_counts(resource_service.list_credit_types_with_counts(db))


@router.get("/scopes", response_model=list[NameCount])
def list_scopes(db: Session = Depends(get_db)):
    """List curriculum plan scopes with associated resource counts.

    Retrieves distinct instructional plan scopes ("lesson", "unit", "course",
    "curriculum") representing the instructional duration or breadth of resources,
    with associated counts.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Scope facet items:
            - name (str): Curricular scope category.
            - count (int): Number of resources categorized under this scope.
    """
    return _as_counts(resource_service.list_scopes_with_counts(db))


@router.get("/publishers", response_model=list[NameCount])
def list_publishers(db: Session = Depends(get_db)):
    """List content publishers and creators with associated counts.

    Retrieves distinct publishing bodies, content providers, and educational
    organizations represented in the library, along with their resource counts.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Publisher facet items:
            - name (str): Publisher or creator name.
            - count (int): Number of resources provided by this publisher.
    """
    return _as_counts(resource_service.list_publishers_with_counts(db))


@router.get("/sources", response_model=list[NameCount])
def list_sources(db: Session = Depends(get_db)):
    """List source website domains with associated resource counts.

    Retrieves distinct origin domain hostnames for all indexed resources,
    together with the count of resources hosted on each domain.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Source site facet items:
            - name (str): Domain hostname or site label.
            - count (int): Number of resources sourced from this site.
    """
    return _as_counts(resource_service.list_sources_with_counts(db))


@router.get("/tags", response_model=list[NameCount])
def list_tags(db: Session = Depends(get_db)):
    """List all descriptive tags with associated resource counts.

    Retrieves all topical, pedagogical, and skill tags applied to catalog resources,
    ordered by frequency of occurrence.

    Query Parameters:
        None.

    Response:
        list[NameCount]: Tag facet items:
            - name (str): Tag name.
            - count (int): Number of resources tagged with this term.
    """
    return _as_counts(resource_service.list_tags_with_counts(db))


@router.get("/standards", response_model=list[StandardCount])
def list_standards(db: Session = Depends(get_db)):
    """List educational standard codes with associated resource counts.

    Retrieves parsed curriculum standard codes (e.g., Common Core State Standards,
    Next Generation Science Standards, C3 Framework) extracted from resource metadata,
    enabling direct browsing by academic standard.

    Query Parameters:
        None.

    Response:
        list[StandardCount]: Standard code facet items:
            - code (str): Standard identifier code (e.g., "CCSS.MATH.6.RP.A.3").
            - framework (str): Curriculum framework ("CCSS", "NGSS", "C3").
            - count (int): Number of resources aligned to this standard.
            - name (str): Display name for the standard code.
    """
    return [
        StandardCount(code=code, framework=framework, count=count, name=code)
        for code, framework, count in resource_service.list_standards_with_counts(db)
    ]
