"""Facility photo provenance, licence and attribution metadata.

Revision ID: 0010_photo_provenance
Revises: 0009_data_sources
Create Date: 2026-11-23 10:30:00

Additive only: every new column is nullable so previously uploaded photos keep
working; existing rows are backfilled as administrator uploads without rewriting
their bytes.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_photo_provenance"
down_revision: str | None = "0009_data_sources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IMAGE_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("provenance_type", sa.String(length=24)),
    ("source_url", sa.String(length=500)),
    ("provider", sa.String(length=160)),
    ("license_name", sa.String(length=120)),
    ("license_url", sa.String(length=500)),
    ("attribution", sa.String(length=300)),
    ("sha256", sa.String(length=64)),
    ("rights_confirmed_by", sa.Integer()),
    ("rights_confirmed_at", sa.DateTime()),
    ("approval_status", sa.String(length=20)),
    ("verified_facility_match", sa.Boolean()),
    ("reviewed_by_id", sa.Integer()),
    ("reviewed_at", sa.DateTime()),
    ("review_note", sa.String(length=500)),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing_columns = {
        column["name"] for column in inspector.get_columns("facility_images")
    }
    for name, column_type in IMAGE_COLUMNS:
        if name not in existing_columns:
            op.add_column("facility_images", sa.Column(name, column_type, nullable=True))

    existing_indexes = {
        index["name"] for index in inspector.get_indexes("facility_images")
    }
    if "ix_facility_images_rights_confirmed_by" not in existing_indexes:
        op.create_index(
            "ix_facility_images_rights_confirmed_by",
            "facility_images",
            ["rights_confirmed_by"],
        )

    op.execute(
        sa.text(
            "UPDATE facility_images SET provenance_type = 'admin_upload' "
            "WHERE provenance_type IS NULL"
        )
    )
    op.execute(
        sa.text(
            "UPDATE facility_images SET approval_status = 'approved' "
            "WHERE approval_status IS NULL"
        )
    )
    op.execute(
        sa.text(
            "UPDATE facility_images SET verified_facility_match = false "
            "WHERE verified_facility_match IS NULL"
        )
    )

    # Keep the ORM contract (non-null review state) after backfilling existing
    # rows. SQLite cannot ALTER COLUMN in place, so use Alembic's batch mode.
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("facility_images") as batch:
            batch.alter_column(
                "approval_status",
                existing_type=sa.String(length=20),
                nullable=False,
                server_default="approved",
            )
            batch.alter_column(
                "verified_facility_match",
                existing_type=sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
    else:
        op.alter_column(
            "facility_images",
            "approval_status",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default="approved",
        )
        op.alter_column(
            "facility_images",
            "verified_facility_match",
            existing_type=sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        )

    if "ix_facility_images_reviewed_by_id" not in existing_indexes:
        op.create_index(
            "ix_facility_images_reviewed_by_id",
            "facility_images",
            ["reviewed_by_id"],
        )
    if "ix_facility_images_approval_status" not in existing_indexes:
        op.create_index(
            "ix_facility_images_approval_status",
            "facility_images",
            ["approval_status"],
        )

    if op.get_bind().dialect.name == "postgresql":
        foreign_keys = {
            fk["name"]
            for fk in inspector.get_foreign_keys("facility_images")
            if fk.get("name")
        }
        if "fk_facility_images_rights_confirmed_by" not in foreign_keys:
            op.create_foreign_key(
                "fk_facility_images_rights_confirmed_by",
                "facility_images",
                "users",
                ["rights_confirmed_by"],
                ["id"],
                ondelete="SET NULL",
            )
        if "fk_facility_images_reviewed_by" not in foreign_keys:
            op.create_foreign_key(
                "fk_facility_images_reviewed_by",
                "facility_images",
                "users",
                ["reviewed_by_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if op.get_bind().dialect.name == "postgresql":
        foreign_keys = {
            fk["name"]
            for fk in inspector.get_foreign_keys("facility_images")
            if fk.get("name")
        }
        if "fk_facility_images_rights_confirmed_by" in foreign_keys:
            op.drop_constraint(
                "fk_facility_images_rights_confirmed_by",
                "facility_images",
                type_="foreignkey",
            )
        if "fk_facility_images_reviewed_by" in foreign_keys:
            op.drop_constraint(
                "fk_facility_images_reviewed_by",
                "facility_images",
                type_="foreignkey",
            )

    existing_indexes = {
        index["name"] for index in inspector.get_indexes("facility_images")
    }
    if "ix_facility_images_rights_confirmed_by" in existing_indexes:
        op.drop_index(
            "ix_facility_images_rights_confirmed_by", table_name="facility_images"
        )
    if "ix_facility_images_reviewed_by_id" in existing_indexes:
        op.drop_index(
            "ix_facility_images_reviewed_by_id", table_name="facility_images"
        )
    if "ix_facility_images_approval_status" in existing_indexes:
        op.drop_index(
            "ix_facility_images_approval_status", table_name="facility_images"
        )

    existing_columns = {
        column["name"] for column in inspector.get_columns("facility_images")
    }
    for name, _ in reversed(IMAGE_COLUMNS):
        if name in existing_columns:
            op.drop_column("facility_images", name)
