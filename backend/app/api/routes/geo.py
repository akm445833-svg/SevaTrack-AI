"""Location search, read-only coverage and geography hierarchy endpoints."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.client_ip import rate_limit_key
from app.core.config import settings
from app.core.rate_limit import limiter
from app.database.session import get_db
from app.schemas.geo import (
    GeocodeResponse,
    GeocodeResult,
    GeoCoverageResponse,
    GeoHierarchyResponse,
)
from app.services import geo_service

router = APIRouter(prefix="/geo", tags=["Location"])


@router.get("/search", response_model=GeocodeResponse)
def search_places(
    request: Request,
    q: str = Query(..., min_length=2, max_length=120),
    limit: int = Query(5, ge=1, le=10),
) -> GeocodeResponse:
    if settings.rate_limit_enabled and settings.geocoding_rate_limit_per_minute > 0:
        allowed, _, retry_after = limiter.hit(
            f"geo:{rate_limit_key(request)}", settings.geocoding_rate_limit_per_minute
        )
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too many location searches. Please wait a moment and try again.",
                headers={"Retry-After": str(retry_after)},
            )

    try:
        results, cached = geo_service.search_places(q, limit)
    except geo_service.GeocodingDisabled as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except geo_service.GeocodingError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return GeocodeResponse(
        query=q,
        results=[GeocodeResult(**item) for item in results],
        cached=cached,
    )


@router.get("/coverage", response_model=GeoCoverageResponse)
def coverage(db: Session = Depends(get_db)) -> GeoCoverageResponse:
    """Aggregate stored facility coverage.

    Read-only: this endpoint never triggers an import, synchronisation or any
    write, so concurrent facility inserts cannot race with it.
    """
    payload, cached = geo_service.coverage(db)
    return GeoCoverageResponse(**payload, cached=cached)


@router.get("/hierarchy/states", response_model=GeoHierarchyResponse)
def hierarchy_states(db: Session = Depends(get_db)) -> GeoHierarchyResponse:
    """List states that contain stored facilities, with counts. Read-only."""
    payload, cached = geo_service.hierarchy_states(db)
    return GeoHierarchyResponse(**payload, cached=cached)


@router.get("/hierarchy/children", response_model=GeoHierarchyResponse)
def hierarchy_children(
    parent: str = Query(..., min_length=1, max_length=120),
    level: Literal["district", "city"] = Query(
        "district",
        description=(
            "Child level to return. 'district' expects a state name; 'city' "
            "expects a district name."
        ),
    ),
    db: Session = Depends(get_db),
) -> GeoHierarchyResponse:
    """List districts of a state or cities of a district. Read-only."""
    payload, cached = geo_service.hierarchy_children(db, parent, level)
    return GeoHierarchyResponse(**payload, cached=cached)
