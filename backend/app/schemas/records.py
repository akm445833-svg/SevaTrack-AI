"""Operational record intake schemas."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.constants import OPERATIONAL_STATUSES


class OperationalRecordCreate(BaseModel):
    recorded_at: date
    operational_status: str
    uptime_hours: float = Field(ge=0, le=24)
    downtime_hours: float = Field(ge=0, le=24)
    utilization_rate: float = Field(ge=0, le=1)
    data_source: str = Field(default="manual-admin-entry", max_length=80)

    @model_validator(mode="after")
    def _check_status_and_hours(self) -> "OperationalRecordCreate":
        if self.operational_status not in OPERATIONAL_STATUSES:
            raise ValueError(f"operational_status must be one of: {', '.join(OPERATIONAL_STATUSES)}")
        if self.uptime_hours + self.downtime_hours > 24.5:
            raise ValueError("uptime_hours + downtime_hours cannot exceed 24")
        return self


class OperationalRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    facility_id: int
    recorded_at: datetime
    operational_status: str
    uptime_hours: float
    downtime_hours: float
    utilization_rate: float
    data_source: str
    is_synthetic: bool


class OperationalRecordCreateResponse(BaseModel):
    record: OperationalRecordRead
    prediction_refreshed: bool
    message: str
