"""Facility ORM model."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.citizen_complaint import CitizenComplaint
    from app.models.complaint import Complaint
    from app.models.facility_image import FacilityImage
    from app.models.maintenance import MaintenanceRecord
    from app.models.operational import OperationalRecord
    from app.models.prediction import Prediction
    from app.models.verification import FacilityVerificationEvent


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = (
        Index("ix_facilities_state_district", "state", "district"),
        Index("ix_facilities_type", "facility_type"),
        Index("ix_facilities_verification_status", "verification_status"),
        Index("ix_facilities_data_origin", "data_origin"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_name: Mapped[str] = mapped_column(String(200), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    operating_hours: Mapped[str] = mapped_column(String(80), nullable=False, default="24x7")
    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    source_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unverified", server_default="unverified"
    )
    verified_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(24), nullable=False, default="other", server_default="other"
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    operational_records: Mapped[list["OperationalRecord"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    maintenance_records: Mapped[list["MaintenanceRecord"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    citizen_complaints: Mapped[list["CitizenComplaint"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    predictions: Mapped[list["Prediction"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    verification_events: Mapped[list["FacilityVerificationEvent"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
    images: Mapped[list["FacilityImage"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan", passive_deletes=True
    )
