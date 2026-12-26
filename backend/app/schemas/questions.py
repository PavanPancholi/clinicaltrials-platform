from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.trials import TrialFilters


class QuestionRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


class QuestionStatus(BaseModel):
    enabled: bool


class Source(BaseModel):
    """What supports a passage: a quote from one trial, or from our own counts (no ``nct_id``)."""

    nct_id: str | None
    quote: str


class Passage(BaseModel):
    text: str
    sources: list[Source]


class Answer(BaseModel):
    passages: list[Passage]
    filters: TrialFilters
    total_matches: int
    trials_read: list[str]
