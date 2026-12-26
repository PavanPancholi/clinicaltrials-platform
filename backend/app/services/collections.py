"""Saved trials, organized into collections that belong to one user."""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.errors import ConflictError, NotFoundError
from app.models import Collection, CollectionItem, Trial, User
from app.schemas.collections import (
    CollectionCreate,
    CollectionSummary,
    CollectionUpdate,
    ItemCreate,
)


def list_collections(db: Session, user: User) -> list[CollectionSummary]:
    rows = db.scalars(
        select(Collection)
        .where(Collection.owner_id == user.id)
        .options(
            selectinload(Collection.items)
            .load_only(CollectionItem.nct_id)
            .lazyload(CollectionItem.trial)
        )
        .order_by(Collection.name)
    )
    return [
        CollectionSummary(
            id=c.id,
            name=c.name,
            description=c.description,
            created_at=c.created_at,
            trial_ids=[i.nct_id for i in c.items],
        )
        for c in rows
    ]


def get_collection(db: Session, user: User, collection_id: uuid.UUID) -> Collection:
    """Someone else's collection gives the same 404 as a missing one, so IDs cannot be probed."""
    collection = db.scalar(
        select(Collection)
        .where(Collection.id == collection_id, Collection.owner_id == user.id)
        .options(selectinload(Collection.items))
    )
    if collection is None:
        raise NotFoundError("There is no such collection.")
    return collection


def create_collection(db: Session, user: User, data: CollectionCreate) -> Collection:
    collection = Collection(owner_id=user.id, name=data.name, description=data.description)
    db.add(collection)
    _commit_unique_name(db, data.name)
    return collection


def update_collection(
    db: Session, user: User, collection_id: uuid.UUID, data: CollectionUpdate
) -> Collection:
    collection = get_collection(db, user, collection_id)
    name = data.name or collection.name
    collection.name = name
    if data.description is not None:
        collection.description = data.description
    _commit_unique_name(db, name)
    return collection


def delete_collection(db: Session, user: User, collection_id: uuid.UUID) -> None:
    db.delete(get_collection(db, user, collection_id))
    db.commit()


def add_item(db: Session, user: User, collection_id: uuid.UUID, data: ItemCreate) -> None:
    collection = get_collection(db, user, collection_id)
    if db.get(Trial, data.nct_id) is None:
        raise NotFoundError(f"{data.nct_id} is not in the database.")
    # Saving a trial twice is not an error; the first save and its note stay.
    db.execute(
        insert(CollectionItem)
        .values(collection_id=collection.id, nct_id=data.nct_id, note=data.note)
        .on_conflict_do_nothing()
    )
    db.commit()


def update_note(
    db: Session, user: User, collection_id: uuid.UUID, nct_id: str, note: str
) -> CollectionItem:
    item = _get_item(db, user, collection_id, nct_id)
    item.note = note
    db.commit()
    return item


def remove_item(db: Session, user: User, collection_id: uuid.UUID, nct_id: str) -> None:
    db.delete(_get_item(db, user, collection_id, nct_id))
    db.commit()


def _get_item(db: Session, user: User, collection_id: uuid.UUID, nct_id: str) -> CollectionItem:
    get_collection(db, user, collection_id)
    item = db.get(CollectionItem, (collection_id, nct_id))
    if item is None:
        raise NotFoundError(f"{nct_id} is not in this collection.")
    return item


def _commit_unique_name(db: Session, name: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"You already have a collection named “{name}”.") from exc
