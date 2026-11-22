"""Location-search response schemas."""
from __future__ import annotations

from pydantic import BaseModel, Field


class GeocodeResult(BaseModel):
    display_name: str
    name: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    category: str | None = None
    place_type: str | None = None
    city: str | None = None
    district: str | None = None
    state: str | None = None
    importance: float | None = None


class GeocodeResponse(BaseModel):
    query: str
    results: list[GeocodeResult]
    cached: bool = False
