from collections.abc import Iterator
from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbSession
from app.config import get_settings
from app.errors import ServiceUnavailableError
from app.rate_limit import spend_daily_quota
from app.schemas.questions import Answer, QuestionRequest, QuestionStatus
from app.services.questions import answer_question

router = APIRouter(prefix="/questions", tags=["questions"])


def get_claude_client() -> Iterator[anthropic.Anthropic]:
    settings = get_settings()
    if not settings.questions_enabled:
        raise ServiceUnavailableError("Questions are switched off on this site.")
    key = settings.anthropic_api_key.get_secret_value()
    # Two calls of two attempts each stay under the 90 seconds that nginx waits.
    with anthropic.Anthropic(api_key=key, timeout=20, max_retries=1) as client:
        yield client


@router.get("/status")
def status() -> QuestionStatus:
    """Whether this site has questions switched on."""
    return QuestionStatus(enabled=get_settings().questions_enabled)


@router.post("")
def ask(
    data: QuestionRequest,
    user: CurrentUser,
    db: DbSession,
    client: Annotated[anthropic.Anthropic, Depends(get_claude_client)],
) -> Answer:
    """Answer a plain-English question from the stored trials, with a quote for each source.

    Needs a login and has daily limits, because every question costs the site owner money.
    """
    settings = get_settings()
    spend_daily_quota("questions-user", str(user.id), settings.questions_per_user_per_day)
    spend_daily_quota("questions-site", "all", settings.questions_per_day)
    return answer_question(db, data.question, client)
