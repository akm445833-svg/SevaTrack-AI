"""Citizen complaints, attachments and status history.

Revision ID: 0003_citizen_complaints
Revises: 0002_facility_provenance
Create Date: 2026-11-22 18:00:00

Additive migration: the seeded historical complaints table used by the ML
features is untouched. Citizen submissions, their private attachments and the
append-only workflow history live in new tables.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_citizen_complaints"
down_revision: str | None = "0002_facility_provenance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Development databases are also created via init_db()/create_all(); skip any
    # table that already exists instead of failing or dropping data.
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "citizen_complaints" not in existing_tables:
        _create_citizen_complaints()
    if "complaint_attachments" not in existing_tables:
        _create_complaint_attachments()
    if "complaint_status_events" not in existing_tables:
        _create_complaint_status_events()


def _create_citizen_complaints() -> None:
    op.create_table(
        "citizen_complaints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reference_id", sa.String(length=32), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("citizen_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("location_details", sa.String(length=300), nullable=True),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="submitted"
        ),
        sa.Column("priority", sa.String(length=10), nullable=True),
        sa.Column("assigned_admin_id", sa.Integer(), nullable=True),
        sa.Column("decision_reason", sa.String(length=1000), nullable=True),
        sa.Column("resolution_details", sa.Text(), nullable=True),
        sa.Column("last_status_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["citizen_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_citizen_complaints_reference_id",
        "citizen_complaints",
        ["reference_id"],
        unique=True,
    )
    op.create_index("ix_citizen_complaints_facility_id", "citizen_complaints", ["facility_id"])
    op.create_index("ix_citizen_complaints_citizen_id", "citizen_complaints", ["citizen_id"])
    op.create_index("ix_citizen_complaints_status", "citizen_complaints", ["status"])
    op.create_index(
        "ix_citizen_complaints_assigned_admin_id",
        "citizen_complaints",
        ["assigned_admin_id"],
    )
    op.create_index(
        "ix_citizen_complaints_facility_created",
        "citizen_complaints",
        ["facility_id", "created_at"],
    )
    op.create_index(
        "ix_citizen_complaints_citizen_created",
        "citizen_complaints",
        ["citizen_id", "created_at"],
    )
    op.create_index(
        "ix_citizen_complaints_status_created",
        "citizen_complaints",
        ["status", "created_at"],
    )


def _create_complaint_attachments() -> None:
    op.create_table(
        "complaint_attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=120), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"], ["citizen_complaints.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_attachments_complaint_id", "complaint_attachments", ["complaint_id"]
    )
    op.create_index(
        "uq_complaint_attachments_stored_filename",
        "complaint_attachments",
        ["stored_filename"],
        unique=True,
    )


def _create_complaint_status_events() -> None:
    op.create_table(
        "complaint_status_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_role", sa.String(length=20), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=True),
        sa.Column("new_status", sa.String(length=20), nullable=True),
        sa.Column("note", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"], ["citizen_complaints.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_status_events_complaint_id",
        "complaint_status_events",
        ["complaint_id"],
    )
    op.create_index(
        "ix_complaint_status_events_actor_id", "complaint_status_events", ["actor_id"]
    )
    op.create_index(
        "ix_complaint_status_events_complaint_created",
        "complaint_status_events",
        ["complaint_id", "created_at"],
    )


def downgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    # Dropping a table also drops its indexes and constraints.
    if "complaint_status_events" in existing_tables:
        op.drop_table("complaint_status_events")
    if "complaint_attachments" in existing_tables:
        op.drop_table("complaint_attachments")
    if "citizen_complaints" in existing_tables:
        op.drop_table("citizen_complaints")
