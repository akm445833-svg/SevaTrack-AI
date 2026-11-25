"""Healthcare intelligence: hospitals, doctors, specialisations and OPD schedules.

Doctor records are only ever created from an explicit administrator entry or an
imported dataset. Registration numbers, qualifications and schedules are never
inferred. OPD rows are published timetables, not live availability.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.data_source import DataSource
    from app.models.facility import Facility


class MedicalSpecialization(Base):
    __tablename__ = "medical_specializations"
    __table_args__ = (Index("uq_medical_specializations_name", "name", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    doctors: Mapped[list["Doctor"]] = relationship(back_populates="specialization")


class Hospital(Base):
    """A healthcare profile attached to an existing facility record.

    The facility row remains the single source of location/contact truth and data
    provenance. This table adds healthcare-specific attributes that are optional
    and only populated when a source supplies them.
    """

    __tablename__ = "hospitals"
    __table_args__ = (
        Index("uq_hospitals_facility", "facility_id", unique=True),
        Index("ix_hospitals_verification", "verification_status"),
        Index("uq_hospitals_source_external", "data_source_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hospital_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="unknown", server_default="unknown"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    beds_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    beds_available: Mapped[int | None] = mapped_column(Integer, nullable=True)
    beds_reported_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    emergency_services: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    blood_bank: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    accreditation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unverified", server_default="unverified"
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    facility: Mapped["Facility"] = relationship(foreign_keys=[facility_id])
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    departments: Mapped[list["HospitalDepartment"]] = relationship(
        back_populates="hospital", cascade="all, delete-orphan", passive_deletes=True
    )
    doctors: Mapped[list["DoctorAffiliation"]] = relationship(
        back_populates="hospital", cascade="all, delete-orphan", passive_deletes=True
    )
    opd_schedules: Mapped[list["OPDSchedule"]] = relationship(
        back_populates="hospital", cascade="all, delete-orphan", passive_deletes=True
    )


class HospitalDepartment(Base):
    __tablename__ = "hospital_departments"
    __table_args__ = (
        Index("uq_hospital_departments_name", "hospital_id", "name", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    hospital: Mapped["Hospital"] = relationship(back_populates="departments")


class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        Index("ix_doctors_full_name", "full_name"),
        Index("ix_doctors_specialization", "specialization_id"),
        Index("ix_doctors_verification", "verification_status"),
        Index("uq_doctors_source_external", "data_source_id", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    specialization_id: Mapped[int | None] = mapped_column(
        ForeignKey("medical_specializations.id", ondelete="SET NULL"), nullable=True
    )
    registration_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    registration_council: Mapped[str | None] = mapped_column(String(160), nullable=True)
    qualifications: Mapped[str | None] = mapped_column(String(300), nullable=True)
    experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    languages: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(24), nullable=False, default="admin", server_default="admin"
    )
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unverified", server_default="unverified"
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    specialization: Mapped["MedicalSpecialization | None"] = relationship(
        back_populates="doctors"
    )
    data_source: Mapped["DataSource | None"] = relationship(foreign_keys=[data_source_id])
    affiliations: Mapped[list["DoctorAffiliation"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan", passive_deletes=True
    )
    opd_schedules: Mapped[list["OPDSchedule"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan", passive_deletes=True
    )


class DoctorAffiliation(Base):
    __tablename__ = "doctor_affiliations"
    __table_args__ = (
        Index(
            "uq_doctor_affiliations_doctor_hospital",
            "doctor_id",
            "hospital_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("hospital_departments.id", ondelete="SET NULL"), nullable=True
    )
    role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    doctor: Mapped["Doctor"] = relationship(back_populates="affiliations")
    hospital: Mapped["Hospital"] = relationship(back_populates="doctors")
    department: Mapped["HospitalDepartment | None"] = relationship()


class OPDSchedule(Base):
    __tablename__ = "opd_schedules"
    __table_args__ = (
        Index("ix_opd_schedules_doctor_day", "doctor_id", "day_of_week"),
        Index("ix_opd_schedules_hospital_day", "hospital_id", "day_of_week"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # Monday = 0
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    room: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    doctor: Mapped["Doctor"] = relationship(back_populates="opd_schedules")
    hospital: Mapped["Hospital"] = relationship(back_populates="opd_schedules")


class HealthcareAvailabilityObservation(Base):
    """A timestamped observation from an authorised source, never inferred."""

    __tablename__ = "healthcare_availability_observations"
    __table_args__ = (
        Index("ix_health_obs_facility_observed", "facility_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id: Mapped[int | None] = mapped_column(
        ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(20), nullable=False)
    beds_available: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_live: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
