from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from kombu.exceptions import OperationalError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Collection, CollectionItem, ImportJob, Role, Trial, User
from app.schemas.imports import ImportCreate
from app.services.imports import create_import, refresh_saved_trials, run_import
from app.worker.tasks import run_import_task
from tests.factories import make_study

IMPORTS = "/api/v1/imports"
Login = Callable[..., dict[str, str]]


def new_job(db: Session, max_studies: int = 100) -> ImportJob:
    return create_import(db, None, ImportCreate(condition="asthma", max_studies=max_studies))


def test_import_stores_trials_and_records_progress(
    db: Session, fake_ctgov: Callable[..., Any]
) -> None:
    pages = {
        None: {
            "studies": [make_study("NCT00000001"), make_study("not-an-id")],
            "totalCount": 3,
            "nextPageToken": "b",
        },
        "b": {"studies": [make_study("NCT00000002")]},
    }
    client = fake_ctgov(lambda r: httpx.Response(200, json=pages[r.url.params.get("pageToken")]))
    job = run_import(db, new_job(db).id, client)

    assert job is not None
    assert (job.status, job.processed, job.skipped, job.total_available) == ("succeeded", 3, 1, 3)
    assert db.scalar(select(func.count()).select_from(Trial)) == 2


def test_a_failure_keeps_earlier_pages(db: Session, fake_ctgov: Callable[..., Any]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "pageToken" in request.url.params:
            return httpx.Response(500)
        return httpx.Response(200, json={"studies": [make_study()], "nextPageToken": "b"})

    job = run_import(db, new_job(db).id, fake_ctgov(handler))
    assert job is not None
    assert (job.status, job.processed) == ("failed", 1)
    assert "not responding" in (job.error or "")
    assert db.get(Trial, "NCT00000001") is not None


def test_a_finished_job_does_not_run_again(db: Session, fake_ctgov: Callable[..., Any]) -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"studies": []})

    job = new_job(db)
    for _ in range(2):
        run_import(db, job.id, fake_ctgov(handler))
    assert calls == 1


def test_api_queues_a_job(api: TestClient, login: Login, monkeypatch: pytest.MonkeyPatch) -> None:
    queued: list[str] = []
    monkeypatch.setattr(run_import_task, "delay", queued.append)
    headers = login(Role.RESEARCHER)
    response = api.post(IMPORTS, json={"condition": "asthma"}, headers=headers)
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert queued == [response.json()["id"]]
    assert api.get(f"{IMPORTS}/{queued[0]}", headers=headers).status_code == 200


def test_api_reports_a_dead_queue(
    api: TestClient, login: Login, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_: str) -> None:
        raise OperationalError("connection refused")

    monkeypatch.setattr(run_import_task, "delay", fail)
    headers = login(Role.RESEARCHER)
    assert api.post(IMPORTS, json={"term": "x"}, headers=headers).status_code == 503
    assert api.get(IMPORTS, headers=headers).json()[0]["status"] == "failed"


def test_import_needs_a_query_and_a_sane_size(api: TestClient, login: Login) -> None:
    headers = login(Role.RESEARCHER)
    for body in ({}, {"condition": "  "}, {"condition": "x", "max_studies": 10**6}):
        assert api.post(IMPORTS, json=body, headers=headers).status_code == 422


def test_nightly_refresh_updates_only_saved_trials(
    db: Session, login: Login, add_trials: Callable[..., None], fake_ctgov: Callable[..., Any]
) -> None:
    add_trials(make_study("NCT00000001", status="RECRUITING"), make_study("NCT00000002"))
    login()
    owner = db.scalars(select(User)).one()
    item = CollectionItem(nct_id="NCT00000001")
    db.add(Collection(owner_id=owner.id, name="Saved", items=[item]))
    db.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["filter.ids"] == "NCT00000001"
        return httpx.Response(200, json={"studies": [make_study(status="TERMINATED")]})

    assert refresh_saved_trials(db, fake_ctgov(handler)) == 1
    db.expire_all()
    trial = db.get(Trial, "NCT00000001")
    assert trial is not None and trial.overall_status == "TERMINATED"
