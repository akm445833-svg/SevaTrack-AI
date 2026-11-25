"""OpenStreetMap Overpass preview and commit schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.imports import FacilityImportValues


class OsmBbox(BaseModel):
    south: float = Field(ge=-90, le=90)
    west: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)
    east: float = Field(ge=-180, le=180)


class OsmImportRequest(BaseModel):
    bbox: OsmBbox
    include: list[
        Literal[
            "hospital",
            "clinic",
            "bus_stop",
            "railway_station",
            "bus_stop_highway",
            "school",
            "college",
            "university",
            "public_toilet",
            "drinking_water",
            "parking",
            "shelter",
            "community_centre",
            "government_office",
            "police",
            "fire_station",
            "metro_station",
            "bus_route",
            "metro_route",
        ]
    ] = Field(
        default_factory=lambda: ["hospital", "clinic", "bus_stop", "railway_station"],
        min_length=1,
    )
    city: str | None = Field(default=None, min_length=2, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=80)


class OsmImportRow(BaseModel):
    external_id: str
    status: Literal["valid", "duplicate", "error"]
    errors: list[str] = Field(default_factory=list)
    duplicate_of: int | None = None
    duplicate_of_name: str | None = None
    values: FacilityImportValues | None = None


class OsmImportSummary(BaseModel):
    total: int
    accepted: int
    rejected: int
    duplicates: int


class OsmImportPreview(BaseModel):
    source_id: int
    source_name: str
    query: str
    fetched_at: datetime
    license_name: str | None = None
    license_url: str | None = None
    attribution: str | None = None
    summary: OsmImportSummary
    rows: list[OsmImportRow]


class OsmImportResult(BaseModel):
    source_id: int
    source_name: str
    data_origin: str
    summary: OsmImportSummary
    created_ids: list[int] = Field(default_factory=list)
    created_transport_records: int = 0
    created_hospital_profiles: int = 0
    rows: list[OsmImportRow] = Field(default_factory=list)


class OsmTileJobCreate(OsmImportRequest):
    """Create a resumable tiled import over a bounded area."""

    source_id: int = Field(ge=1)
    tile_degrees: float | None = Field(default=None, ge=0.01, le=0.5)
    max_attempts: int | None = Field(default=None, ge=1, le=10)


class OsmTileRunRequest(BaseModel):
    """One bounded slice of work: a tile cap and a wall-clock budget."""

    max_tiles: int = Field(default=5, ge=1, le=50)
    budget_seconds: float = Field(default=15.0, ge=0.1, le=120.0)
    use_map_api: bool = False


class OsmTileRetryRequest(BaseModel):
    """Retry every failed tile, or only the explicitly listed indices."""

    indices: list[int] | None = Field(default=None, max_length=400)


OsmTileStatus = Literal[
    "pending", "running", "succeeded", "failed", "skipped", "subdivided"
]


class OsmTileState(BaseModel):
    index: int
    south: float
    west: float
    north: float
    east: float
    status: OsmTileStatus
    attempts: int = 0
    created: int = 0
    duplicates: int = 0
    rejected: int = 0
    error: str | None = None
    duration_seconds: float | None = None


class OsmTileJobRead(BaseModel):
    job_id: str
    source_id: int
    status: Literal["pending", "running", "completed", "partial"]
    tile_degrees: float
    max_attempts: int
    total_tiles: int
    pending: int
    succeeded: int
    failed: int
    skipped: int
    created_facilities: int
    processed_this_run: int = 0
    remaining_tiles: int = 0
    exhausted_budget: bool = False
    tiles: list[OsmTileState] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
