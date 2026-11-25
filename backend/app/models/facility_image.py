"""Administrator-uploaded facility photographs."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.dates import utcnow

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.user import User


class FacilityImage(Base):
    __tablename__ = "facility_images"
    __table_args__ = (
        Index("uq_facility_images_storage_key", "storage_key", unique=True),
        Index("ix_facility_images_facility_created", "facility_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(120), nullable=False)
    content_type: Mapped[str] = mapped_column(String(40), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    caption: Mapped[str | None] = mapped_column(String(300), nullable=True)

    provenance_type: Mapped[str | None] = mapped_column(
        String(24), nullable=True, default="admin_upload", server_default="admin_upload"
    )
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(160), nullable=True)
    license_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    license_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attribution: Mapped[str | None] = mapped_column(String(300), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rights_confirmed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    rights_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="approved", server_default="approved", index=True
    )
    verified_facility_match: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    facility: Mapped["Facility"] = relationship(back_populates="images")
    uploaded_by: Mapped["User | None"] = relationship(foreign_keys=[uploaded_by_id])
    rights_confirmer: Mapped["User | None"] = relationship(
        foreign_keys=[rights_confirmed_by]
    )
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])
