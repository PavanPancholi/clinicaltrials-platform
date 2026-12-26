import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from kombu.exceptions import OperationalError
from sqlalchemy import select

from app.api.deps import DbSession, Researcher
from app.errors import AppError, NotFoundError
from app.models import ImportJob, ImportStatus
from app.schemas.imports import ImportCreate, ImportOut
from app.services.imports import create_import
from app.worker.tasks import run_import_task

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/imports", tags=["imports"])


class QueueUnavailableError(AppError):
    status_code = 503
    code = "queue_unavailable"


@router.post("", status_code=202)
def start(data: ImportCreate, user: Researcher, db: DbSession) -> ImportOut:
    """Queue a background import from ClinicalTrials.gov. Poll `GET /imports/{id}` for progress."""
    job = create_import(db, user, data)
    try:
        run_import_task.delay(str(job.id))
    except OperationalError as exc:
        logger.exception("could not queue import")
        job.status = ImportStatus.FAILED.value
        job.error = "The background queue was unavailable."
        job.finished_at = datetime.now(UTC)
        db.commit()
        raise QueueUnavailableError("Imports are unavailable right now. Try again soon.") from exc
    return ImportOut.model_validate(job)


@router.get("")
def list_recent(_: Researcher, db: DbSession) -> list[ImportOut]:
    """The 20 most recent imports, by anyone."""
    jobs = db.scalars(select(ImportJob).order_by(ImportJob.created_at.desc()).limit(20))
    return [ImportOut.model_validate(j) for j in jobs]


@router.get("/{job_id}")
def get(job_id: uuid.UUID, _: Researcher, db: DbSession) -> ImportOut:
    job = db.get(ImportJob, job_id)
    if job is None:
        raise NotFoundError("There is no such import.")
    return ImportOut.model_validate(job)
