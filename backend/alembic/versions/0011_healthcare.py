"""Healthcare entities: hospitals, doctors, specialisations, OPD schedules.

Revision ID: 0011_healthcare
Revises: 0010_photo_provenance
Create Date: 2026-11-23 12:00:00

Additive only. Hospital profiles link to existing facility rows; no existing
facility, operational, maintenance or complaint record is modified.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_healthcare"
down_revision: str | None = "0010_photo_provenance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "medical_specializations" not in tables:
        op.create_table(
            "medical_specializations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_medical_specializations_name",
            "medical_specializations",
            ["name"],
            unique=True,
        )

    if "hospitals" not in tables:
        op.create_table(
            "hospitals",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("facility_id", sa.Integer(), nullable=False),
            sa.Column("hospital_type", sa.String(length=40), nullable=False, server_default="unknown"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("beds_total", sa.Integer(), nullable=True),
            sa.Column("beds_available", sa.Integer(), nullable=True),
            sa.Column("beds_reported_at", sa.DateTime(), nullable=True),
            sa.Column("emergency_services", sa.Boolean(), nullable=True),
            sa.Column("blood_bank", sa.Boolean(), nullable=True),
            sa.Column("accreditation", sa.String(length=200), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="unverified"),
            sa.Column("last_verified_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("uq_hospitals_facility", "hospitals", ["facility_id"], unique=True)
        op.create_index("ix_hospitals_facility_id", "hospitals", ["facility_id"])
        op.create_index("ix_hospitals_verification", "hospitals", ["verification_status"])
        op.create_index("ix_hospitals_data_source_id", "hospitals", ["data_source_id"])
        op.create_index(
            "uq_hospitals_source_external",
            "hospitals",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "hospital_departments" not in tables:
        op.create_table(
            "hospital_departments",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_hospital_departments_name",
            "hospital_departments",
            ["hospital_id", "name"],
            unique=True,
        )
        op.create_index(
            "ix_hospital_departments_hospital_id", "hospital_departments", ["hospital_id"]
        )

    if "doctors" not in tables:
        op.create_table(
            "doctors",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("full_name", sa.String(length=160), nullable=False),
            sa.Column("specialization_id", sa.Integer(), nullable=True),
            sa.Column("registration_number", sa.String(length=80), nullable=True),
            sa.Column("registration_council", sa.String(length=160), nullable=True),
            sa.Column("qualifications", sa.String(length=300), nullable=True),
            sa.Column("experience_years", sa.Integer(), nullable=True),
            sa.Column("bio", sa.Text(), nullable=True),
            sa.Column("languages", sa.String(length=200), nullable=True),
            sa.Column("contact_phone", sa.String(length=40), nullable=True),
            sa.Column("contact_email", sa.String(length=200), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("data_source_id", sa.Integer(), nullable=True),
            sa.Column("external_id", sa.String(length=120), nullable=True),
            sa.Column("data_origin", sa.String(length=24), nullable=False, server_default="admin"),
            sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="unverified"),
            sa.Column("last_verified_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["specialization_id"], ["medical_specializations.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_doctors_full_name", "doctors", ["full_name"])
        op.create_index("ix_doctors_specialization", "doctors", ["specialization_id"])
        op.create_index("ix_doctors_verification", "doctors", ["verification_status"])
        op.create_index("ix_doctors_data_source_id", "doctors", ["data_source_id"])
        op.create_index(
            "uq_doctors_source_external",
            "doctors",
            ["data_source_id", "external_id"],
            unique=True,
        )

    if "doctor_affiliations" not in tables:
        op.create_table(
            "doctor_affiliations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("doctor_id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("department_id", sa.Integer(), nullable=True),
            sa.Column("role", sa.String(length=120), nullable=True),
            sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["department_id"], ["hospital_departments.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "uq_doctor_affiliations_doctor_hospital",
            "doctor_affiliations",
            ["doctor_id", "hospital_id"],
            unique=True,
        )
        op.create_index(
            "ix_doctor_affiliations_doctor_id", "doctor_affiliations", ["doctor_id"]
        )
        op.create_index(
            "ix_doctor_affiliations_hospital_id", "doctor_affiliations", ["hospital_id"]
        )

    if "opd_schedules" not in tables:
        op.create_table(
            "opd_schedules",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("doctor_id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("day_of_week", sa.Integer(), nullable=False),
            sa.Column("start_time", sa.String(length=5), nullable=False),
            sa.Column("end_time", sa.String(length=5), nullable=False),
            sa.Column("room", sa.String(length=80), nullable=True),
            sa.Column("notes", sa.String(length=300), nullable=True),
            sa.Column("effective_from", sa.Date(), nullable=True),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("last_verified_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_opd_schedules_doctor_day", "opd_schedules", ["doctor_id", "day_of_week"]
        )
        op.create_index(
            "ix_opd_schedules_hospital_day",
            "opd_schedules",
            ["hospital_id", "day_of_week"],
        )
        op.create_index("ix_opd_schedules_doctor_id", "opd_schedules", ["doctor_id"])
        op.create_index("ix_opd_schedules_hospital_id", "opd_schedules", ["hospital_id"])

    if "healthcare_availability_observations" not in tables:
        op.create_table(
            "healthcare_availability_observations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("facility_id", sa.Integer(), nullable=False),
            sa.Column("doctor_id", sa.Integer(), nullable=True),
            sa.Column("observed_at", sa.DateTime(), nullable=False),
            sa.Column("availability_status", sa.String(length=20), nullable=False),
            sa.Column("beds_available", sa.Integer(), nullable=True),
            sa.Column("source", sa.String(length=160), nullable=False),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("notes", sa.String(length=500), nullable=True),
            sa.Column("is_live", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_health_obs_facility_observed",
            "healthcare_availability_observations",
            ["facility_id", "observed_at"],
        )
        op.create_index(
            "ix_healthcare_availability_observations_facility_id",
            "healthcare_availability_observations",
            ["facility_id"],
        )
        op.create_index(
            "ix_healthcare_availability_observations_doctor_id",
            "healthcare_availability_observations",
            ["doctor_id"],
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    for table in (
        "healthcare_availability_observations",
        "opd_schedules",
        "doctor_affiliations",
        "doctors",
        "hospital_departments",
        "hospitals",
        "medical_specializations",
    ):
        if table in tables:
            op.drop_table(table)
