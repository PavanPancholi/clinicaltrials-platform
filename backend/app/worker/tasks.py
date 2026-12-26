"""Celery tasks: thin wrappers that open resources and call a service."""

import uuid

from app.ctgov.client import CtGovClient
from app.db import SessionLocal
from app.services import imports
from app.worker.celery_app import celery_app


@celery_app.task(name="ctip.run_import")
def run_import_task(job_id: str) -> None:
    with SessionLocal() as db, CtGovClient() as client:
        imports.run_import(db, uuid.UUID(job_id), client)


@celery_app.task(name="ctip.refresh_saved_trials")
def refresh_saved_trials_task() -> None:
    with SessionLocal() as db, CtGovClient() as client:
        imports.refresh_saved_trials(db, client)
