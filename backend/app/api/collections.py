import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Path, Response

from app.api.deps import CurrentUser, DbSession
from app.api.trials import pdf_response
from app.schemas.collections import (
    CollectionCreate,
    CollectionDetail,
    CollectionSummary,
    CollectionUpdate,
    ItemCreate,
    ItemOut,
    ItemUpdate,
)
from app.schemas.trials import NctId
from app.services import collections, reports

router = APIRouter(prefix="/collections", tags=["collections"])
TrialId = Annotated[NctId, Path()]


@router.get("")
def list_all(user: CurrentUser, db: DbSession) -> list[CollectionSummary]:
    return collections.list_collections(db, user)


@router.post("", status_code=201)
def create(data: CollectionCreate, user: CurrentUser, db: DbSession) -> CollectionDetail:
    return CollectionDetail.model_validate(collections.create_collection(db, user, data))


@router.get("/{collection_id}")
def get(collection_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CollectionDetail:
    return CollectionDetail.model_validate(collections.get_collection(db, user, collection_id))


@router.patch("/{collection_id}")
def update(
    collection_id: uuid.UUID, data: CollectionUpdate, user: CurrentUser, db: DbSession
) -> CollectionDetail:
    return CollectionDetail.model_validate(
        collections.update_collection(db, user, collection_id, data)
    )


@router.delete("/{collection_id}", status_code=204)
def delete(collection_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    collections.delete_collection(db, user, collection_id)


@router.post("/{collection_id}/trials", status_code=204)
def add_trial(collection_id: uuid.UUID, data: ItemCreate, user: CurrentUser, db: DbSession) -> None:
    collections.add_item(db, user, collection_id, data)


@router.patch("/{collection_id}/trials/{nct_id}")
def update_note(
    collection_id: uuid.UUID, nct_id: TrialId, data: ItemUpdate, user: CurrentUser, db: DbSession
) -> ItemOut:
    return ItemOut.model_validate(
        collections.update_note(db, user, collection_id, nct_id, data.note)
    )


@router.delete("/{collection_id}/trials/{nct_id}", status_code=204)
def remove_trial(
    collection_id: uuid.UUID, nct_id: TrialId, user: CurrentUser, db: DbSession
) -> None:
    collections.remove_item(db, user, collection_id, nct_id)


@router.get("/{collection_id}/report", response_class=Response)
def report(collection_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    """The collection and its notes as a PDF."""
    collection = collections.get_collection(db, user, collection_id)
    # Headers are ASCII-only, and a quote in the name would break this one.
    slug = re.sub(r"[^a-z0-9]+", "-", collection.name.lower()).strip("-") or "collection"
    return pdf_response(reports.collection_report(collection), f"{slug}.pdf")
