"""Transport module: GTFS/railway imports and explicit live-unavailable states."""
from __future__ import annotations

import io
import zipfile

import pytest

from app.core.config import settings
from app.models import DataSource


def _authorized_source(db, name: str, source_type: str = "gtfs") -> DataSource:
    source = DataSource(
        name=name,
        kind="authorized_feed",
        provider=name,
        source_type=source_type,
        is_authorized=True,
        authorization_notes="Test fixture with recorded permission",
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def _gtfs_archive() -> bytes:
    files = {
        "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\n"
        "PMT,Pune Metro Transit,https://example.org,Asia/Kolkata\n",
        "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,PMT,7,Hadapsar to Swargate,3\n",
        "stops.txt": "stop_id,stop_code,stop_name,stop_lat,stop_lon\n"
        "S1,ST1,Hadapsar Bus Stand,18.5089,73.9260\n"
        "S2,ST2,Swargate Bus Stand,18.5018,73.8636\n",
        "trips.txt": "route_id,service_id,trip_id,trip_headsign,direction_id\n"
        "R1,WK,T1,Swargate,0\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "T1,08:00:00,08:00:00,S1,1\n"
        "T1,08:35:00,08:35:00,S2,2\n",
        "calendar.txt": (
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
            "start_date,end_date\n"
            "WK,1,1,1,1,1,0,0,20200101,20301231\n"
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_gtfs_preview_and_import(client, db, seeded, admin_headers):
    source = _authorized_source(db, "Pune Open GTFS")
    archive = _gtfs_archive()

    preview = client.post(
        f"/api/v1/admin/transport/data-sources/{source.id}/gtfs/preview",
        files={"file": ("pune.zip", archive, "application/zip")},
        headers=admin_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["summary"]["valid"] is True
    assert preview.json()["summary"]["routes"] == 1

    imported = client.post(
        f"/api/v1/admin/transport/data-sources/{source.id}/gtfs/import",
        files={"file": ("pune.zip", archive, "application/zip")},
        headers=admin_headers,
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["created_routes"] == 1
    assert imported.json()["created_stops"] == 2
    assert imported.json()["created_trips"] == 1

    routes = client.get("/api/v1/transport/routes")
    assert routes.status_code == 200, routes.text
    route = routes.json()["items"][0]
    assert route["short_name"] == "7"
    assert route["operator_name"] == "Pune Metro Transit"
    assert route["stops"][0]["stop_name"] == "Hadapsar Bus Stand"
    assert "published" in route["schedule_note"].lower()

    detail = client.get(f"/api/v1/transport/routes/{route['id']}")
    assert detail.status_code == 200
    assert detail.json()["trips"][0]["stop_times"][1]["stop_name"] == "Swargate Bus Stand"

    stops = client.get("/api/v1/transport/stops", params={"search": "Hadapsar"})
    assert stops.status_code == 200
    assert stops.json()[0]["data_source_name"] == "Pune Open GTFS"

    meta = client.get("/api/v1/transport/meta")
    assert meta.status_code == 200
    assert meta.json()["bus_routes"] == 1
    assert meta.json()["live"]["available"] is False
    assert "unavailable" in meta.json()["live"]["message"].lower()


def test_gtfs_import_requires_authorized_source(client, db, seeded, admin_headers):
    source = DataSource(name="Unverified Feed", kind="open_data", provider="Someone")
    db.add(source)
    db.commit()
    db.refresh(source)
    response = client.post(
        f"/api/v1/admin/transport/data-sources/{source.id}/gtfs/import",
        files={"file": ("pune.zip", _gtfs_archive(), "application/zip")},
        headers=admin_headers,
    )
    assert response.status_code == 403
    assert "authorised" in response.json()["detail"]


def test_railway_csv_import_and_train_detail(client, db, seeded, admin_headers):
    source = _authorized_source(db, "Railway Schedule Fixture", "open_government")
    csv_body = (
        "train_number,train_name,station_code,station_name,latitude,longitude,"
        "stop_sequence,arrival_time,departure_time,day_offset,platform\n"
        "11007,Deccan Express,PUNE,Pune Junction,18.5286,73.8742,1,,07:15,0,5\n"
        "11007,Deccan Express,MUMBAI,CSMT Mumbai,18.9402,72.8355,2,10:45,,0,8\n"
    ).encode()
    preview = client.post(
        f"/api/v1/admin/transport/data-sources/{source.id}/railway/preview",
        files={"file": ("railway.csv", csv_body, "text/csv")},
        headers=admin_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["summary"]["valid"] is True

    imported = client.post(
        f"/api/v1/admin/transport/data-sources/{source.id}/railway/import",
        files={"file": ("railway.csv", csv_body, "text/csv")},
        headers=admin_headers,
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["created_trains"] == 1
    assert imported.json()["created_stations"] == 2

    trains = client.get("/api/v1/transport/trains")
    assert trains.status_code == 200, trains.text
    train = trains.json()["items"][0]
    assert train["train_number"] == "11007"
    assert train["live"]["available"] is False
    assert len(train["stops"]) == 2

    detail = client.get(f"/api/v1/transport/trains/{train['id']}")
    assert detail.status_code == 200
    assert detail.json()["stops"][1]["station_name"] == "CSMT Mumbai"

    stations = client.get("/api/v1/transport/stations", params={"search": "Pune"})
    assert stations.status_code == 200
    assert stations.json()[0]["code"] == "PUNE"


def test_live_observation_is_refused_without_authorized_feed(
    client, seeded, admin_headers, monkeypatch
):
    monkeypatch.setattr(settings, "gtfs_realtime_url", "")
    monkeypatch.setattr(settings, "gtfs_realtime_api_key", "")
    response = client.post(
        "/api/v1/admin/transport/live/observations",
        json={
            "entity_type": "bus_vehicle",
            "entity_id": 1,
            "observed_at": "2026-01-01T08:00:00",
            "latitude": 18.5,
            "longitude": 73.8,
            "source": "Test feed",
        },
        headers=admin_headers,
    )
    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"].lower()


@pytest.mark.parametrize(
    "source_url",
    [
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://example.org/feed",
        "not-a-url",
    ],
)
def test_live_observation_rejects_non_http_source_url(
    client, seeded, admin_headers, source_url
):
    response = client.post(
        "/api/v1/admin/transport/live/observations",
        json={
            "entity_type": "bus_vehicle",
            "entity_id": 1,
            "observed_at": "2026-01-01T08:00:00",
            "source": "Test feed",
            "source_url": source_url,
        },
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert "source_url" in str(response.json())
