"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Weights decide how much a match counts: A (title, acronym, ID) > B (conditions, interventions) >
# C (keywords, sponsor) > D (summary). This is a trigger and not a generated column because
# array_to_string() is not IMMUTABLE, which generated columns require.
SEARCH_VECTOR_FUNCTION = """
CREATE FUNCTION trials_update_search_vector() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.search_vector :=
    setweight(to_tsvector('english', concat_ws(' ', NEW.nct_id, NEW.acronym, NEW.brief_title)), 'A')
    || setweight(to_tsvector('english', concat_ws(' ',
         array_to_string(NEW.conditions, ' '),
         (SELECT string_agg(i->>'name', ' ') FROM jsonb_array_elements(NEW.interventions) i)
       )), 'B')
    || setweight(to_tsvector('english', concat_ws(' ',
         array_to_string(NEW.keywords, ' '), NEW.sponsor_name)), 'C')
    || setweight(to_tsvector('english', left(coalesce(NEW.brief_summary, ''), 20000)), 'D');
  RETURN NEW;
END $$
"""
SEARCH_VECTOR_TRIGGER = """
CREATE TRIGGER trials_search_vector BEFORE INSERT OR UPDATE ON trials
FOR EACH ROW EXECUTE FUNCTION trials_update_search_vector()
"""


def upgrade() -> None:
    op.create_table(
        "trials",
        sa.Column("nct_id", sa.String(length=11), nullable=False),
        sa.Column("brief_title", sa.Text(), nullable=False),
        sa.Column("official_title", sa.Text(), nullable=True),
        sa.Column("acronym", sa.Text(), nullable=True),
        sa.Column("brief_summary", sa.Text(), nullable=True),
        sa.Column("overall_status", sa.String(length=40), nullable=False),
        sa.Column("study_type", sa.String(length=40), nullable=True),
        sa.Column("phases", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("allocation", sa.String(length=40), nullable=True),
        sa.Column("intervention_model", sa.String(length=40), nullable=True),
        sa.Column("masking", sa.String(length=40), nullable=True),
        sa.Column("primary_purpose", sa.String(length=40), nullable=True),
        sa.Column("sponsor_name", sa.Text(), nullable=True),
        sa.Column("sponsor_class", sa.String(length=40), nullable=True),
        sa.Column("conditions", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("keywords", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("countries", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("location_count", sa.Integer(), nullable=False),
        sa.Column("interventions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("primary_outcomes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("eligibility_criteria", sa.Text(), nullable=True),
        sa.Column("sex", sa.String(length=20), nullable=True),
        sa.Column("minimum_age", sa.String(length=40), nullable=True),
        sa.Column("maximum_age", sa.String(length=40), nullable=True),
        sa.Column("healthy_volunteers", sa.Boolean(), nullable=True),
        sa.Column("enrollment_count", sa.Integer(), nullable=True),
        sa.Column("enrollment_type", sa.String(length=20), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("primary_completion_date", sa.Date(), nullable=True),
        sa.Column("completion_date", sa.Date(), nullable=True),
        sa.Column("last_update_posted", sa.Date(), nullable=True),
        sa.Column("has_results", sa.Boolean(), nullable=False),
        sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True),
        sa.Column(
            "synced_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("nct_id"),
    )
    op.create_index(
        "ix_trials_countries", "trials", ["countries"], unique=False, postgresql_using="gin"
    )
    op.create_index(
        "ix_trials_enrollment",
        "trials",
        [sa.literal_column("enrollment_count DESC NULLS LAST"), "nct_id"],
        unique=False,
    )
    op.create_index(
        "ix_trials_last_update",
        "trials",
        [sa.literal_column("last_update_posted DESC NULLS LAST"), "nct_id"],
        unique=False,
    )
    op.create_index("ix_trials_phases", "trials", ["phases"], unique=False, postgresql_using="gin")
    op.create_index(
        "ix_trials_search_vector", "trials", ["search_vector"], unique=False, postgresql_using="gin"
    )
    op.create_index("ix_trials_start_date", "trials", ["start_date"], unique=False)
    op.create_index("ix_trials_status", "trials", ["overall_status"], unique=False)
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('viewer', 'researcher', 'admin')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "collections",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", "name", name="uq_collections_owner_name"),
    )
    op.create_table(
        "import_jobs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("requested_by", sa.UUID(), nullable=True),
        sa.Column("condition", sa.String(length=200), nullable=True),
        sa.Column("term", sa.String(length=200), nullable=True),
        sa.Column("max_studies", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("total_available", sa.Integer(), nullable=True),
        sa.Column("processed", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_import_jobs_created_at",
        "import_jobs",
        [sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("family_id", sa.UUID(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_refresh_tokens_family_id"), "refresh_tokens", ["family_id"], unique=False
    )
    op.create_index(op.f("ix_refresh_tokens_user_id"), "refresh_tokens", ["user_id"], unique=False)
    op.create_table(
        "collection_items",
        sa.Column("collection_id", sa.UUID(), nullable=False),
        sa.Column("nct_id", sa.String(length=11), nullable=False),
        sa.Column("note", sa.String(length=1000), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nct_id"], ["trials.nct_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("collection_id", "nct_id"),
    )
    op.create_index(
        op.f("ix_collection_items_nct_id"), "collection_items", ["nct_id"], unique=False
    )
    op.execute(SEARCH_VECTOR_FUNCTION)
    op.execute(SEARCH_VECTOR_TRIGGER)


def downgrade() -> None:
    op.drop_index(op.f("ix_collection_items_nct_id"), table_name="collection_items")
    op.drop_table("collection_items")
    op.drop_index(op.f("ix_refresh_tokens_user_id"), table_name="refresh_tokens")
    op.drop_index(op.f("ix_refresh_tokens_family_id"), table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_index("ix_import_jobs_created_at", table_name="import_jobs")
    op.drop_table("import_jobs")
    op.drop_table("collections")
    op.drop_table("users")
    op.drop_index("ix_trials_status", table_name="trials")
    op.drop_index("ix_trials_start_date", table_name="trials")
    op.drop_index("ix_trials_search_vector", table_name="trials", postgresql_using="gin")
    op.drop_index("ix_trials_phases", table_name="trials", postgresql_using="gin")
    op.drop_index("ix_trials_last_update", table_name="trials")
    op.drop_index("ix_trials_enrollment", table_name="trials")
    op.drop_index("ix_trials_countries", table_name="trials", postgresql_using="gin")
    op.drop_table("trials")
    op.execute("DROP FUNCTION trials_update_search_vector()")
