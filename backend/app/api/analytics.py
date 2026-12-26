from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import DbSession
from app.cache import cached
from app.schemas.analytics import Overview
from app.schemas.trials import TrialFilters
from app.services.analytics import get_overview

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def overview(
    filters: Annotated[TrialFilters, Query()], db: DbSession, response: Response
) -> Overview:
    """Counts and enrollment trends for every trial that matches the filters.

    Cached in Redis until the next import. The `X-Cache` header says whether this was a hit.
    """
    value, hit = cached(
        "overview", filters.model_dump(mode="json"), Overview, lambda: get_overview(db, filters)
    )
    response.headers["X-Cache"] = "HIT" if hit else "MISS"
    return value
