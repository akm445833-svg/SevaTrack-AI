"""Citizen complaints per facility."""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.facility import Facility


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (Index("ix_complaints_facility_date", "facility_id", "complaint_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    complaint_category: Mapped[str] = mapped_column(String(60), nullable=False)
    complaint_date: Mapped[date] = mapped_column(Date, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(20), nullable=False)
    resolution_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    facility: Mapped["Facility"] = relationship(back_populates="complaints")
