import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.common import ApiModel
from app.schemas.trials import NctId, TrialSummary

CollectionName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class CollectionCreate(BaseModel):
    name: CollectionName
    description: Description = ""


class CollectionUpdate(BaseModel):
    name: CollectionName | None = None
    description: Description | None = None


class ItemCreate(BaseModel):
    nct_id: NctId
    note: Note = ""


class ItemUpdate(BaseModel):
    note: Note


class ItemOut(ApiModel):
    trial: TrialSummary
    note: str
    added_at: datetime


class CollectionSummary(ApiModel):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime
    trial_ids: list[str]


class CollectionDetail(ApiModel):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime
    items: list[ItemOut]
