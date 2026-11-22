"""Facility data provenance, verification history and record uniqueness.

Revision ID: 0002_facility_provenance
Revises: 0001_initial_schema
Create Date: 2026-11-22 12:00:00

The migration is additive and non-destructive: existing rows are backfilled as
synthetic demonstration data where they have synthetic operational records, and
every existing facility starts unverified. The unique operational-record index
is only created when no duplicate (facility_id, recorded_at) pairs exist; if any
are found the migration aborts without deleting data.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_facility_provenance"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SYNTHETIC_SOURCE_NAME = "SevaTrack synthetic demonstration dataset (seed 42)"


def upgrade() -> None:
    op.add_column("facilities", sa.Column("source_name", sa.String(length=200), nullable=True))
    op.add_column("facilities", sa.Column("source_url", sa.String(length=500), nullable=True))
    op.add_column(
        "facilities",
        sa.Column(
            "verification_status",
            sa.String(length=20),
            nullable=False,
            server_default="unverified",
        ),
    )
    op.add_column("facilities", sa.Column("verified_by", sa.Integer(), nullable=True))
    op.add_column("facilities", sa.Column("verified_at", sa.DateTime(), nullable=True))
    op.add_column("facilities", sa.Column("last_verified_at", sa.DateTime(), nullable=True))
    op.add_column(
        "facilities",
        sa.Column(
            "data_origin",
            sa.String(length=24),
            nullable=False,
            server_default="other",
        ),
    )
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # SQLite cannot ALTER TABLE to add a foreign key; the column and its index
        # are still created there and application code enforces the relationship.
        op.create_foreign_key(
            "fk_facilities_verified_by_users",
            "facilities",
            "users",
            ["verified_by"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index("ix_facilities_verification_status", "facilities", ["verification_status"])
    op.create_index("ix_facilities_data_origin", "facilities", ["data_origin"])
    op.create_index("ix_facilities_verified_by", "facilities", ["verified_by"])

    op.create_table(
        "facility_verification_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=False),
        sa.Column("note", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_facility_verification_events_facility_id",
        "facility_verification_events",
        ["facility_id"],
    )
    op.create_index(
        "ix_facility_verification_events_admin_id",
        "facility_verification_events",
        ["admin_id"],
    )
    op.create_index(
        "ix_facility_verification_facility_created",
        "facility_verification_events",
        ["facility_id", "created_at"],
    )

    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            UPDATE facilities
            SET data_origin = CASE
                WHEN EXISTS (
                    SELECT 1 FROM operational_records r
                    WHERE r.facility_id = facilities.id AND r.is_synthetic
                ) THEN 'synthetic_demo'
                ELSE 'other'
            END
            WHERE data_origin = 'other'
            """
        )
    )
    bind.execute(
        sa.text(
            """
            UPDATE facilities
            SET source_name = :source_name
            WHERE data_origin = 'synthetic_demo'
              AND (source_name IS NULL OR source_name = '')
            """
        ),
        {"source_name": SYNTHETIC_SOURCE_NAME},
    )

    duplicates = bind.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM (
                SELECT facility_id, recorded_at
                FROM operational_records
                GROUP BY facility_id, recorded_at
                HAVING COUNT(*) > 1
            ) AS duplicate_pairs
            """
        )
    ).scalar_one()
    if duplicates:
        raise RuntimeError(
            f"Found {duplicates} duplicate (facility_id, recorded_at) pairs in operational_records. "
            "Resolve these rows manually before applying 0002_facility_provenance; no data was deleted."
        )

    op.create_index(
        "uq_operational_records_facility_recorded_at",
        "operational_records",
        ["facility_id", "recorded_at"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_operational_records_facility_recorded_at", table_name="operational_records"
    )

    op.drop_index(
        "ix_facility_verification_facility_created",
        table_name="facility_verification_events",
    )
    op.drop_index(
        "ix_facility_verification_events_admin_id",
        table_name="facility_verification_events",
    )
    op.drop_index(
        "ix_facility_verification_events_facility_id",
        table_name="facility_verification_events",
    )
    op.drop_table("facility_verification_events")

    op.drop_index("ix_facilities_verified_by", table_name="facilities")
    op.drop_index("ix_facilities_data_origin", table_name="facilities")
    op.drop_index("ix_facilities_verification_status", table_name="facilities")
    if op.get_bind().dialect.name == "postgresql":
        op.drop_constraint("fk_facilities_verified_by_users", "facilities", type_="foreignkey")
    op.drop_column("facilities", "data_origin")
    op.drop_column("facilities", "last_verified_at")
    op.drop_column("facilities", "verified_at")
    op.drop_column("facilities", "verified_by")
    op.drop_column("facilities", "verification_status")
    op.drop_column("facilities", "source_url")
    op.drop_column("facilities", "source_name")
