import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.config import get_settings
from app.models import ImportStatus
from app.schemas.common import ApiModel
from app.schemas.trials import Text


class ImportCreate(BaseModel):
    condition: Text | None = Field(None, examples=["type 2 diabetes"])
    term: Text | None = Field(None, examples=["semaglutide"])
    max_studies: int = Field(500, ge=1, le=get_settings().max_import_size)

    @model_validator(mode="after")
    def _need_a_query(self) -> "ImportCreate":
        if not self.condition and not self.term:
            raise ValueError("Enter a condition or a search term to import")
        return self


class ImportOut(ApiModel):
    id: uuid.UUID
    condition: str | None
    term: str | None
    max_studies: int
    status: ImportStatus
    total_available: int | None
    processed: int
    skipped: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
