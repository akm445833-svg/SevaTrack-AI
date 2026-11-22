"""Location search through a configurable geocoding provider."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.config import settings
from app.core.rate_limit import limiter
from app.schemas.geo import GeocodeResponse, GeocodeResult
from app.services import geo_service

router = APIRouter(prefix="/geo", tags=["Location"])


@router.get("/search", response_model=GeocodeResponse)
def search_places(
    request: Request,
    q: str = Query(..., min_length=2, max_length=120),
    limit: int = Query(5, ge=1, le=10),
) -> GeocodeResponse:
    if settings.rate_limit_enabled and settings.geocoding_rate_limit_per_minute > 0:
        client = request.client.host if request.client else "unknown"
        allowed, _, retry_after = limiter.hit(
            f"geo:{client}", settings.geocoding_rate_limit_per_minute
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
