"""Facility image metadata for private object storage uploads.

Revision ID: 0004_facility_images
Revises: 0003_citizen_complaints
Create Date: 2026-11-22 21:00:00

Additive only: bytes live in the configured storage backend; this table stores
the metadata and the server-generated storage key. Existing tables are untouched.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_facility_images"
down_revision: str | None = "0003_citizen_complaints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Development databases are created via init_db()/create_all(); do not fail
    # when the table already exists.
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "facility_images" in existing_tables:
        return

    op.create_table(
        "facility_images",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=120), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("caption", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_facility_images_facility_id", "facility_images", ["facility_id"])
    op.create_index("ix_facility_images_uploaded_by_id", "facility_images", ["uploaded_by_id"])
    op.create_index(
        "uq_facility_images_storage_key",
        "facility_images",
        ["storage_key"],
        unique=True,
    )
    op.create_index(
        "ix_facility_images_facility_created",
        "facility_images",
        ["facility_id", "created_at"],
    )


def downgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "facility_images" in existing_tables:
        op.drop_table("facility_images")
