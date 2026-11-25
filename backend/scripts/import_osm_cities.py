"""Import bounded OSM extracts into an explicitly disposable SQLite database."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse

CITIES = {
    "Lucknow": (26.72, 80.78, 27.02, 81.10, "Uttar Pradesh"),
    "Delhi": (28.40, 76.84, 28.88, 77.35, "Delhi"),
    "Mumbai": (18.89, 72.77, 19.28, 73.03, "Maharashtra"),
    "Pune": (18.38, 73.68, 18.68, 74.02, "Maharashtra"),
    "Bengaluru": (12.83, 77.44, 13.14, 77.72, "Karnataka"),
    "Hyderabad": (17.20, 78.20, 17.60, 78.75, "Telangana"),
    "Chennai": (12.90, 80.16, 13.20, 80.32, "Tamil Nadu"),
    "Kolkata": (22.42, 88.20, 22.70, 88.47, "West Bengal"),
}
CIVIC = [
    "hospital", "clinic", "school", "college", "university", "public_toilet",
    "drinking_water", "parking", "shelter", "community_centre",
    "government_office", "police", "fire_station", "metro_station", "railway_station",
]
STOPS = ["bus_stop", "bus_stop_highway"]
ROUTES = ["bus_route", "metro_route"]
SOURCE = {
    "name": "OpenStreetMap (Overpass API)",
    "kind": "open_data",
    "provider": "OpenStreetMap Foundation",
    "source_type": "openstreetmap",
    "homepage_url": "https://www.openstreetmap.org",
    "license_name": "Open Database License (ODbL) 1.0",
    "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
    "attribution": "© OpenStreetMap contributors",
    "api_endpoint": "https://overpass-api.de/api/interpreter",
    "terms_notes": "Attribution required; imported records remain unverified.",
}


def sqlite_path(database_url: str) -> Path:
    parsed = urlparse(database_url)
    if parsed.scheme != "sqlite" or parsed.netloc not in {"", "localhost"}:
        raise SystemExit("Refusing non-SQLite database; this tool only accepts a local disposable database.")
    raw = parsed.path
    if raw in {"", "/:memory:"}:
        raise SystemExit("Refusing in-memory or empty database; provide a disposable .sqlite file.")
    path = Path(raw.lstrip("/") if os.name == "nt" else raw).resolve()
    if path.suffix.lower() not in {".sqlite", ".sqlite3", ".db"}:
        raise SystemExit("Refusing database path without a .sqlite, .sqlite3 or .db suffix.")
    if path.name.startswith("."):
        raise SystemExit("Refusing hidden database path.")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="Explicit disposable SQLite file path")
    parser.add_argument("--commit", action="store_true", help="Write validated rows; without this flag only fetch/count")
    parser.add_argument("--cities", nargs="+", choices=sorted(CITIES), default=sorted(CITIES))
    parser.add_argument("--map-api", action="store_true", help="Use OSM's official bounded map API instead of Overpass")
    parser.add_argument("--bbox-degrees", type=float, default=0.06, help="Width of each central-city extract; maximum 0.5")
    parser.add_argument("--report", default="backend/scripts/osm_import_report.json")
    parser.add_argument(
        "--tile-jobs",
        action="store_true",
        help="Use the resumable tiled importer with server-side checkpoints",
    )
    parser.add_argument(
        "--checkpoint-dir",
        default=None,
        help="Checkpoint directory for --tile-jobs (default: <database dir>/osm-checkpoints)",
    )
    parser.add_argument(
        "--tile-degrees",
        type=float,
        default=0.10,
        help="Tile size in degrees for --tile-jobs (0.01 to 0.5)",
    )
    parser.add_argument(
        "--max-tiles-per-request",
        type=int,
        default=20,
        help="Tile cap for each resumable import slice",
    )
    parser.add_argument(
        "--budget-seconds",
        type=float,
        default=20.0,
        help="Wall-clock budget for each resumable import slice",
    )
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Explicitly requeue failed tiles before resuming a --tile-jobs run",
    )
    args = parser.parse_args()
    if not 0.005 <= args.bbox_degrees <= 0.5:
        raise SystemExit("--bbox-degrees must be between 0.005 and 0.5")
    if args.tile_jobs and not args.commit:
        raise SystemExit("--tile-jobs requires --commit; previews never write")
    if not 0.01 <= args.tile_degrees <= 0.5:
        raise SystemExit("--tile-degrees must be between 0.01 and 0.5")
    if not 1 <= args.max_tiles_per_request <= 50:
        raise SystemExit("--max-tiles-per-request must be between 1 and 50")
    if not 1 <= args.budget_seconds <= 120:
        raise SystemExit("--budget-seconds must be between 1 and 120")
    requested_path = sqlite_path(f"sqlite:///{args.database}")
    preview_tmp = TemporaryDirectory(prefix="sevatrack-osm-preview-") if not args.commit else None
    path = Path(preview_tmp.name) / requested_path.name if preview_tmp else requested_path
    path.parent.mkdir(parents=True, exist_ok=True)
    database_url = f"sqlite:///{path.as_posix()}"
    checkpoint_dir = (
        Path(args.checkpoint_dir).resolve()
        if args.checkpoint_dir
        else requested_path.parent / "osm-checkpoints"
    )
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    os.environ["DATABASE_URL"] = database_url
    os.environ["OSM_CHECKPOINT_DIR"] = str(checkpoint_dir)
    os.environ["OSM_TILE_DEFAULT_DEGREES"] = str(args.tile_degrees)
    os.environ["OSM_TILE_MAX_PER_REQUEST"] = str(args.max_tiles_per_request)
    os.environ["OSM_TILE_REQUEST_BUDGET_SECONDS"] = str(args.budget_seconds)
    os.environ["ENVIRONMENT"] = "development"
    os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
    os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(24)
    os.environ["OSM_OVERPASS_URL"] = "https://overpass-api.de/api/interpreter"
    for proxy_name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        os.environ.pop(proxy_name, None)

    from sqlalchemy import inspect, text
    from alembic import command
    from alembic.config import Config
    from app.database.session import SessionLocal, engine
    from app.models import DataSource, User
    from app.schemas.osm import OsmBbox, OsmImportRequest
    from app.services import data_source_service, osm_import_service, osm_tile_import_service
    from app.core.security import hash_password
    from app.core.config import settings

    if args.map_api:
        settings.osm_max_preview_rows = 5000

    config = Config("backend/alembic.ini")
    config.set_main_option("script_location", "backend/alembic")
    config.set_main_option("sqlalchemy.url", database_url)
    if path.exists() and path.stat().st_size and "_osm_import_guard" not in inspect(SessionLocal.kw["bind"]).get_table_names():
        raise SystemExit("Refusing existing database without the local importer guard table.")
    command.upgrade(config, "head")
    with SessionLocal() as guard_db:
        guard_db.execute(text("CREATE TABLE IF NOT EXISTS _osm_import_guard (id INTEGER PRIMARY KEY CHECK (id = 1))"))
        guard_db.execute(text("INSERT OR IGNORE INTO _osm_import_guard (id) VALUES (1)"))
        guard_db.commit()

    source_metadata = dict(SOURCE)
    if args.map_api:
        source_metadata.update(
            name="OpenStreetMap (official map API)",
            api_endpoint="https://api.openstreetmap.org/api/0.6/map.json",
            terms_notes="Bounded central-city extracts; ODbL attribution required; records remain unverified.",
        )
    report = {
        "database": str(requested_path),
        "persistent_write": args.commit,
        "mode": "commit" if args.commit else "preview",
        "source": source_metadata,
        "cities": {},
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with SessionLocal() as db:
        actor = db.query(User).filter(User.email == "osm-import@localhost.invalid").one_or_none()
        if actor is None:
            actor = User(name="Local OSM Importer", email="osm-import@localhost.invalid", hashed_password=hash_password(secrets.token_urlsafe(32)), role="admin")
            db.add(actor)
            db.commit()
            db.refresh(actor)
        source = db.query(DataSource).filter(DataSource.name == source_metadata["name"]).one_or_none()
        if source is None:
            source_id = data_source_service.create_source(db, source_metadata, actor=actor)["id"]
            source = db.get(DataSource, source_id)
        from app.models import Facility

        for city in args.cities:
            south, west, north, east, state = CITIES[city]
            mid_lat, mid_lon = (south + north) / 2, (west + east) / 2
            half = args.bbox_degrees / 2
            before_count = db.query(Facility).filter(Facility.data_source_id == source.id, Facility.city == city).count()
            city_report = []
            if args.tile_jobs:
                include = [*CIVIC, *STOPS, *ROUTES]
                key = json.dumps(
                    {
                        "source_id": source.id,
                        "city": city,
                        "bbox": [south, west, north, east],
                        "include": include,
                    },
                    sort_keys=True,
                )
                job_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
                try:
                    job = osm_tile_import_service.load_job(job_id)
                    print(json.dumps({"city": city, "job_id": job_id, "resumed": True}), flush=True)
                except osm_tile_import_service.OsmTileError:
                    request = OsmImportRequest(
                        bbox=OsmBbox(south=south, west=west, north=north, east=east),
                        include=include,
                        city=city,
                        state=state,
                    )
                    job = osm_tile_import_service.create_job(
                        source,
                        request,
                        tile_degrees=args.tile_degrees,
                        job_id=job_id,
                    )
                    print(json.dumps({"city": city, "job_id": job_id, "resumed": False, "tiles": len(job["tiles"])}), flush=True)
                if args.retry_failed:
                    osm_tile_import_service.retry_failed(job_id)
                slices = 0
                while True:
                    started = time.monotonic()
                    result = osm_tile_import_service.run_job(
                        db,
                        source,
                        job_id,
                        actor=actor,
                        max_tiles=args.max_tiles_per_request,
                        budget_seconds=args.budget_seconds,
                        fetch=osm_import_service.fetch_osm_map if args.map_api else None,
                    )
                    slices += 1
                    item = {
                        "batch": f"tile-slice-{slices}",
                        "status": result["status"],
                        "job_id": job_id,
                        "summary": {
                            "total": result["total_tiles"],
                            "accepted": result["created_facilities"],
                            "duplicates": sum(tile["duplicates"] for tile in result["tiles"]),
                            "rejected": sum(tile["rejected"] for tile in result["tiles"]),
                        },
                        "tiles": {
                            "succeeded": result["succeeded"],
                            "failed": result["failed"],
                            "pending": result["pending"],
                            "skipped": result["skipped"],
                        },
                        "processed_this_run": result["processed_this_run"],
                        "exhausted_budget": result["exhausted_budget"],
                        "duration_seconds": round(time.monotonic() - started, 2),
                    }
                    city_report.append(item)
                    print(json.dumps({"city": city, **item}), flush=True)
                    if result["pending"] == 0 or result["processed_this_run"] == 0:
                        break
                    time.sleep(1.1)
                bounding_box = (south, west, north, east)
            else:
                if args.map_api:
                    batches = [("central-extract", (mid_lat - half, mid_lon - half, mid_lat + half, mid_lon + half), [*CIVIC, *STOPS, *ROUTES])]
                else:
                    boxes = [(south, west, mid_lat, mid_lon), (south, mid_lon, mid_lat, east), (mid_lat, west, north, mid_lon), (mid_lat, mid_lon, north, east)]
                    batches = [(f"civic-{index + 1}", box, CIVIC) for index, box in enumerate(boxes)]
                    batches += [("stops", (south, west, north, east), STOPS), ("routes", (south, west, north, east), ROUTES)]
                for label, box, include in batches:
                    request = OsmImportRequest(bbox=OsmBbox(south=box[0], west=box[1], north=box[2], east=box[3]), include=include, city=city, state=state)
                    started = time.monotonic()
                    try:
                        fetch = (lambda query, current=request: osm_import_service.fetch_osm_map(current)) if args.map_api else None
                        if args.commit:
                            result = osm_import_service.commit_osm(db, source, request, actor=actor, fetch=fetch)
                            item = {"batch": label, "status": "succeeded", "summary": result["summary"], "transport_records": result["created_transport_records"], "hospital_profiles": result["created_hospital_profiles"]}
                        else:
                            payload = fetch(None) if fetch else osm_import_service.fetch_overpass(osm_import_service.build_query(request))
                            rows, _ = osm_import_service._preview_rows(db, source, request, payload)
                            item = {"batch": label, "status": "preview", "summary": osm_import_service._summary(rows)}
                    except Exception as exc:
                        item = {"batch": label, "status": "failed", "error": str(exc)}
                    item["duration_seconds"] = round(time.monotonic() - started, 2)
                    city_report.append(item)
                    print(json.dumps({"city": city, **item}), flush=True)
                    time.sleep(1.1)
                bounding_box = batches[0][1]
            report["cities"][city] = {
                "batches": city_report,
                "records_before": before_count,
                "records_after": db.query(Facility).filter(Facility.data_source_id == source.id, Facility.city == city).count(),
                "bounding_box": bounding_box,
            }
            Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    failures = sum(
        item["status"] == "failed"
        or bool(item.get("tiles", {}).get("failed"))
        for city_report in report["cities"].values()
        for item in city_report["batches"]
    )
    print(json.dumps({"finished": True, "failed_batches": failures, "report": args.report}))
    if preview_tmp:
        engine.dispose()
        preview_tmp.cleanup()
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
