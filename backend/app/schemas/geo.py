"""Location-search, coverage and geography-hierarchy response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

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


class GeoCoverageCity(BaseModel):
    state: str
    district: str
    city: str
    facility_count: int = Field(ge=0)
    locality_count: int = Field(ge=0)
    postal_code_count: int = Field(ge=0)
    verified_count: int = Field(ge=0)
    unverified_count: int = Field(ge=0)


class GeoCoverageResponse(BaseModel):
    total_facilities: int = Field(ge=0)
    total_states: int = Field(ge=0)
    total_districts: int = Field(ge=0)
    total_cities: int = Field(ge=0)
    with_locality: int = Field(ge=0)
    with_postal_code: int = Field(ge=0)
    cities: list[GeoCoverageCity]
    generated_at: datetime
    cached: bool = False
    note: str = (
        "Counts are aggregated read-only from stored facility records. Missing "
        "locality or PIN values are shown as absent, never inferred from a city."
    )


GeoHierarchyLevel = Literal["state", "district", "city"]


class GeoHierarchyNode(BaseModel):
    name: str
    level: GeoHierarchyLevel
    facility_count: int = Field(ge=0)


class GeoHierarchyResponse(BaseModel):
    level: GeoHierarchyLevel
    parent: str | None = None
    nodes: list[GeoHierarchyNode]
    generated_at: datetime
    cached: bool = False
