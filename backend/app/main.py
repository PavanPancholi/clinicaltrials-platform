"""The FastAPI application."""

import logging

from fastapi import APIRouter, Depends, FastAPI, Response
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import admin, analytics, auth, collections, imports, questions, trials
from app.api.deps import DbSession, limit_requests
from app.config import get_settings
from app.errors import register_error_handlers
from app.logging import RequestContextMiddleware, configure_logging
from app.redis import get_redis
from app.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)

health = APIRouter(prefix="/health", tags=["health"])


@health.get("/live")
def live() -> dict[str, str]:
    """The process is up."""
    return {"status": "ok"}


@health.get("/ready")
def ready(db: DbSession, response: Response) -> dict[str, str]:
    """Whether the API can serve requests. Needs PostgreSQL; Redis only degrades it."""
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        logger.exception("database is not reachable")
        database = "unavailable"
        response.status_code = 503
    try:
        get_redis().ping()
        redis = "ok"
    except RedisError:
        redis = "unavailable"
    return {"database": database, "redis": redis}


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    app = FastAPI(
        title="ClinicalTrials Intelligence Platform API",
        version="1.0.0",
        description=(
            "Search, compare and analyze clinical trials from ClinicalTrials.gov. "
            "For research and education only; not medical advice."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    api = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(limit_requests)],
        responses={"4XX": {"model": ErrorResponse, "description": "Any client error"}},
    )
    for module in (auth, trials, analytics, collections, questions, imports, admin):
        api.include_router(module.router)
    app.include_router(api)
    app.include_router(health)
    register_error_handlers(app)
    app.add_middleware(RequestContextMiddleware)
    return app


app = create_app()
