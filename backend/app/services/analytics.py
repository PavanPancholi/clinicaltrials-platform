"""Dashboard aggregates. All counting happens in PostgreSQL; no trial rows are loaded."""

from typing import Any

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.models import Trial
from app.schemas.analytics import Count, Overview, PhaseEnrollment, YearTrend
from app.schemas.trials import TrialFilters
from app.services.trials import build_conditions

TOP_N = 10
PHASE_ORDER = ["EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA"]


def get_overview(db: Session, filters: TrialFilters) -> Overview:
    where = build_conditions(filters)
    # Enrollment is heavily skewed: a few registries enroll millions. The median says what a typical
    # trial looks like; the mean would not.
    median = func.percentile_cont(0.5).within_group(Trial.enrollment_count)

    totals = db.execute(
        select(
            func.count().label("total"),
            func.count().filter(Trial.overall_status == "RECRUITING").label("recruiting"),
            func.count().filter(Trial.has_results).label("with_results"),
            func.coalesce(func.sum(Trial.enrollment_count), 0).label("enrollment"),
            median.label("median"),
        ).where(*where)
    ).one()

    def counts(column: Any, limit: int | None = None) -> list[Count]:
        query = (
            select(column.label("label"), func.count().label("n"))
            .where(*where, column.is_not(None))
            .group_by(column)
            .order_by(func.count().desc(), column)
            .limit(limit)
        )
        return [Count(label=label, count=n) for label, n in db.execute(query)]

    def array_counts(column: Any, normalize: bool = False) -> list[Count]:
        """Count array elements. A trial with three countries counts once for each of them."""
        values = select(func.unnest(column).label("value")).where(*where).subquery()
        # "Breast cancer" and "Breast Cancer" are one condition; show its most common spelling.
        key = func.lower(values.c.value) if normalize else values.c.value
        label = func.mode().within_group(values.c.value)
        query = (
            select(label, func.count())
            .group_by(key)
            .order_by(func.count().desc(), key)
            .limit(TOP_N)
        )
        return [Count(label=value, count=n) for value, n in db.execute(query)]

    # A phase 2/3 trial has both phases and counts in both groups.
    phase_rows = (
        select(func.unnest(Trial.phases).label("phase"), Trial.enrollment_count)
        .where(*where)
        .subquery()
    )
    by_phase = {
        phase: PhaseEnrollment(phase=phase, trials=n, median_enrollment=middle)
        for phase, n, middle in db.execute(
            select(
                phase_rows.c.phase,
                func.count(),
                func.percentile_cont(0.5).within_group(phase_rows.c.enrollment_count),
            ).group_by(phase_rows.c.phase)
        )
    }

    year = cast(func.extract("year", Trial.start_date), Integer)

    def enrollment_of(kind: str) -> Any:
        total = func.sum(Trial.enrollment_count).filter(Trial.enrollment_type == kind)
        return func.coalesce(total, 0)

    trend = db.execute(
        select(year, func.count(), enrollment_of("ACTUAL"), enrollment_of("ESTIMATED"), median)
        .where(*where, Trial.start_date.is_not(None))
        .group_by(year)
        .order_by(year)
    )

    return Overview(
        total_trials=totals.total,
        recruiting_trials=totals.recruiting,
        trials_with_results=totals.with_results,
        total_enrollment=totals.enrollment,
        median_enrollment=totals.median,
        by_status=counts(Trial.overall_status),
        by_phase=[by_phase[p] for p in PHASE_ORDER if p in by_phase],
        by_sponsor_class=counts(Trial.sponsor_class),
        enrollment_by_year=[
            YearTrend(
                year=y,
                trials=n,
                actual_enrollment=actual,
                estimated_enrollment=estimated,
                median_enrollment=middle,
            )
            for y, n, actual, estimated, middle in trend
        ],
        top_conditions=array_counts(Trial.conditions, normalize=True),
        top_sponsors=counts(Trial.sponsor_name, TOP_N),
        top_countries=array_counts(Trial.countries),
    )
