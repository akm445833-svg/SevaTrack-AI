"""Daily operational records per facility."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.facility import Facility


class OperationalRecord(Base):
    __tablename__ = "operational_records"
    __table_args__ = (
        Index("ix_operational_facility_recorded", "facility_id", "recorded_at"),
        Index(
            "uq_operational_records_facility_recorded_at",
            "facility_id",
            "recorded_at",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    operational_status: Mapped[str] = mapped_column(String(20), nullable=False)
    uptime_hours: Mapped[float] = mapped_column(Float, nullable=False)
    downtime_hours: Mapped[float] = mapped_column(Float, nullable=False)
    utilization_rate: Mapped[float] = mapped_column(Float, nullable=False)
    data_source: Mapped[str] = mapped_column(String(80), nullable=False, default="demo-simulation")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    facility: Mapped["Facility"] = relationship(back_populates="operational_records")
