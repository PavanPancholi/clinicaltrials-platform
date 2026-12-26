"""SQLAlchemy models. The matching DDL lives in ``alembic/versions``."""

import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Role(enum.StrEnum):
    """Roles are ordered: each one can do everything the previous one can."""

    VIEWER = "viewer"
    RESEARCHER = "researcher"
    ADMIN = "admin"

    @property
    def rank(self) -> int:
        return list(Role).index(self)


class ImportStatus(enum.StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'researcher', 'admin')", name="ck_users_role"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    # Stored lower-cased, so the unique constraint is case-insensitive in practice.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=Role.VIEWER.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created_at()


class RefreshToken(Base):
    """One row per issued refresh token. Only the SHA-256 of the token is stored."""

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Every token descended from one login shares a family, so theft can revoke all of them.
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()


class Trial(Base):
    """A study, flattened from the ClinicalTrials.gov v2 JSON document."""

    __tablename__ = "trials"
    __table_args__ = (
        Index("ix_trials_search_vector", "search_vector", postgresql_using="gin"),
        Index("ix_trials_phases", "phases", postgresql_using="gin"),
        Index("ix_trials_countries", "countries", postgresql_using="gin"),
        Index("ix_trials_status", "overall_status"),
        Index("ix_trials_start_date", "start_date"),
        Index("ix_trials_last_update", text("last_update_posted DESC NULLS LAST"), "nct_id"),
        Index("ix_trials_enrollment", text("enrollment_count DESC NULLS LAST"), "nct_id"),
    )

    nct_id: Mapped[str] = mapped_column(String(11), primary_key=True)
    brief_title: Mapped[str] = mapped_column(Text)
    official_title: Mapped[str | None] = mapped_column(Text)
    acronym: Mapped[str | None] = mapped_column(Text)
    brief_summary: Mapped[str | None] = mapped_column(Text)

    overall_status: Mapped[str] = mapped_column(String(40))
    study_type: Mapped[str | None] = mapped_column(String(40))
    phases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    allocation: Mapped[str | None] = mapped_column(String(40))
    intervention_model: Mapped[str | None] = mapped_column(String(40))
    masking: Mapped[str | None] = mapped_column(String(40))
    primary_purpose: Mapped[str | None] = mapped_column(String(40))

    sponsor_name: Mapped[str | None] = mapped_column(Text)
    sponsor_class: Mapped[str | None] = mapped_column(String(40))

    conditions: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    countries: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    location_count: Mapped[int] = mapped_column(Integer, default=0)
    interventions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    primary_outcomes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)

    eligibility_criteria: Mapped[str | None] = mapped_column(Text)
    sex: Mapped[str | None] = mapped_column(String(20))
    minimum_age: Mapped[str | None] = mapped_column(String(40))
    maximum_age: Mapped[str | None] = mapped_column(String(40))
    healthy_volunteers: Mapped[bool | None] = mapped_column(Boolean)

    enrollment_count: Mapped[int | None] = mapped_column(Integer)
    # ACTUAL once a study closes to enrollment, ESTIMATED while it is a target.
    enrollment_type: Mapped[str | None] = mapped_column(String(20))
    start_date: Mapped[date | None] = mapped_column(Date)
    primary_completion_date: Mapped[date | None] = mapped_column(Date)
    completion_date: Mapped[date | None] = mapped_column(Date)
    last_update_posted: Mapped[date | None] = mapped_column(Date)
    has_results: Mapped[bool] = mapped_column(Boolean, default=False)

    # Maintained by a database trigger (see the first migration), never written by the app.
    search_vector: Mapped[Any] = mapped_column(TSVECTOR, nullable=True, deferred=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_collections_owner_name"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = _created_at()

    items: Mapped[list["CollectionItem"]] = relationship(
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="CollectionItem.added_at.desc()",
    )


class CollectionItem(Base):
    __tablename__ = "collection_items"

    collection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    nct_id: Mapped[str] = mapped_column(
        ForeignKey("trials.nct_id", ondelete="CASCADE"), primary_key=True, index=True
    )
    note: Mapped[str] = mapped_column(String(1000), default="")
    added_at: Mapped[datetime] = _created_at()

    collection: Mapped[Collection] = relationship(back_populates="items")
    trial: Mapped[Trial] = relationship(lazy="joined")


class ImportJob(Base):
    """A background import of studies from ClinicalTrials.gov, with its progress."""

    __tablename__ = "import_jobs"
    __table_args__ = (Index("ix_import_jobs_created_at", text("created_at DESC")),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    condition: Mapped[str | None] = mapped_column(String(200))
    term: Mapped[str | None] = mapped_column(String(200))
    max_studies: Mapped[int] = mapped_column(Integer)

    status: Mapped[str] = mapped_column(String(20), default=ImportStatus.QUEUED.value)
    # How many studies match upstream; may be larger than max_studies.
    total_available: Mapped[int | None] = mapped_column(Integer)
    processed: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
