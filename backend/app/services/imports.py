"""Importing studies from ClinicalTrials.gov, page by page."""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cache import invalidate_trials
from app.ctgov.client import CtGovClient
from app.errors import AppError
from app.models import CollectionItem, ImportJob, ImportStatus, User
from app.schemas.imports import ImportCreate
from app.services.trials import upsert_studies

logger = logging.getLogger(__name__)
_REFRESH_BATCH = 100


def create_import(db: Session, user: User | None, data: ImportCreate) -> ImportJob:
    job = ImportJob(
        requested_by=user.id if user else None,
        condition=data.condition or None,
        term=data.term or None,
        max_studies=data.max_studies,
    )
    db.add(job)
    db.commit()
    return job


def run_import(db: Session, job_id: uuid.UUID, client: CtGovClient) -> ImportJob | None:
    """Run one import and record its progress and outcome on the job row.

    Each page is committed with the progress counter, so the UI can show progress and a crash loses
    at most one page of work.
    """
    job = db.get(ImportJob, job_id)
    # Celery can deliver a task twice. A finished job must not run again; one left in "running" by a
    # crashed worker starts over, which is safe because upserts are idempotent.
    if job is None or job.status in (ImportStatus.SUCCEEDED, ImportStatus.FAILED):
        return job

    job.status = ImportStatus.RUNNING.value
    job.started_at = datetime.now(UTC)
    job.processed = job.skipped = 0
    db.commit()
    logger.info("import started", extra={"job_id": job.id})

    try:
        pages = client.iter_pages(
            condition=job.condition, term=job.term, max_studies=job.max_studies
        )
        for page in pages:
            _, skipped = upsert_studies(db, page.studies)
            job.total_available = page.total if page.total is not None else job.total_available
            job.processed += len(page.studies)
            job.skipped += skipped
            db.commit()
        job.status = ImportStatus.SUCCEEDED.value
    except Exception as exc:
        db.rollback()
        logger.exception("import failed", extra={"job_id": job_id})
        job.status = ImportStatus.FAILED.value
        # Only messages written for people reach the UI; anything else stays in the logs.
        job.error = exc.message if isinstance(exc, AppError) else "The import failed unexpectedly."
    job.finished_at = datetime.now(UTC)
    db.commit()
    invalidate_trials()
    logger.info(
        "import finished",
        extra={"job_id": job.id, "status": job.status, "processed": job.processed},
    )
    return job


def refresh_saved_trials(db: Session, client: CtGovClient) -> int:
    """Re-fetch every trial that someone has saved, so collections show current statuses."""
    nct_ids = list(db.scalars(select(CollectionItem.nct_id).distinct()))
    refreshed = 0
    for start in range(0, len(nct_ids), _REFRESH_BATCH):
        batch = nct_ids[start : start + _REFRESH_BATCH]
        for page in client.iter_pages(nct_ids=batch, max_studies=len(batch)):
            stored, _ = upsert_studies(db, page.studies)
            refreshed += stored
            db.commit()
    if refreshed:
        invalidate_trials()
    return refreshed
