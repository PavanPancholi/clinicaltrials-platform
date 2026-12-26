"""Searching, fetching, comparing and storing trials."""

import logging
from typing import Any

from sqlalchemy import ColumnElement, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ctgov.client import CtGovClient
from app.ctgov.parser import InvalidStudyError, parse_study
from app.errors import NotFoundError
from app.models import Trial
from app.schemas.trials import (
    Comparison,
    Facets,
    TrialDetail,
    TrialFilters,
    TrialSearch,
    TrialSummary,
)

logger = logging.getLogger(__name__)

# Compared field by field on the comparison page. Titles and IDs always differ, so are left out.
COMPARED_FIELDS = (
    "overall_status",
    "study_type",
    "phases",
    "allocation",
    "intervention_model",
    "masking",
    "primary_purpose",
    "sponsor_name",
    "sponsor_class",
    "conditions",
    "interventions",
    "primary_outcomes",
    "enrollment_count",
    "enrollment_type",
    "start_date",
    "primary_completion_date",
    "completion_date",
    "sex",
    "minimum_age",
    "maximum_age",
    "healthy_volunteers",
    "countries",
    "location_count",
    "has_results",
)


def build_conditions(filters: TrialFilters) -> list[ColumnElement[bool]]:
    """Translate filters into WHERE clauses. Used by both search and analytics."""
    clauses: list[ColumnElement[bool]] = []
    if filters.q:
        clauses.append(Trial.search_vector.op("@@")(_ts_query(filters.q)))
    if filters.status:
        clauses.append(Trial.overall_status.in_(filters.status))
    if filters.phase:
        clauses.append(Trial.phases.overlap(filters.phase))
    if filters.study_type:
        clauses.append(Trial.study_type == filters.study_type)
    if filters.sponsor_class:
        clauses.append(Trial.sponsor_class.in_(filters.sponsor_class))
    if filters.country:
        clauses.append(Trial.countries.contains([filters.country]))
    if filters.start_from:
        clauses.append(Trial.start_date >= filters.start_from)
    if filters.start_to:
        clauses.append(Trial.start_date <= filters.start_to)
    if filters.min_enrollment is not None:
        clauses.append(Trial.enrollment_count >= filters.min_enrollment)
    if filters.has_results is not None:
        clauses.append(Trial.has_results.is_(filters.has_results))
    return clauses


def _ts_query(q: str) -> ColumnElement[Any]:
    # websearch_to_tsquery accepts whatever a person types and never raises a syntax error.
    return func.websearch_to_tsquery(text("'english'"), q)


def search_trials(db: Session, params: TrialSearch) -> tuple[list[TrialSummary], int]:
    clauses = build_conditions(params)
    total = db.scalar(select(func.count()).select_from(Trial).where(*clauses)) or 0

    query = select(Trial).where(*clauses)
    newest_first = Trial.last_update_posted.desc().nulls_last()
    if params.sort == "relevance" and params.q:
        query = query.order_by(
            func.ts_rank_cd(Trial.search_vector, _ts_query(params.q)).desc(), newest_first
        )
    elif params.sort == "start_date":
        query = query.order_by(Trial.start_date.desc().nulls_last())
    elif params.sort == "enrollment":
        query = query.order_by(Trial.enrollment_count.desc().nulls_last())
    else:
        query = query.order_by(newest_first)
    # The ID breaks ties, so a trial never appears on two pages.
    query = query.order_by(Trial.nct_id)

    rows = db.scalars(query.limit(params.page_size).offset((params.page - 1) * params.page_size))
    return [TrialSummary.model_validate(row) for row in rows], total


def get_or_fetch_trial(db: Session, nct_id: str, client: CtGovClient) -> Trial:
    """Return a stored trial, or fetch it from ClinicalTrials.gov and store it."""
    if trial := db.get(Trial, nct_id):
        return trial
    # End the read transaction, so no database connection is held during the network call.
    db.rollback()
    study = client.get_study(nct_id)
    if study is None:
        raise NotFoundError(f"There is no trial with the ID {nct_id}.")
    upsert_studies(db, [study])
    db.commit()
    trial = db.get(Trial, nct_id)
    if trial is None:
        raise NotFoundError(f"There is no usable record for {nct_id}.")
    return trial


def get_trials(db: Session, nct_ids: list[str]) -> list[Trial]:
    """Return trials in the order requested, or fail naming the ones that are missing."""
    found = {t.nct_id: t for t in db.scalars(select(Trial).where(Trial.nct_id.in_(nct_ids)))}
    if missing := [i for i in nct_ids if i not in found]:
        raise NotFoundError(f"Not in the database: {', '.join(missing)}.")
    return [found[i] for i in nct_ids]


def compare_trials(trials: list[Trial]) -> Comparison:
    def shared(field: str) -> list[str]:
        first, *rest = [getattr(t, field) for t in trials]
        others = [{v.casefold() for v in values} for values in rest]
        return [v for v in first if all(v.casefold() in other for other in others)]

    return Comparison(
        trials=[TrialDetail.model_validate(t) for t in trials],
        differing_fields=[
            f
            for f in COMPARED_FIELDS
            if any(getattr(t, f) != getattr(trials[0], f) for t in trials)
        ],
        shared_conditions=shared("conditions"),
        shared_countries=shared("countries"),
    )


def get_facets(db: Session) -> Facets:
    countries = db.scalars(select(func.unnest(Trial.countries).label("c")).distinct().order_by("c"))
    total, last_synced = db.execute(select(func.count(), func.max(Trial.synced_at))).one()
    return Facets(countries=list(countries), total_trials=total, last_synced_at=last_synced)


def upsert_studies(db: Session, studies: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert or update studies in one statement. Returns ``(stored, skipped)``; does not commit.

    Running it twice with the same input leaves the same rows, so a retried import is harmless.
    """
    rows: dict[str, dict[str, Any]] = {}
    skipped = 0
    for study in studies:
        try:
            row = parse_study(study)
        except InvalidStudyError as exc:
            logger.warning("skipping study", extra={"reason": str(exc)})
            skipped += 1
        else:
            # ON CONFLICT cannot touch one row twice in a statement, so keep one row per ID.
            rows[row["nct_id"]] = row
    if rows:
        statement = insert(Trial).values(list(rows.values()))
        updates = {c: statement.excluded[c] for c in next(iter(rows.values())) if c != "nct_id"}
        db.execute(
            statement.on_conflict_do_update(
                index_elements=[Trial.nct_id], set_={**updates, "synced_at": func.now()}
            )
        )
    return len(rows), skipped
