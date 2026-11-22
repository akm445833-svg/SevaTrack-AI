"""Citizen-submitted facility complaints, attachments and status history."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.user import User


class CitizenComplaint(Base):
    __tablename__ = "citizen_complaints"
    __table_args__ = (
        Index("uq_citizen_complaints_reference_id", "reference_id", unique=True),
        Index("ix_citizen_complaints_facility_created", "facility_id", "created_at"),
        Index("ix_citizen_complaints_citizen_created", "citizen_id", "created_at"),
        Index("ix_citizen_complaints_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_id: Mapped[str] = mapped_column(String(32), nullable=False)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    citizen_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    location_details: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="submitted", server_default="submitted", index=True
    )
    priority: Mapped[str | None] = mapped_column(String(10), nullable=True)
    assigned_admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    decision_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    resolution_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_status_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    facility: Mapped["Facility"] = relationship(back_populates="citizen_complaints")
    citizen: Mapped["User"] = relationship(
        back_populates="submitted_complaints", foreign_keys=[citizen_id]
    )
    assigned_admin: Mapped["User | None"] = relationship(
        back_populates="assigned_complaints", foreign_keys=[assigned_admin_id]
    )
    attachments: Mapped[list["ComplaintAttachment"]] = relationship(
        back_populates="complaint", cascade="all, delete-orphan", passive_deletes=True
    )
    status_events: Mapped[list["ComplaintStatusEvent"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ComplaintStatusEvent.created_at",
    )


class ComplaintAttachment(Base):
    __tablename__ = "complaint_attachments"
    __table_args__ = (
        Index("uq_complaint_attachments_stored_filename", "stored_filename", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("citizen_complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(120), nullable=False)
    content_type: Mapped[str] = mapped_column(String(40), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    complaint: Mapped["CitizenComplaint"] = relationship(back_populates="attachments")


class ComplaintStatusEvent(Base):
    __tablename__ = "complaint_status_events"
    __table_args__ = (
        Index("ix_complaint_status_events_complaint_created", "complaint_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("citizen_complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    complaint: Mapped["CitizenComplaint"] = relationship(back_populates="status_events")
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id])
