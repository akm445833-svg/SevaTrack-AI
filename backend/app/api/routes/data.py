"""Data quality and dataset statistics endpoints."""
from __future__ import annotations

from statistics import mean

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.data import DataQualityResponse, DataStatistics, FacilityQuality
from app.services.data_service import DISCLAIMER, batch_facility_quality, data_statistics

router = APIRouter(prefix="/data", tags=["Data"])


@router.get("/quality", response_model=DataQualityResponse)
def data_quality(
    limit: int = Query(default=200, ge=1, le=1000),
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(Excellent|Good|Fair|Poor)$"
    ),
    db: Session = Depends(get_db),
) -> DataQualityResponse:
    items = batch_facility_quality(db)
    counts = {"Excellent": 0, "Good": 0, "Fair": 0, "Poor": 0}
    for item in items:
        counts[item["data_status"]] = counts.get(item["data_status"], 0) + 1

    filtered = [item for item in items if not status_filter or item["data_status"] == status_filter]
    filtered.sort(key=lambda item: item["data_quality_score"])

    average = round(mean(item["data_quality_score"] for item in items), 2) if items else 0.0
    return DataQualityResponse(
        average_quality=average,
        facilities=[FacilityQuality(**item) for item in filtered[:limit]],
        counts=counts,
        disclaimer=DISCLAIMER,
    )


@router.get("/statistics", response_model=DataStatistics)
def statistics(db: Session = Depends(get_db)) -> DataStatistics:
    return DataStatistics(**data_statistics(db))
