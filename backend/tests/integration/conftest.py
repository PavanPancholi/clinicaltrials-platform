"""Integration tests run against real PostgreSQL and Redis; only ClinicalTrials.gov is faked."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.api.deps import get_ctgov_client
from app.cache import invalidate_trials
from app.ctgov.client import CtGovClient
from app.db import SessionLocal, engine
from app.main import app
from app.models import Role
from app.redis import get_redis
from app.schemas.auth import RegisterRequest
from app.security import create_access_token
from app.services.auth import register
from app.services.trials import upsert_studies
from tests.factories import make_study

Handler = Callable[[httpx.Request], httpx.Response]
PASSWORD = "correct horse battery"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    """Build the schema with the real migrations, so those are tested as well."""
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(Path(__file__).parents[2] / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_state(schema: None) -> Iterator[None]:
    get_redis().flushdb()
    yield
    app.dependency_overrides.clear()
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, trials, import_jobs CASCADE"))


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def api() -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


@pytest.fixture
def login(db: Session) -> Callable[..., dict[str, str]]:
    """Create a user with a role and return the headers that authenticate them."""

    def _login(role: Role = Role.VIEWER, email: str | None = None) -> dict[str, str]:
        data = RegisterRequest(
            email=email or f"{role.value}@example.com", full_name="Test User", password=PASSWORD
        )
        return {"Authorization": f"Bearer {create_access_token(register(db, data, role).id)}"}

    return _login


@pytest.fixture
def add_trials(db: Session) -> Callable[..., None]:
    def _add(*studies: dict[str, Any]) -> None:
        upsert_studies(db, list(studies))
        db.commit()
        invalidate_trials()

    return _add


@pytest.fixture
def three_trials(add_trials: Callable[..., None]) -> None:
    add_trials(
        make_study("NCT00000001"),
        make_study(
            "NCT00000002",
            title="Pembrolizumab for Advanced Breast Cancer",
            summary="An immunotherapy study. Patients with diabetes are excluded.",
            status="RECRUITING",
            phases=["PHASE1", "PHASE2"],
            conditions=["Breast Cancer"],
            interventions=[{"type": "BIOLOGICAL", "name": "Pembrolizumab"}],
            countries=["France", "United States"],
            sponsor="Example Pharma",
            sponsor_class="INDUSTRY",
            enrollment=1000,
            enrollment_type="ESTIMATED",
            start="2024-05",
            updated="2025-02-01",
        ),
        make_study(
            "NCT00000003",
            title="Exercise After Breast Surgery",
            summary="A walking program.",
            phases=["NA"],
            conditions=["breast cancer", "Fatigue"],
            interventions=[{"type": "BEHAVIORAL", "name": "Walking"}],
            countries=["Canada"],
            enrollment=40,
            start="2020-09-01",
            updated="2021-01-01",
            has_results=True,
        ),
    )


@pytest.fixture
def fake_ctgov() -> Callable[[Handler], CtGovClient]:
    """Answer ClinicalTrials.gov requests with a function, for the API and for direct use."""

    def _fake(handler: Handler) -> CtGovClient:
        def build() -> CtGovClient:
            return CtGovClient(
                transport=httpx.MockTransport(handler), max_attempts=2, sleep=lambda _: None
            )

        app.dependency_overrides[get_ctgov_client] = build
        return build()

    return _fake
