import re
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.resource import Resource, resource_tags, resource_udl
from app.models.standard import Standard, resource_standards
from app.models.tag import Tag
from app.models.udl import UDL_PRINCIPLES, UdlPrinciple
from app.services import search
from app.services.links import canonical_link

# Largest integer SQLite can store; anything bigger raises OverflowError if bound.
_SQLITE_MAX_INT = 2**63 - 1

# Pull recognisable standard codes out of the free-text `standards` field so
# they can become real filterable rows. Deliberately conservative — a code
# it doesn't recognise stays in the text column and just isn't filterable.
_STANDARD_PATTERNS = (
    # NGSS performance expectations: MS-LS1-1, 3-LS1-1, HS-PS2-4, K-ESS2-1
    ("NGSS", re.compile(r"\b(?:K|[1-5]|MS|HS)-[A-Z]{2,4}\d?-\d{1,2}\b")),
    # C3 Framework: D2.Civ.1.6-8, D2.His.3.9-12
    ("C3", re.compile(r"\bD[1-4]\.[A-Za-z]{2,4}\.\d{1,2}\.(?:K-2|3-5|6-8|9-12)\b")),
    # CCSS full form: CCSS.MATH.CONTENT.6.RP.A.3, CCSS.ELA-LITERACY.RL.6.1
    ("CCSS", re.compile(r"\bCCSS\.[A-Z-]+(?:\.[A-Z0-9]+){2,6}[a-z]?\b", re.I)),
    # CCSS loose form: 6.RP.A.3, K.CC.A.1, RL.6.1, W.7.2.b
    ("CCSS", re.compile(r"\b(?:K|\d{1,2}|[A-Z]{1,3})\.[A-Z]{1,3}(?:\.[A-Z0-9]+){1,4}[a-z]?\b")),
)


def extract_standard_codes(raw: str | None) -> list[tuple[str, str]]:
    """(framework, normalized code) pairs found in a free-text standards
    string. Deduped, order-preserving."""
    if not raw:
        return []
    seen: dict[str, str] = {}
    for framework, pat in _STANDARD_PATTERNS:
        for m in pat.findall(raw):
            code = m.upper().strip(". ")
            if len(code) >= 4 and code not in seen:
                seen[code] = framework
    # The loose CCSS pattern also matches the tail of a full "CCSS.x.y.z"
    # code — drop the bare duplicate when the full form is present.
    full = [c for c in seen if c.startswith("CCSS.")]
    for code in list(seen):
        if not code.startswith("CCSS.") and any(f.endswith("." + code) for f in full):
            del seen[code]
    return [(fw, code) for code, fw in seen.items()]

# When a source only gives a grade band, back-fill an age range from it so the
# `age` filter works library-wide. Rough but useful (US grade -> typical age).
GRADE_TO_AGE = {
    "PreK": (3, 5),
    "K-2": (5, 8),
    "3-5": (8, 11),
    "6-8": (11, 14),
    "9-12": (14, 18),
    "HigherEd/Adult": (18, 99),
    "All": (5, 18),
}

GRADE_BANDS = ("PreK", "K-2", "3-5", "6-8", "9-12", "HigherEd/Adult", "All")

# Plain scalar columns copied straight from the payload on create/upsert.
_SCALAR_FIELDS = (
    "title", "description", "description_source", "subject", "grade_band",
    "age_min", "age_max", "resource_type", "scope", "publisher",
    "duration_minutes", "materials",
    "cost", "price_note", "source_site", "license", "standards",
    "granularity", "udl_rationale", "audience", "credit_type", "credit_hours",
    "credit_note",
)

AUDIENCES = ("students", "educators")
CREDIT_TYPES = ("ceu", "pd_hours", "certificate", "graduate_credit")


def _outcomes_to_str(outcomes: list[str] | None) -> str | None:
    if not outcomes:
        return None
    cleaned = [o.strip() for o in outcomes if o and o.strip()]
    return "\n".join(cleaned) or None


def outcomes_to_list(raw: str | None) -> list[str]:
    return [line for line in (raw or "").splitlines() if line.strip()]


def _get_or_create_tags(db: Session, names: list[str]) -> list[Tag]:
    tags = []
    for raw in names:
        name = raw.strip().lower()
        if not name:
            continue
        tag = db.execute(select(Tag).where(Tag.name == name)).scalar_one_or_none()
        if tag is None:
            tag = Tag(name=name)
            db.add(tag)
            db.flush()
        tags.append(tag)
    return tags


def _get_or_create_standards(db: Session, raw: str | None) -> list[Standard]:
    out = []
    for framework, code in extract_standard_codes(raw):
        std = db.execute(select(Standard).where(Standard.code == code)).scalar_one_or_none()
        if std is None:
            std = Standard(code=code, framework=framework)
            db.add(std)
            db.flush()
        out.append(std)
    return out


def _resolve_udl(db: Session, names: list[str]) -> list[UdlPrinciple]:
    """UDL principles are a fixed set — unknown names are dropped rather than
    created, so the lookup table stays exactly the three canonical rows."""
    wanted = {n.strip().lower() for n in names if n.strip().lower() in UDL_PRINCIPLES}
    if not wanted:
        return []
    return list(
        db.execute(select(UdlPrinciple).where(UdlPrinciple.name.in_(wanted))).scalars()
    )


def _normalize_audience_fields(resource: Resource) -> None:
    """Research passes and captures phrase these loosely ("Educators",
    "none", "CEU"). Snap them to the fixed values the filters use; an unknown
    audience is treated as student-facing, the library's default."""
    audience = (resource.audience or "").strip().lower()
    resource.audience = audience if audience in AUDIENCES else "students"
    credit = (resource.credit_type or "").strip().lower()
    resource.credit_type = credit if credit in CREDIT_TYPES else None
    if resource.credit_type is None:
        resource.credit_hours = None


def _apply_fields(db: Session, resource: Resource, data) -> None:
    """Copy scalars + relationships + derived fields from a payload onto a
    Resource. Shared by create and upsert so they never drift apart."""
    for field in _SCALAR_FIELDS:
        setattr(resource, field, getattr(data, field))
    _normalize_audience_fields(resource)
    # Audit-only column: present on ResourceCreate, not on ResourceUpdate.
    if getattr(data, "evidence", None) is not None:
        resource.evidence = data.evidence
    resource.learning_outcomes = _outcomes_to_str(data.learning_outcomes)
    # Back-fill an age range from the grade band when the source didn't give one.
    if resource.age_min is None and resource.age_max is None and data.grade_band in GRADE_TO_AGE:
        resource.age_min, resource.age_max = GRADE_TO_AGE[data.grade_band]
    resource.tags = _get_or_create_tags(db, data.tags)
    resource.udl_principles = _resolve_udl(db, data.udl_principles)
    resource.standards_rel = _get_or_create_standards(db, data.standards)


def _base_query(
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
    age: int | None = None,
    audience: str | None = None,
    credit_type: str | None = None,
    ids: str | list[int] | None = None,
    duration_min: int | None = None,
    duration_max: int | None = None,
):
    """Hard filters only. Free-text `q` is not a filter here — it's a ranking
    problem, handled by `app.services.search` so that a query which matches
    nothing exactly can still fall back to what the library does have."""
    stmt = select(Resource)
    if ids is not None:
        if isinstance(ids, str):
            parsed_ids = []
            for part in ids.split(","):
                part = part.strip()
                if part:
                    try:
                        value = int(part)
                    except ValueError:
                        continue
                    # An id past SQLite's integer range matches no row; passing it
                    # to the query raises OverflowError (a 500) instead.
                    if -_SQLITE_MAX_INT <= value <= _SQLITE_MAX_INT:
                        parsed_ids.append(value)
            if parsed_ids or ids.strip():
                stmt = stmt.where(Resource.id.in_(parsed_ids))
        else:
            parsed_ids = [int(x) for x in ids]
            stmt = stmt.where(Resource.id.in_(parsed_ids))
    if audience:
        stmt = stmt.where(Resource.audience == audience)
    if credit_type == "any":
        stmt = stmt.where(Resource.credit_type.is_not(None))
    elif credit_type:
        stmt = stmt.where(Resource.credit_type == credit_type)
    if subject:
        stmt = stmt.where(Resource.subject == subject)
    if grade_band:
        stmt = stmt.where(Resource.grade_band == grade_band)
    if resource_type:
        stmt = stmt.where(Resource.resource_type == resource_type)
    if scope:
        stmt = stmt.where(Resource.scope == scope)
    if publisher:
        stmt = stmt.where(Resource.publisher == publisher)
    if granularity:
        stmt = stmt.where(Resource.granularity == granularity)
    if cost:
        stmt = stmt.where(Resource.cost == cost)
    if source_site:
        stmt = stmt.where(Resource.source_site == source_site)
    if age is not None:
        stmt = stmt.where(
            Resource.age_min.is_not(None),
            Resource.age_max.is_not(None),
            Resource.age_min <= age,
            Resource.age_max >= age,
        )
    if duration_min is not None:
        stmt = stmt.where(
            Resource.duration_minutes.is_not(None),
            Resource.duration_minutes >= duration_min,
        )
    if duration_max is not None:
        stmt = stmt.where(
            Resource.duration_minutes.is_not(None),
            Resource.duration_minutes <= duration_max,
        )
    if tag:
        stmt = stmt.join(Resource.tags).where(Tag.name == tag.strip().lower())
    if udl:
        stmt = stmt.join(Resource.udl_principles).where(
            UdlPrinciple.name == udl.strip().lower()
        )
    if standard:
        std_clean = standard.strip().upper()
        stmt = stmt.join(Resource.standards_rel).where(
            or_(
                Standard.code == std_clean,
                Standard.code.like(f"{std_clean}.%"),
                Standard.code.like(f"{std_clean}-%"),
            )
        ).distinct()
    return stmt


def _order_by_for(sort: str | None):
    s = (sort or "").strip().lower()
    if s == "age_asc":
        return (Resource.age_min.asc().nulls_last(), Resource.age_max.asc().nulls_last(), Resource.id.asc())
    if s == "age_desc":
        return (Resource.age_min.desc().nulls_last(), Resource.age_max.desc().nulls_last(), Resource.id.asc())
    if s == "duration_asc":
        return (Resource.duration_minutes.asc().nulls_last(), Resource.id.asc())
    if s == "title_asc":
        return (func.lower(Resource.title).asc().nulls_last(), Resource.id.asc())
    return (Resource.created_at.desc(), Resource.id.desc())


def list_resources(
    db: Session,
    q: str | None = None,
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
    age: int | None = None,
    limit: int = 50,
    offset: int = 0,
    audience: str | None = None,
    credit_type: str | None = None,
    sort: str = "newest",
    ids: str | None = None,
    duration_min: int | None = None,
    duration_max: int | None = None,
) -> tuple[int, list[Resource], dict]:
    """Returns (total, page, search_meta). `search_meta` is empty for a plain
    filter browse and describes the query's fate when `q` is set — which
    terms the library had nothing for, and whether those had to be dropped."""
    filters = dict(
        subject=subject, grade_band=grade_band, resource_type=resource_type,
        scope=scope, publisher=publisher, granularity=granularity, cost=cost,
        source_site=source_site, udl=udl, tag=tag, standard=standard, age=age,
        audience=audience, credit_type=credit_type, ids=ids,
        duration_min=duration_min, duration_max=duration_max,
    )
    stmt = _base_query(**filters)
    result = search.rank(db, q, _allowed_ids(db, stmt, filters)) if q and q.strip() else None
    if result is None:
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        page = stmt.order_by(*_order_by_for(sort))
        page = page.limit(limit).offset(offset).options(*_CARD_LOADS)
        return total, list(db.execute(page).scalars().unique()), {}

    ids = result["ids"]
    meta = {k: result[k] for k in ("matched_terms", "unmatched_terms", "broadened")}
    if sort and sort.strip().lower() != "newest" and ids:
        sorted_ids = list(
            db.execute(
                select(Resource.id)
                .where(Resource.id.in_(ids))
                .order_by(*_order_by_for(sort))
            ).scalars()
        )
        ids = sorted_ids
    return len(ids), _load_in_order(db, ids[offset : offset + limit]), meta


# Relationships every card renders — loaded up front so a page of 60 cards is
# three queries, not 180.
_CARD_LOADS = (
    selectinload(Resource.tags),
    selectinload(Resource.udl_principles),
    selectinload(Resource.standards_rel),
)


def _allowed_ids(db: Session, stmt, filters: dict) -> set[int] | None:
    """Ids that pass the hard filters, or None when no filter is set (so an
    unfiltered search never materialises the whole id list)."""
    if all(v in (None, "") for v in filters.values()):
        return None
    return set(db.execute(stmt.with_only_columns(Resource.id).distinct()).scalars())


def _load_in_order(db: Session, ids: list[int]) -> list[Resource]:
    if not ids:
        return []
    rows = db.execute(
        select(Resource).where(Resource.id.in_(ids)).options(*_CARD_LOADS)
    ).scalars().unique()
    by_id = {r.id: r for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def get_resource(db: Session, resource_id: int) -> Resource | None:
    return db.get(Resource, resource_id)


def random_resource(
    db: Session,
    subject: str | None = None,
    tag: str | None = None,
    cost: str | None = None,
    audience: str | None = "students",
    granularity: str | None = "specific",
) -> Resource | None:
    """'Surprise me' must land on a real, classroom-ready lesson: never a PD
    course (audience=educators), a collection page, or a link that is dead."""
    stmt = _base_query(
        subject=subject, tag=tag, cost=cost, audience=audience, granularity=granularity
    )
    stmt = stmt.where(Resource.link_status != "dead")
    stmt = stmt.order_by(func.random()).limit(1)
    return db.execute(stmt).scalars().unique().first()


def get_resource_by_link(db: Session, link: str) -> Resource | None:
    return db.execute(
        select(Resource).where(Resource.link == canonical_link(link))
    ).scalar_one_or_none()


def create_resource(db: Session, data, source: str = "manual", commit: bool = True) -> Resource:
    resource = Resource(link=canonical_link(data.link), source=source)
    db.add(resource)  # in the session before _apply_fields flushes related rows
    _apply_fields(db, resource, data)
    db.flush()  # assigns the id the search index is keyed on
    search.index_resource(db, resource)
    if commit:
        db.commit()
        db.refresh(resource)
    return resource


def update_resource(db: Session, resource: Resource, data) -> Resource:
    updates = data.model_dump(
        exclude_unset=True, exclude={"tags", "udl_principles", "learning_outcomes"}
    )
    if "link" in updates and updates["link"]:
        updates["link"] = canonical_link(updates["link"])
    for field, value in updates.items():
        setattr(resource, field, value)
    if data.learning_outcomes is not None:
        resource.learning_outcomes = _outcomes_to_str(data.learning_outcomes)
    if data.tags is not None:
        resource.tags = _get_or_create_tags(db, data.tags)
    if data.udl_principles is not None:
        resource.udl_principles = _resolve_udl(db, data.udl_principles)
    if "standards" in updates:
        resource.standards_rel = _get_or_create_standards(db, resource.standards)
    _normalize_audience_fields(resource)
    db.flush()
    search.index_resource(db, resource)
    db.commit()
    db.refresh(resource)
    return resource


def delete_resource(db: Session, resource: Resource) -> None:
    search.remove_resource(db, resource.id)
    db.delete(resource)
    db.commit()


def mark_visited(db: Session, resource: Resource) -> Resource:
    resource.visited_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(resource)
    return resource


def upsert_resource(
    db: Session, data, source: str = "capture", commit: bool = True
) -> tuple[Resource, bool]:
    """Create, or update-in-place if `link` already exists. Returns
    (resource, created). Defaults to source='capture' — this is what the
    batch/import endpoint calls. Pass commit=False to batch many upserts
    into a single transaction (the seed loader does this)."""
    existing = get_resource_by_link(db, data.link)
    if existing is None:
        return create_resource(db, data, source=source, commit=commit), True
    _apply_fields(db, existing, data)
    db.flush()
    search.index_resource(db, existing)
    if commit:
        db.commit()
        db.refresh(existing)
    return existing, False


# --- Faceted counts -------------------------------------------------------

def _column_counts(db: Session, column) -> list[tuple[str, int]]:
    stmt = (
        select(column, func.count(Resource.id))
        .where(column.is_not(None))
        .group_by(column)
        .order_by(column)
    )
    return list(db.execute(stmt).all())


def list_subjects_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.subject)


def list_grade_bands_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.grade_band)


def list_resource_types_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.resource_type)


def list_audiences_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.audience)


def list_credit_types_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.credit_type)


def list_scopes_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.scope)


def list_publishers_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.publisher)


def list_sources_with_counts(db: Session) -> list[tuple[str, int]]:
    return _column_counts(db, Resource.source_site)


def list_tags_with_counts(db: Session) -> list[tuple[str, int]]:
    stmt = (
        select(Tag.name, func.count(resource_tags.c.resource_id))
        .join(resource_tags, resource_tags.c.tag_id == Tag.id)
        .group_by(Tag.name)
        .order_by(Tag.name)
    )
    return list(db.execute(stmt).all())


def list_standards_with_counts(db: Session) -> list[tuple[str, str, int]]:
    stmt = (
        select(
            Standard.code,
            Standard.framework,
            func.count(resource_standards.c.resource_id),
        )
        .join(resource_standards, resource_standards.c.standard_id == Standard.id)
        .group_by(Standard.code, Standard.framework)
        .order_by(Standard.framework, Standard.code)
    )
    return list(db.execute(stmt).all())


# --- UDL coverage -------------------------------------------------------

# Max ids per IN (...) list when coverage is counted from ranked search ids.
_IN_CHUNK = 500

def udl_coverage(
    db: Session,
    q: str | None = None,
    subject: str | None = None,
    grade_band: str | None = None,
    tag: str | None = None,
    audience: str | None = None,
    cost: str | None = None,
    scope: str | None = None,
    resource_type: str | None = None,
    granularity: str | None = None,
    standard: str | None = None,
    age: int | None = None,
    ids: str | None = None,
    duration_min: int | None = None,
    duration_max: int | None = None,
) -> dict:
    """For a theme search, how many matching resources hit each UDL principle
    and each resource type — so a teacher can see at a glance which of the
    three principles is thin and needs filling.

    Counts the same set the results list shows, ranked search included, so
    the strip can't claim a different number from the grid below it. Works
    on ids and two narrow columns rather than loading the matched rows, so it
    stays cheap however many resources match."""
    filters = dict(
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
    stmt = _base_query(**filters)
    ranked = search.rank(db, q, _allowed_ids(db, stmt, filters)) if q and q.strip() else None
    if ranked is None:
        # Unranked: the matched set stays in SQL as a subquery, never in Python.
        matched = stmt.with_only_columns(Resource.id).distinct().correlate(None)
        total = db.execute(select(func.count()).select_from(matched.subquery())).scalar_one()
        id_sets = [matched]
    else:
        ids = list(dict.fromkeys(ranked["ids"]))
        total = len(ids)
        # Ranked ids come back as a list; batch them so no IN (...) list grows past
        # SQLite's bound-parameter limit on a large library.
        id_sets = [ids[i : i + _IN_CHUNK] for i in range(0, len(ids), _IN_CHUNK)]

    per_principle = {name: 0 for name in UDL_PRINCIPLES}
    by_type: dict[str, int] = {}
    for id_set in id_sets:
        principle_rows = db.execute(
            select(UdlPrinciple.name, func.count(resource_udl.c.resource_id))
            .join(resource_udl, resource_udl.c.udl_principle_id == UdlPrinciple.id)
            .where(resource_udl.c.resource_id.in_(id_set))
            .group_by(UdlPrinciple.name)
        )
        for name, count in principle_rows:
            if name in per_principle:
                per_principle[name] += count

        type_rows = db.execute(
            select(Resource.resource_type, func.count(Resource.id))
            .where(
                Resource.id.in_(id_set),
                Resource.resource_type.is_not(None),
                Resource.resource_type != "",
            )
            .group_by(Resource.resource_type)
        )
        for rtype, count in type_rows:
            by_type[rtype] = by_type.get(rtype, 0) + count

    by_type = dict(sorted(by_type.items(), key=lambda kv: -kv[1]))

    return {
        "total": total,
        "engagement": per_principle["engagement"],
        "representation": per_principle["representation"],
        "action_expression": per_principle["action_expression"],
        "by_type": by_type,
    }


# --- Library-wide stats / gap map ------------------------------------------

def library_stats(db: Session) -> dict:
    """A library-wide view of coverage and blind spots — the librarian's
    map. The per-search UDL strip answers 'is *this theme* covered'; this
    answers 'where is the *library* thin' so capture passes target real
    gaps instead of guesses."""
    total = db.execute(select(func.count(Resource.id))).scalar_one()

    def _counts(rows):
        return [{"name": n, "count": c} for n, c in rows]

    by_subject = _counts(list_subjects_with_counts(db))
    by_cost = _counts(_column_counts(db, Resource.cost))
    by_scope = _counts(_column_counts(db, Resource.scope))
    by_link_status = _counts(_column_counts(db, Resource.link_status))

    def _grade_band_sort_key(item: dict) -> int:
        try:
            return GRADE_BANDS.index(item["name"])
        except ValueError:
            return len(GRADE_BANDS)

    by_grade_band = sorted(_counts(list_grade_bands_with_counts(db)), key=_grade_band_sort_key)

    # subject x UDL principle matrix
    matrix_stmt = (
        select(Resource.subject, UdlPrinciple.name, func.count(func.distinct(Resource.id)))
        .join(resource_udl, resource_udl.c.resource_id == Resource.id)
        .join(UdlPrinciple, UdlPrinciple.id == resource_udl.c.udl_principle_id)
        .group_by(Resource.subject, UdlPrinciple.name)
    )
    subject_udl: dict[str, dict[str, int]] = {
        s["name"]: {p: 0 for p in UDL_PRINCIPLES} for s in by_subject
    }
    for subject, principle, count in db.execute(matrix_stmt).all():
        subject_udl.setdefault(subject, {p: 0 for p in UDL_PRINCIPLES})[principle] = count

    # the thinnest subject x principle cells (the blind spots)
    thin = sorted(
        (
            {"subject": s, "principle": p, "count": subject_udl[s][p]}
            for s in subject_udl
            for p in UDL_PRINCIPLES
        ),
        key=lambda c: c["count"],
    )[:8]

    # subject x grade band matrix
    grade_matrix_stmt = (
        select(Resource.subject, Resource.grade_band, func.count(Resource.id))
        .where(
            Resource.subject.is_not(None),
            Resource.subject != "",
            Resource.grade_band.is_not(None),
            Resource.grade_band != "",
        )
        .group_by(Resource.subject, Resource.grade_band)
    )
    active_bands = list(GRADE_BANDS)
    for gb in by_grade_band:
        if gb["name"] not in active_bands:
            active_bands.append(gb["name"])

    subject_grade_band: dict[str, dict[str, int]] = {
        s["name"]: {g: 0 for g in active_bands} for s in by_subject
    }
    for subject, grade_band, count in db.execute(grade_matrix_stmt).all():
        if subject not in subject_grade_band:
            subject_grade_band[subject] = {g: 0 for g in active_bands}
        subject_grade_band[subject][grade_band] = count

    # Thinnest subject x grade band cells (the blind spots)
    thin_grade_bands = sorted(
        (
            {"subject": s, "grade_band": g, "count": subject_grade_band[s].get(g, 0)}
            for s in subject_grade_band
            for g in active_bands
        ),
        key=lambda c: c["count"],
    )[:8]

    return {
        "total": total,
        "by_subject": by_subject,
        "by_cost": by_cost,
        "by_scope": by_scope,
        "by_link_status": by_link_status,
        "by_grade_band": by_grade_band,
        "subject_udl": subject_udl,
        "subject_grade_band": subject_grade_band,
        "subject_by_grade_band": subject_grade_band,
        "thin_cells": thin,
        "thin_grade_band_cells": thin_grade_bands,
        "thinnest_grade_bands": thin_grade_bands,
    }
