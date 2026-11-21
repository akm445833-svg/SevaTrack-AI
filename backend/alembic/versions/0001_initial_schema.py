"""Initial SevaTrack AI schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-22 00:30:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("hashed_password", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="citizen"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email_unique", "users", ["email"], unique=True)

    op.create_table(
        "facilities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_name", sa.String(length=200), nullable=False),
        sa.Column("facility_type", sa.String(length=80), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("address", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("operating_hours", sa.String(length=80), nullable=False, server_default="24x7"),
        sa.Column("total_capacity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_facilities_state_district", "facilities", ["state", "district"])
    op.create_index("ix_facilities_type", "facilities", ["facility_type"])

    op.create_table(
        "operational_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("operational_status", sa.String(length=20), nullable=False),
        sa.Column("uptime_hours", sa.Float(), nullable=False),
        sa.Column("downtime_hours", sa.Float(), nullable=False),
        sa.Column("utilization_rate", sa.Float(), nullable=False),
        sa.Column("data_source", sa.String(length=80), nullable=False, server_default="demo-simulation"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_operational_records_facility_id", "operational_records", ["facility_id"])
    op.create_index("ix_operational_records_recorded_at", "operational_records", ["recorded_at"])
    op.create_index("ix_operational_facility_recorded", "operational_records", ["facility_id", "recorded_at"])

    op.create_table(
        "maintenance_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("maintenance_date", sa.Date(), nullable=False),
        sa.Column("maintenance_type", sa.String(length=40), nullable=False),
        sa.Column("downtime_duration", sa.Float(), nullable=False, server_default="0"),
        sa.Column("maintenance_status", sa.String(length=20), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_maintenance_records_facility_id", "maintenance_records", ["facility_id"])
    op.create_index("ix_maintenance_facility_date", "maintenance_records", ["facility_id", "maintenance_date"])

    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("complaint_category", sa.String(length=60), nullable=False),
        sa.Column("complaint_date", sa.Date(), nullable=False),
        sa.Column("resolution_status", sa.String(length=20), nullable=False),
        sa.Column("resolution_time", sa.Float(), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_complaints_facility_id", "complaints", ["facility_id"])
    op.create_index("ix_complaints_facility_date", "complaints", ["facility_id", "complaint_date"])

    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("prediction_timestamp", sa.DateTime(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("availability_probability", sa.Float(), nullable=True),
        sa.Column("availability_class", sa.String(length=20), nullable=True),
        sa.Column("reliability_score", sa.Float(), nullable=True),
        sa.Column("failure_probability", sa.Float(), nullable=True),
        sa.Column("risk_category", sa.String(length=20), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("data_quality_score", sa.Float(), nullable=True),
        sa.Column("data_freshness_days", sa.Float(), nullable=True),
        sa.Column("anomaly_score", sa.Float(), nullable=True),
        sa.Column("is_anomaly", sa.Boolean(), nullable=True),
        sa.Column("horizon_days", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("contributing_factors", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_predictions_facility_id", "predictions", ["facility_id"])
    op.create_index("ix_predictions_prediction_timestamp", "predictions", ["prediction_timestamp"])
    op.create_index("ix_predictions_facility_timestamp", "predictions", ["facility_id", "prediction_timestamp"])


def downgrade() -> None:
    op.drop_index("ix_predictions_facility_timestamp", table_name="predictions")
    op.drop_index("ix_predictions_prediction_timestamp", table_name="predictions")
    op.drop_index("ix_predictions_facility_id", table_name="predictions")
    op.drop_table("predictions")

    op.drop_index("ix_complaints_facility_date", table_name="complaints")
    op.drop_index("ix_complaints_facility_id", table_name="complaints")
    op.drop_table("complaints")

    op.drop_index("ix_maintenance_facility_date", table_name="maintenance_records")
    op.drop_index("ix_maintenance_records_facility_id", table_name="maintenance_records")
    op.drop_table("maintenance_records")

    op.drop_index("ix_operational_facility_recorded", table_name="operational_records")
    op.drop_index("ix_operational_records_recorded_at", table_name="operational_records")
    op.drop_index("ix_operational_records_facility_id", table_name="operational_records")
    op.drop_table("operational_records")

    op.drop_index("ix_facilities_type", table_name="facilities")
    op.drop_index("ix_facilities_state_district", table_name="facilities")
    op.drop_table("facilities")

    op.drop_index("ix_users_email_unique", table_name="users")
    op.drop_table("users")
