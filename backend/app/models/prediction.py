"""Stored prediction snapshots per facility."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.facility import Facility


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_facility_timestamp", "facility_id", "prediction_timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prediction_timestamp: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    availability_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    availability_class: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reliability_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    failure_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_category: Mapped[str | None] = mapped_column(String(20), nullable=True)

    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_freshness_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_anomaly: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    contributing_factors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    anomaly_factors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)

    facility: Mapped["Facility"] = relationship(back_populates="predictions")
