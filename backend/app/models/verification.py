"""Audit trail for administrator facility verification decisions."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.user import User


class FacilityVerificationEvent(Base):
    __tablename__ = "facility_verification_events"
    __table_args__ = (
        Index("ix_facility_verification_facility_created", "facility_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="verification_events")
    admin: Mapped["User"] = relationship(foreign_keys=[admin_id])
