"""Resumable tiled OSM imports: checkpoints, budgets, retries and subdivision."""
from __future__ import annotations

import json

import pytest

from app.core.config import settings
from app.models import DataSource, Facility
from app.schemas.osm import OsmBbox, OsmImportRequest
from app.services import osm_import_service, osm_tile_import_service

CITY_BBOX = OsmBbox(south=18.50, west=73.84, north=18.60, east=73.94)
INCLUDE = ["hospital"]


@pytest.fixture()
def checkpoint_dir(tmp_path, monkeypatch):
    directory = tmp_path / "checkpoints"
    monkeypatch.setattr(settings, "osm_checkpoint_dir", str(directory))
    return directory


@pytest.fixture()
def source(db):
    from app.core.security import hash_password
    from app.models import User

    if db.query(User).count() == 0:
        db.add(
            User(
                name="Tile Import Admin",
                email="tile-admin@test.example.com",
                hashed_password=hash_password("TileAdminPass123"),
                role="admin",
            )
        )
        db.commit()
    item = DataSource(
        name="Resumable OSM Test Source",
        kind="open_data",
        provider="OpenStreetMap Foundation",
        source_type="openstreetmap",
        license_name="ODbL",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _request() -> OsmImportRequest:
    return OsmImportRequest(bbox=CITY_BBOX, include=INCLUDE, city="Pune", state="Maharashtra")


def _payload_for(request: OsmImportRequest) -> dict:
    bbox = request.bbox
    latitude = (bbox.south + bbox.north) / 2
    longitude = (bbox.west + bbox.east) / 2
    node_id = int(round(latitude * 1_000_000)) * 10_000 + int(round(longitude * 1_000_000))
    return {
        "version": 0.6,
        "elements": [
            {
                "type": "node",
                "id": node_id,
                "lat": latitude,
                "lon": longitude,
                "tags": {
                    "amenity": "hospital",
                    "name": f"Hospital {latitude:.4f},{longitude:.4f}",
                    "addr:city": "Pune",
                    "addr:state": "Maharashtra",
                },
            }
        ],
    }


def test_create_job_builds_bounded_checkpoint(source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.05
    )
    assert job["status"] == "pending"
    assert len(job["tiles"]) == 4
    assert all(tile["status"] == "pending" for tile in job["tiles"])
    path = checkpoint_dir / f"{job['job_id']}.json"
    assert path.exists()
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["job_id"] == job["job_id"]
    assert stored["source_id"] == source.id


def test_create_job_refuses_nationwide_extract(source, checkpoint_dir):
    huge = OsmImportRequest(
        bbox=OsmBbox(south=8.0, west=68.0, north=35.0, east=97.0),
        include=INCLUDE,
        city="India",
    )
    with pytest.raises(osm_tile_import_service.OsmTileError) as excinfo:
        osm_tile_import_service.create_job(source, huge)
    assert excinfo.value.status_code == 422
    assert "too large" in excinfo.value.detail.lower()


def test_run_job_resumes_across_bounded_requests(db, source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.05
    )
    job_id = job["job_id"]

    first = osm_tile_import_service.run_job(
        db, source, job_id, actor=_actor(db), max_tiles=1, fetch=_payload_for
    )
    assert first["processed_this_run"] == 1
    assert first["succeeded"] == 1
    assert first["pending"] == 3
    assert first["status"] == "pending"
    assert db.query(Facility).filter(Facility.data_source_id == source.id).count() == 1

    second = osm_tile_import_service.run_job(
        db, source, job_id, actor=_actor(db), max_tiles=10, fetch=_payload_for
    )
    assert second["processed_this_run"] == 3
    assert second["succeeded"] == 4
    assert second["pending"] == 0
    assert second["status"] == "completed"
    assert db.query(Facility).filter(Facility.data_source_id == source.id).count() == 4

    # A finished job is a no-op; its checkpoint survives a process restart.
    reloaded = osm_tile_import_service.load_job(job_id)
    assert reloaded["status"] == "completed"
    again = osm_tile_import_service.run_job(
        db, source, job_id, actor=_actor(db), max_tiles=10, fetch=_payload_for
    )
    assert again["processed_this_run"] == 0
    assert db.query(Facility).filter(Facility.data_source_id == source.id).count() == 4


def test_run_job_stops_at_time_budget(db, source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.05
    )
    ticks = iter(range(0, 1000, 5))

    result = osm_tile_import_service.run_job(
        db,
        source,
        job["job_id"],
        actor=_actor(db),
        max_tiles=10,
        budget_seconds=1.0,
        fetch=_payload_for,
        clock=lambda: float(next(ticks)),
    )
    assert result["processed_this_run"] == 1
    assert result["exhausted_budget"] is True
    assert result["pending"] == 3


def test_dense_tile_is_subdivided(db, source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.10
    )
    assert len(job["tiles"]) == 1

    def fetch(request: OsmImportRequest) -> dict:
        if request.bbox.north - request.bbox.south > 0.06:
            raise osm_import_service.OsmImportError(502, "OSM map API: too many nodes")
        return _payload_for(request)

    first = osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=1, fetch=fetch
    )
    assert first["skipped"] == 1
    assert first["pending"] == 4
    assert first["tiles"][0]["status"] == "subdivided"

    second = osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=10, fetch=fetch
    )
    assert second["succeeded"] == 4
    assert second["status"] == "completed"
    assert db.query(Facility).filter(Facility.data_source_id == source.id).count() == 4


def test_failed_tiles_require_explicit_retry(db, source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.05, max_attempts=2
    )

    def failing(request: OsmImportRequest) -> dict:
        raise RuntimeError("upstream failure")

    result = osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=10, fetch=failing
    )
    assert result["failed"] == 4
    assert result["status"] == "partial"
    assert all(tile["attempts"] == 2 for tile in result["tiles"])

    retried = osm_tile_import_service.retry_failed(job["job_id"], indices=[0])
    assert retried["failed"] == 3
    assert retried["pending"] == 1
    assert retried["tiles"][0]["status"] == "pending"
    assert retried["tiles"][0]["attempts"] == 0

    completed = osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=10, fetch=_payload_for
    )
    assert completed["succeeded"] == 1
    assert completed["failed"] == 3
    assert completed["status"] == "partial"


def test_resumed_commit_is_idempotent(db, source, checkpoint_dir):
    job = osm_tile_import_service.create_job(
        source, _request(), tile_degrees=0.05
    )
    osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=10, fetch=_payload_for
    )
    before = db.query(Facility).filter(Facility.data_source_id == source.id).count()
    assert before == 4

    # Simulate a crash between committing a tile and saving its checkpoint.
    stored = osm_tile_import_service.load_job(job["job_id"])
    stored["tiles"][0]["status"] = "pending"
    osm_tile_import_service._save(stored)

    resumed = osm_tile_import_service.run_job(
        db, source, job["job_id"], actor=_actor(db), max_tiles=10, fetch=_payload_for
    )
    assert resumed["succeeded"] == 4
    after = db.query(Facility).filter(Facility.data_source_id == source.id).count()
    assert after == before
    tile = next(item for item in resumed["tiles"] if item["index"] == 0)
    assert tile["created"] == 0
    assert tile["duplicates"] == 1


def test_tile_job_endpoints(client, db, source, checkpoint_dir, admin_headers):
    payload = {
        "source_id": source.id,
        "bbox": CITY_BBOX.model_dump(),
        "include": INCLUDE,
        "city": "Pune",
        "state": "Maharashtra",
        "tile_degrees": 0.05,
    }
    created = client.post(
        "/api/v1/admin/osm/tile-jobs", json=payload, headers=admin_headers
    )
    assert created.status_code == 201
    job_id = created.json()["job_id"]
    assert created.json()["pending"] == 4

    listed = client.get("/api/v1/admin/osm/tile-jobs", headers=admin_headers)
    assert listed.status_code == 200
    assert [item["job_id"] for item in listed.json()] == [job_id]

    fetched = client.get(
        f"/api/v1/admin/osm/tile-jobs/{job_id}", headers=admin_headers
    )
    assert fetched.status_code == 200

    retried = client.post(
        f"/api/v1/admin/osm/tile-jobs/{job_id}/retry",
        json={"indices": [0]},
        headers=admin_headers,
    )
    assert retried.status_code == 200
    assert retried.json()["pending"] == 4

    missing = client.get(
        "/api/v1/admin/osm/tile-jobs/" + "0" * 32, headers=admin_headers
    )
    assert missing.status_code == 404


def _actor(db):
    from app.models import User

    actor = db.query(User).first()
    if actor is None:
        raise AssertionError("test database has no user")
    return actor
