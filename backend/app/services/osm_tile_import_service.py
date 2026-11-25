"""Resumable, bounded OpenStreetMap tile imports.

A tile job divides a small administrative area into fixed-size tiles and stores
its progress in a JSON checkpoint on the server. Each run processes only a
bounded number of tiles inside a wall-clock budget, so a request can stop cleanly
when the platform or a browser times out and the next request resumes exactly
where the previous one stopped.

Safety properties:

* a nationwide extract is refused by area and tile-count limits;
* every tile is committed through the existing preview/commit path, so
  ``(data_source_id, external_id)`` provenance and idempotency are preserved;
* dense tiles are subdivided instead of being abandoned;
* failed tiles are recorded and retried only on an explicit retry request.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DataSource, User
from app.schemas.osm import OsmBbox, OsmImportRequest
from app.services import osm_import_service
from app.utils.dates import utcnow

_JOB_ID_PATTERN = re.compile(r"^[a-f0-9]{32}$")
_DENSE_MARKERS = (
    "too many nodes",
    "node limit",
    "response too large",
    "maxsize",
    "out of memory",
    "timed out",
    "timeout",
    "gateway timeout",
)
_job_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


class OsmTileError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _checkpoint_dir() -> Path:
    directory = Path(settings.osm_checkpoint_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _checkpoint_path(job_id: str) -> Path:
    if not _JOB_ID_PATTERN.match(job_id or ""):
        raise OsmTileError(404, "Import job was not found")
    return _checkpoint_dir() / f"{job_id}.json"


def _lock_for(job_id: str) -> threading.Lock:
    with _locks_guard:
        return _job_locks.setdefault(job_id, threading.Lock())


def _save(job: dict) -> None:
    job["updated_at"] = utcnow().isoformat()
    path = _checkpoint_path(job["job_id"])
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(job, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def load_job(job_id: str) -> dict:
    path = _checkpoint_path(job_id)
    if not path.exists():
        raise OsmTileError(404, "Import job was not found")
    try:
        job = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OsmTileError(500, "Import checkpoint could not be read") from exc
    if not isinstance(job, dict) or job.get("job_id") != job_id:
        raise OsmTileError(500, "Import checkpoint is invalid")
    return job


def list_jobs() -> list[dict]:
    jobs: list[dict] = []
    for path in _checkpoint_dir().glob("*.json"):
        if not _JOB_ID_PATTERN.match(path.stem):
            continue
        try:
            job = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(job, dict) and job.get("job_id") == path.stem:
            jobs.append(job)
    jobs.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
    return jobs


def _tile_bounds(bbox: OsmBbox, tile_degrees: float) -> list[dict]:
    tiles: list[dict] = []
    latitude = bbox.south
    while latitude < bbox.north - 1e-9:
        north = min(latitude + tile_degrees, bbox.north)
        longitude = bbox.west
        while longitude < bbox.east - 1e-9:
            east = min(longitude + tile_degrees, bbox.east)
            tiles.append(
                {
                    "index": len(tiles),
                    "south": round(latitude, 6),
                    "west": round(longitude, 6),
                    "north": round(north, 6),
                    "east": round(east, 6),
                    "status": "pending",
                    "attempts": 0,
                    "created": 0,
                    "duplicates": 0,
                    "rejected": 0,
                    "error": None,
                    "duration_seconds": None,
                }
            )
            longitude = east
        latitude = north
    return tiles


def _request_from_job(job: dict, tile: dict) -> OsmImportRequest:
    return OsmImportRequest(
        bbox=OsmBbox(
            south=tile["south"],
            west=tile["west"],
            north=tile["north"],
            east=tile["east"],
        ),
        include=job["include"],
        city=job.get("city"),
        district=job.get("district"),
        state=job.get("state"),
    )


def create_job(
    source: DataSource,
    request: OsmImportRequest,
    *,
    tile_degrees: float | None = None,
    max_attempts: int | None = None,
    job_id: str | None = None,
) -> dict:
    bbox = request.bbox
    if bbox.south >= bbox.north or bbox.west >= bbox.east:
        raise OsmTileError(422, "Bounding box must have south < north and west < east")
    area = (bbox.north - bbox.south) * (bbox.east - bbox.west)
    if area > settings.osm_tile_max_area_square_degrees:
        raise OsmTileError(
            422,
            "The requested area is too large for a resumable import "
            f"({area:.2f} square degrees; maximum "
            f"{settings.osm_tile_max_area_square_degrees:.2f}). Split it into "
            "city-sized imports.",
        )
    degrees = tile_degrees or settings.osm_tile_default_degrees
    degrees = max(settings.osm_tile_min_degrees, min(degrees, settings.osm_tile_max_degrees))
    tiles = _tile_bounds(bbox, degrees)
    if len(tiles) > settings.osm_tile_max_total:
        raise OsmTileError(
            422,
            f"The request would create {len(tiles)} tiles; the maximum is "
            f"{settings.osm_tile_max_total}. Use a larger tile size or a smaller area.",
        )

    if job_id is None:
        job_id = secrets.token_hex(16)
    elif not _JOB_ID_PATTERN.match(job_id):
        raise OsmTileError(422, "job_id must be 32 lowercase hexadecimal characters")
    path = _checkpoint_path(job_id)
    if path.exists():
        raise OsmTileError(409, "An import job with this id already exists")

    now = utcnow().isoformat()
    job = {
        "job_id": job_id,
        "source_id": source.id,
        "status": "pending",
        "tile_degrees": degrees,
        "max_attempts": max_attempts or settings.osm_tile_max_attempts,
        "include": list(request.include),
        "city": request.city,
        "district": request.district,
        "state": request.state,
        "bbox": bbox.model_dump(),
        "tiles": tiles,
        "created_at": now,
        "updated_at": now,
    }
    _save(job)
    return job


def _counts(job: dict) -> dict:
    tiles = job.get("tiles", [])
    statuses = [tile.get("status") for tile in tiles]
    return {
        "total_tiles": len(tiles),
        "pending": statuses.count("pending") + statuses.count("running"),
        "succeeded": statuses.count("succeeded"),
        "failed": statuses.count("failed"),
        "skipped": statuses.count("skipped") + statuses.count("subdivided"),
        "created_facilities": sum(int(tile.get("created") or 0) for tile in tiles),
    }


def job_read(job: dict, **extra) -> dict:
    counts = _counts(job)
    counts.update(extra)
    return {
        "job_id": job["job_id"],
        "source_id": job["source_id"],
        "status": job["status"],
        "tile_degrees": job["tile_degrees"],
        "max_attempts": job["max_attempts"],
        **counts,
        "tiles": job["tiles"],
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }


def _is_dense_error(exc: Exception) -> bool:
    if not isinstance(exc, osm_import_service.OsmImportError):
        return False
    message = f"{exc.detail} {exc}".lower()
    return any(marker in message for marker in _DENSE_MARKERS)


def _subdivide(job: dict, tile: dict) -> bool:
    """Replace a dense tile with four smaller pending tiles when possible."""
    half = (tile["north"] - tile["south"]) / 2
    width_half = (tile["east"] - tile["west"]) / 2
    child_degrees = max(half, width_half)
    if child_degrees < settings.osm_tile_min_degrees:
        return False
    if len(job["tiles"]) + 4 > settings.osm_tile_max_total:
        return False
    mid_lat = (tile["south"] + tile["north"]) / 2
    mid_lon = (tile["west"] + tile["east"]) / 2
    boxes = (
        (tile["south"], tile["west"], mid_lat, mid_lon),
        (tile["south"], mid_lon, mid_lat, tile["east"]),
        (mid_lat, tile["west"], tile["north"], mid_lon),
        (mid_lat, mid_lon, tile["north"], tile["east"]),
    )
    for south, west, north, east in boxes:
        job["tiles"].append(
            {
                "index": len(job["tiles"]),
                "south": round(south, 6),
                "west": round(west, 6),
                "north": round(north, 6),
                "east": round(east, 6),
                "status": "pending",
                "attempts": 0,
                "created": 0,
                "duplicates": 0,
                "rejected": 0,
                "error": None,
                "duration_seconds": None,
            }
        )
    tile["status"] = "subdivided"
    tile["error"] = "Tile was too dense; split into four smaller tiles"
    return True


def run_job(
    db: Session,
    source: DataSource,
    job_id: str,
    *,
    actor: User,
    max_tiles: int | None = None,
    budget_seconds: float | None = None,
    fetch: Callable[[OsmImportRequest], dict] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> dict:
    """Process a bounded slice of pending tiles and persist the checkpoint."""
    with _lock_for(job_id):
        job = load_job(job_id)
        if job["source_id"] != source.id:
            raise OsmTileError(409, "Import job belongs to a different data source")

        tile_cap = max_tiles or settings.osm_tile_max_per_request
        tile_cap = max(1, min(tile_cap, settings.osm_tile_max_per_request))
        budget = budget_seconds or settings.osm_tile_request_budget_seconds
        budget = max(0.1, min(budget, 120.0))
        started = clock()
        processed = 0
        exhausted_budget = False

        job["status"] = "running"
        while processed < tile_cap:
            pending = [
                tile
                for tile in job["tiles"]
                if tile["status"] == "pending"
                and int(tile.get("attempts") or 0) < int(job["max_attempts"])
            ]
            if not pending:
                break
            if processed and clock() - started >= budget:
                exhausted_budget = True
                break
            tile = pending[0]
            request = _request_from_job(job, tile)
            tile["status"] = "running"
            tile["attempts"] = int(tile.get("attempts") or 0) + 1
            tile_started = clock()
            try:
                result = osm_import_service.commit_osm(
                    db,
                    source,
                    request,
                    actor=actor,
                    fetch=(
                        (lambda query, current=request: fetch(current))
                        if fetch is not None
                        else None
                    ),
                )
            except Exception as exc:  # noqa: BLE001 - recorded per tile
                db.rollback()
                tile["duration_seconds"] = round(clock() - tile_started, 3)
                tile["error"] = str(getattr(exc, "detail", exc))[:500]
                if _is_dense_error(exc) and _subdivide(job, tile):
                    processed += 1
                    continue
                if tile["attempts"] >= int(job["max_attempts"]):
                    tile["status"] = "failed"
                else:
                    tile["status"] = "pending"
                processed += 1
                continue

            summary = result["summary"]
            tile["status"] = "succeeded"
            tile["created"] = int(summary.get("accepted") or 0)
            tile["duplicates"] = int(summary.get("duplicates") or 0)
            tile["rejected"] = int(summary.get("rejected") or 0)
            tile["error"] = None
            tile["duration_seconds"] = round(clock() - tile_started, 3)
            processed += 1

        counts = _counts(job)
        if counts["pending"]:
            job["status"] = "pending"
        elif counts["failed"]:
            job["status"] = "partial"
        else:
            job["status"] = "completed"
        _save(job)
        return job_read(
            job,
            processed_this_run=processed,
            remaining_tiles=counts["pending"],
            exhausted_budget=exhausted_budget,
        )


def retry_failed(
    job_id: str, *, indices: list[int] | None = None
) -> dict:
    """Explicitly requeue failed tiles, resetting their attempt counter."""
    with _lock_for(job_id):
        job = load_job(job_id)
        wanted = set(indices) if indices is not None else None
        requeued = 0
        for tile in job["tiles"]:
            if tile["status"] != "failed":
                continue
            if wanted is not None and tile["index"] not in wanted:
                continue
            tile["status"] = "pending"
            tile["attempts"] = 0
            tile["error"] = None
            requeued += 1
        if job["status"] == "partial" and requeued:
            job["status"] = "pending"
        _save(job)
        return job_read(job, processed_this_run=0, remaining_tiles=_counts(job)["pending"])
