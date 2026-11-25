"""OpenStreetMap Overpass importer with explicit preview and commit.

Nothing is written to the database until an administrator confirms a commit.
Every imported facility keeps its OSM object id and the source registry row, so
re-imports deduplicate on (data_source_id, external_id) instead of guessing
from names.
"""
from __future__ import annotations

import math
import re
import time
from urllib.parse import urlparse

import httpx
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    BusRoute,
    BusStop,
    DataSource,
    Facility,
    Hospital,
    RailwayStation,
    RouteStop,
    User,
)
from app.schemas.osm import OsmImportRequest
from app.services import audit_service, import_history_service
from app.utils.dates import utcnow

# include-key -> (overpass tag key, tag value, facility type, service domain)
AMENITY_TARGETS: dict[str, tuple[str, str, str, str]] = {
    "hospital": ("amenity", "hospital", "Hospital", "healthcare"),
    "clinic": ("amenity", "clinic", "Clinic", "healthcare"),
    "bus_stop": ("amenity", "bus_station", "Bus Stop", "transport"),
    "railway_station": ("railway", "station", "Railway Station", "transport"),
    "bus_stop_highway": ("highway", "bus_stop", "Bus Stop", "transport"),
    "school": ("amenity", "school", "School", "public_facilities"),
    "college": ("amenity", "college", "College", "public_facilities"),
    "university": ("amenity", "university", "University", "public_facilities"),
    "public_toilet": ("amenity", "toilets", "Public Toilet", "public_facilities"),
    "drinking_water": (
        "amenity",
        "drinking_water",
        "Drinking Water Facility",
        "public_facilities",
    ),
    "parking": ("amenity", "parking", "Public Parking", "public_facilities"),
    "shelter": ("amenity", "shelter", "Public Shelter", "public_facilities"),
    "community_centre": (
        "amenity",
        "community_centre",
        "Community Centre",
        "public_facilities",
    ),
    "government_office": (
        "office",
        "government",
        "Government Office",
        "public_facilities",
    ),
    "police": ("amenity", "police", "Police Station", "public_facilities"),
    "fire_station": ("amenity", "fire_station", "Fire Station", "public_facilities"),
    "metro_station": ("station", "subway", "Metro Station", "transport"),
    "bus_route": ("route", "bus", "Bus Route", "transport"),
    "metro_route": ("route", "metro", "Metro Route", "transport"),
}
TRANSPORT_STOPS = {"bus_stop", "bus_stop_highway", "metro_station", "railway_station"}
TRANSPORT_ROUTES = {"bus_route", "metro_route"}
MAX_NAME = 200
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Only an explicit six-digit Indian PIN is stored. City-level or vague
# postcodes are discarded rather than promoted into an authoritative field.
PIN_PATTERN = re.compile(r"^[1-9][0-9]{5}$")


class OsmImportError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class _Row:
    def __init__(self, external_id: str) -> None:
        self.external_id = external_id
        self.status = "valid"
        self.errors: list[str] = []
        self.duplicate_of: int | None = None
        self.duplicate_of_name: str | None = None
        self.values: dict | None = None
        self.contacts: dict[str, str | None] = {}
        self.target: str | None = None
        self.tags: dict = {}
        self.route_members: list[str] = []

    def as_payload(self) -> dict:
        return {
            "external_id": self.external_id,
            "status": self.status,
            "errors": self.errors,
            "duplicate_of": self.duplicate_of,
            "duplicate_of_name": self.duplicate_of_name,
            "values": self.values,
        }


def build_query(request: OsmImportRequest) -> str:
    bbox = request.bbox
    if bbox.south >= bbox.north or bbox.west >= bbox.east:
        raise OsmImportError(
            422, "Bounding box must have south < north and west < east"
        )
    bounds = f"{bbox.south},{bbox.west},{bbox.north},{bbox.east}"
    clauses = []
    for item in request.include:
        key, value, _, _ = AMENITY_TARGETS[item]
        if item == "railway_station":
            clauses.append(
                f'  nwr["railway"="station"]["station"!="subway"]({bounds});'
            )
        else:
            clauses.append(f'  nwr["{key}"="{value}"]({bounds});')
    body = "\n".join(clauses)
    return f"[out:json][timeout:25];\n(\n{body}\n);\nout body geom;"


def fetch_osm_map(request: OsmImportRequest, *, url: str | None = None) -> dict:
    """Fetch a bounded extract from OSM's official map API when Overpass is unavailable."""
    bbox = request.bbox
    if (bbox.north - bbox.south) * (bbox.east - bbox.west) > 0.25:
        raise OsmImportError(422, "The official OSM map API accepts bounding boxes up to 0.25 square degrees")

    def fetch_box(south: float, west: float, north: float, east: float, depth: int = 0) -> list[dict]:
        for attempt in range(4):
            try:
                response = httpx.get(
                    url or "https://api.openstreetmap.org/api/0.6/map.json",
                    params={"bbox": f"{west:.6f},{south:.6f},{east:.6f},{north:.6f}"},
                    timeout=max(settings.osm_timeout_seconds, 60.0),
                    headers={"User-Agent": settings.osm_user_agent},
                )
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < 3:
                        retry_after = response.headers.get("Retry-After", "")
                        delay = float(retry_after) if retry_after.isdigit() else 5 * 2**attempt
                        time.sleep(min(delay, 60.0))
                        continue
                response.raise_for_status()
                payload = response.json()
                break
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 400 and "too many nodes" in exc.response.text.lower():
                    if depth >= 5:
                        raise OsmImportError(502, "OSM map API still exceeded its node limit after subdivision") from None
                    mid_lat, mid_lon = (south + north) / 2, (west + east) / 2
                    return [
                        *fetch_box(south, west, mid_lat, mid_lon, depth + 1),
                        *fetch_box(south, mid_lon, mid_lat, east, depth + 1),
                        *fetch_box(mid_lat, west, north, mid_lon, depth + 1),
                        *fetch_box(mid_lat, mid_lon, north, east, depth + 1),
                    ]
                raise OsmImportError(502, f"Official OSM map request failed: {exc}") from None
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt < 3:
                    time.sleep(5 * 2**attempt)
                    continue
                raise OsmImportError(502, f"Official OSM map request failed: {exc}") from None
            except httpx.HTTPError as exc:
                raise OsmImportError(502, f"Official OSM map request failed: {exc}") from None
            except ValueError:
                raise OsmImportError(502, "Official OSM map API returned invalid JSON") from None
        else:
            raise OsmImportError(502, "Official OSM map API remained unavailable after retries")
        if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
            raise OsmImportError(502, "Official OSM map API returned an unexpected payload")
        return payload["elements"]

    payload = {"elements": fetch_box(bbox.south, bbox.west, bbox.north, bbox.east)}
    nodes = {
        element["id"]: (float(element["lat"]), float(element["lon"]))
        for element in payload["elements"]
        if element.get("type") == "node"
        and element.get("lat") is not None
        and element.get("lon") is not None
    }
    elements: list[dict] = []
    for element in payload["elements"]:
        kind = element.get("type")
        if kind not in {"node", "way", "relation"}:
            continue
        tags = element.get("tags")
        if not isinstance(tags, dict):
            continue
        if not any(_matches_target(item, tags) for item in request.include):
            continue
        normalized = dict(element)
        if kind == "way":
            points = [nodes[node_id] for node_id in element.get("nodes", []) if node_id in nodes]
            if points:
                normalized["center"] = {
                    "lat": sum(point[0] for point in points) / len(points),
                    "lon": sum(point[1] for point in points) / len(points),
                }
        elif kind == "relation":
            points = [
                nodes[member.get("ref")]
                for member in element.get("members", [])
                if isinstance(member, dict)
                and member.get("type") == "node"
                and member.get("ref") in nodes
            ]
            if points:
                normalized["center"] = {
                    "lat": sum(point[0] for point in points) / len(points),
                    "lon": sum(point[1] for point in points) / len(points),
                }
        elements.append(normalized)
    return {"elements": elements}


def fetch_overpass(query: str, *, url: str | None = None) -> dict:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = httpx.post(
                url or settings.osm_overpass_url,
                data={"data": query},
                timeout=settings.osm_timeout_seconds,
                headers={"User-Agent": settings.osm_user_agent},
            )
            if response.status_code == 429 or response.status_code >= 500:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 2**attempt
                last_error = OsmImportError(
                    502, f"Overpass is temporarily unavailable (HTTP {response.status_code})"
                )
                if attempt < 2:
                    time.sleep(delay)
                    continue
            response.raise_for_status()
            payload = response.json()
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2**attempt)
                continue
            raise OsmImportError(502, f"Overpass request failed: {exc}") from None
        except httpx.HTTPError as exc:
            raise OsmImportError(502, f"Overpass request failed: {exc}") from None
        except ValueError as exc:
            raise OsmImportError(502, f"Overpass returned invalid JSON: {exc}") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("elements", []), list):
            raise OsmImportError(502, "Overpass returned an unexpected payload")
        return payload
    try:
        response = httpx.get(
            url or settings.osm_overpass_url,
            params={"data": query},
            timeout=settings.osm_timeout_seconds,
            headers={"User-Agent": settings.osm_user_agent},
        )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("elements", []), list):
            return payload
    except (httpx.HTTPError, ValueError):
        pass
    raise OsmImportError(502, f"Overpass request failed: {last_error}") from None


def _clean(value: object, limit: int) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text[:limit] if text else None


def _first(tags: dict, *keys: str) -> str | None:
    for key in keys:
        value = tags.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _coordinates(element: dict) -> tuple[float, float] | None:
    center = element.get("center") if isinstance(element.get("center"), dict) else {}
    try:
        if element.get("lat") is not None or center.get("lat") is not None:
            latitude = float(element.get("lat", center.get("lat")))
            longitude = float(element.get("lon", center.get("lon")))
        else:
            geometry = element.get("geometry")
            if not isinstance(geometry, list):
                return None
            points: list[tuple[float, float]] = []
            for point in geometry:
                if not isinstance(point, dict):
                    continue
                try:
                    points.append((float(point["lat"]), float(point["lon"])))
                except (KeyError, TypeError, ValueError):
                    continue
            if not points:
                return None
            latitude = sum(point[0] for point in points) / len(points)
            longitude = sum(point[1] for point in points) / len(points)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None
    return latitude, longitude


def _contacts(tags: dict) -> dict[str, str | None]:
    phone = _clean(_first(tags, "phone", "contact:phone"), 40)
    email = _clean(_first(tags, "email", "contact:email"), 200)
    if email and not EMAIL_PATTERN.match(email):
        email = None
    website = _clean(_first(tags, "website", "contact:website"), 500)
    if website:
        parsed = urlparse(website)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            website = None
    return {"phone": phone, "email": email, "website": website}


def _matches_target(item: str, tags: dict) -> bool:
    key, value, _, _ = AMENITY_TARGETS[item]
    if item == "railway_station":
        return tags.get(key) == value and tags.get("station") != "subway"
    if item == "metro_station":
        return tags.get("station") == "subway" or tags.get("subway") == "yes"
    return tags.get(key) == value


def _parse_element(element: dict, request: OsmImportRequest) -> _Row | None:
    element_type = str(element.get("type") or "").strip()
    element_id = element.get("id")
    if element_type not in {"node", "way", "relation"} or element_id is None:
        return None
    external_id = f"{element_type}/{element_id}"
    tags = element.get("tags") if isinstance(element.get("tags"), dict) else {}
    matched = None
    for item in request.include:
        if _matches_target(item, tags):
            matched = (*AMENITY_TARGETS[item][2:], item)
            break
    if matched is None:
        return None

    row = _Row(external_id)
    name_keys = ("name", "name:en", "ref") if matched[2] in TRANSPORT_ROUTES else ("name", "name:en")
    name = _clean(_first(tags, *name_keys), MAX_NAME)
    if not name or len(name) < 2:
        row.status = "error"
        row.errors.append("The OSM object has no usable name; unnamed facilities are skipped")
        return row
    coordinates = _coordinates(element)
    if coordinates is None:
        row.status = "error"
        row.errors.append("The OSM object has no valid coordinates")
        return row
    latitude, longitude = coordinates

    state = (
        _clean(_first(tags, "addr:state", "is_in:state"), 80)
        or _clean(request.state, 80)
        or "Not specified"
    )
    district = (
        _clean(_first(tags, "addr:district", "addr:county"), 120)
        or _clean(request.district, 120)
        or "Not specified"
    )
    city = _clean(request.city, 120) or _clean(
        _first(tags, "addr:city", "addr:town", "addr:village", "addr:suburb"), 120
    ) or "Not specified"
    address_parts = [
        _first(tags, "addr:housenumber"),
        _first(tags, "addr:street"),
        _first(tags, "addr:suburb"),
        _first(tags, "addr:city"),
    ]
    address = ", ".join(part for part in address_parts if part)[:300]
    locality = _clean(
        _first(
            tags,
            "addr:suburb",
            "addr:neighbourhood",
            "addr:quarter",
            "addr:city_district",
        ),
        120,
    )
    postal_code = _clean(_first(tags, "addr:postcode"), 12)
    if postal_code and not PIN_PATTERN.match(postal_code):
        postal_code = None

    source_name = "OpenStreetMap contributors"
    object_url = f"https://www.openstreetmap.org/{external_id}"
    facility_type, domain, target = matched
    row.target = target
    row.tags = tags
    if target in TRANSPORT_ROUTES:
        row.route_members = list(
            dict.fromkeys(
                f"{member.get('type')}/{member.get('ref', member.get('id'))}"
                for member in element.get("members", [])
                if isinstance(member, dict)
                and member.get("type") == "node"
                and member.get("ref", member.get("id")) is not None
            )
        )[:500]
    row.values = {
        "facility_name": name,
        "facility_type": facility_type,
        "state": state,
        "district": district,
        "city": city,
        "locality": locality,
        "postal_code": postal_code,
        "address": address,
        "latitude": round(latitude, 6),
        "longitude": round(longitude, 6),
        "operating_hours": _clean(_first(tags, "opening_hours"), 80) or "Not specified",
        "total_capacity": 0,
        "source_name": source_name or "OpenStreetMap",
        "source_url": object_url,
    }
    row.contacts = {**_contacts(tags), "service_domain": domain}
    return row


def _existing_duplicates(
    db: Session, source: DataSource, external_ids: list[str]
) -> dict[str, tuple[int, str]]:
    if not external_ids:
        return {}
    rows = (
        db.query(Facility.external_id, Facility.id, Facility.facility_name)
        .filter(
            Facility.data_source_id == source.id,
            Facility.external_id.in_(external_ids),
        )
        .all()
    )
    return {
        external_id: (facility_id, name)
        for external_id, facility_id, name in rows
        if external_id
    }


def _preview_rows(
    db: Session, source: DataSource, request: OsmImportRequest, payload: dict
) -> tuple[list[_Row], str]:
    query = build_query(request)
    elements = payload.get("elements") or []
    if len(elements) > settings.osm_max_preview_rows:
        raise OsmImportError(
            422,
            f"{len(elements)} objects matched; the maximum is "
            f"{settings.osm_max_preview_rows}. Narrow the bounding box.",
        )

    rows: list[_Row] = []
    seen: dict[str, _Row] = {}
    for element in elements:
        row = _parse_element(element, request)
        if row is None:
            continue
        if row.external_id in seen:
            row.status = "duplicate"
            row.duplicate_of_name = "repeated in this Overpass response"
            row.values = None
            rows.append(row)
            continue
        seen[row.external_id] = row
        rows.append(row)

    existing = _existing_duplicates(db, source, list(seen))
    for row in rows:
        if row.external_id in existing and row.status == "valid":
            facility_id, name = existing[row.external_id]
            row.status = "duplicate"
            row.duplicate_of = facility_id
            row.duplicate_of_name = name
    return rows, query


def _summary(rows: list[_Row]) -> dict:
    return {
        "total": len(rows),
        "accepted": sum(1 for row in rows if row.status == "valid"),
        "duplicates": sum(1 for row in rows if row.status == "duplicate"),
        "rejected": sum(1 for row in rows if row.status == "error"),
    }


def _license_fields(source: DataSource) -> dict:
    return {
        "license_name": source.license_name,
        "license_url": source.license_url,
        "attribution": source.attribution,
    }


def preview_osm(
    db: Session,
    source: DataSource,
    request: OsmImportRequest,
    *,
    fetch=None,
) -> dict:
    query = build_query(request)
    payload = (fetch or fetch_overpass)(query)
    rows, _ = _preview_rows(db, source, request, payload)
    return {
        "source_id": source.id,
        "source_name": source.name,
        "query": query,
        "fetched_at": utcnow(),
        **_license_fields(source),
        "summary": _summary(rows),
        "rows": [row.as_payload() for row in rows],
    }


def _commit_source_label(source: DataSource) -> str:
    return f"{source.name} ({source.provider})" if source.provider else source.name


def _city(row: _Row) -> str:
    city = row.values.get("city") if row.values else None
    return "" if city in {None, "Not specified"} else str(city)


def _create_transport_projection(
    db: Session,
    row: _Row,
    facility: Facility,
    source: DataSource,
    now,
) -> BusStop | BusRoute | RailwayStation | Hospital | None:
    values = row.values
    if values is None:
        return None
    common = {
        "source_url": values["source_url"],
        "data_source_id": source.id,
        "external_id": row.external_id,
        "last_synced_at": now,
    }
    if row.target == "hospital":
        return Hospital(
            facility_id=facility.id,
            hospital_type="hospital" if row.tags.get("healthcare") == "hospital" else "unknown",
            emergency_services=True if row.tags.get("emergency") == "yes" else None,
            source_url=values["source_url"],
            data_source_id=source.id,
            external_id=row.external_id,
            verification_status="unverified",
            created_at=now,
            updated_at=now,
        )
    if row.target in {"bus_stop", "bus_stop_highway", "metro_station"}:
        return BusStop(
            facility_id=facility.id,
            name=values["facility_name"],
            latitude=values["latitude"],
            longitude=values["longitude"],
            city=_city(row),
            mode="metro" if row.target == "metro_station" else "bus",
            description=values["address"] or None,
            verification_status="unverified",
            **common,
        )
    if row.target == "railway_station":
        return RailwayStation(
            facility_id=facility.id,
            name=values["facility_name"],
            code=_clean(_first(row.tags, "ref", "station_code"), 40),
            latitude=values["latitude"],
            longitude=values["longitude"],
            city=_city(row),
            address=values["address"] or None,
            verification_status="unverified",
            **common,
        )
    if row.target in TRANSPORT_ROUTES:
        route_type = "metro" if row.target == "metro_route" else "bus"
        return BusRoute(
            short_name=_clean(_first(row.tags, "ref", "name"), 40) or values["facility_name"][:40],
            long_name=_clean(_first(row.tags, "name", "name:en"), 240),
            city=_city(row),
            description=(
                "OpenStreetMap route relation. Stop sequence is included only for member "
                "stops present in the same import."
            ),
            route_type=route_type,
            color=_clean(row.tags.get("colour"), 16),
            is_active=True,
            **common,
        )
    return None


def _link_osm_route_stops(db: Session, source: DataSource, route_rows: list[tuple[_Row, BusRoute]]) -> None:
    if not route_rows:
        return
    member_ids = list(dict.fromkeys(member for row, _ in route_rows for member in row.route_members))
    if not member_ids:
        return
    stops = (
        db.query(BusStop.external_id, BusStop.id)
        .filter(BusStop.data_source_id == source.id, BusStop.external_id.in_(member_ids))
        .all()
    )
    stop_ids = {external_id: stop_id for external_id, stop_id in stops}
    route_ids = [route.id for _, route in route_rows]
    existing = (
        db.query(RouteStop.route_id, RouteStop.stop_id, RouteStop.stop_sequence)
        .filter(RouteStop.route_id.in_(route_ids))
        .all()
    )
    linked = {(route_id, stop_id) for route_id, stop_id, _ in existing}
    next_sequence: dict[int, int] = {}
    for route_id, _, sequence in existing:
        next_sequence[route_id] = max(next_sequence.get(route_id, 0), sequence)
    for row, route in route_rows:
        seen: set[int] = set()
        for member in row.route_members:
            stop_id = stop_ids.get(member)
            if stop_id is None or stop_id in seen or (route.id, stop_id) in linked:
                continue
            seen.add(stop_id)
            linked.add((route.id, stop_id))
            sequence = next_sequence.get(route.id, 0) + 1
            next_sequence[route.id] = sequence
            db.add(
                RouteStop(
                    route_id=route.id,
                    stop_id=stop_id,
                    direction="outbound",
                    stop_sequence=sequence,
                    created_at=route.last_synced_at,
                )
            )


def commit_osm(
    db: Session,
    source: DataSource,
    request: OsmImportRequest,
    *,
    actor: User,
    ip_address: str | None = None,
    fetch=None,
) -> dict:
    query = build_query(request)
    payload = (fetch or fetch_overpass)(query)
    rows, _ = _preview_rows(db, source, request, payload)
    now = utcnow()
    data_origin = "authorized_feed" if source.kind == "authorized_feed" else "open_data"
    label = _commit_source_label(source)[:200]

    valid_rows = [row for row in rows if row.status == "valid" and row.values is not None]
    created: list[Facility] = []
    for row in valid_rows:
        facility = Facility(
            facility_name=row.values["facility_name"],
            facility_type=row.values["facility_type"],
            state=row.values["state"],
            district=row.values["district"],
            city=row.values["city"],
            locality=row.values.get("locality"),
            postal_code=row.values.get("postal_code"),
            address=row.values["address"],
            latitude=row.values["latitude"],
            longitude=row.values["longitude"],
            operating_hours=row.values["operating_hours"],
            total_capacity=0,
            source_name=label,
            source_url=row.values["source_url"],
            verification_status="unverified",
            data_origin=data_origin,
            data_source_id=source.id,
            external_id=row.external_id,
            last_synced_at=now,
            service_domain=row.contacts.get("service_domain"),
            contact_phone=row.contacts.get("phone"),
            contact_email=row.contacts.get("email"),
            contact_website=row.contacts.get("website"),
            created_at=now,
            updated_at=now,
        )
        db.add(facility)
        created.append(facility)

    db.flush()
    transport_count = 0
    hospital_count = 0
    for row, facility in zip(valid_rows, created):
        projection = _create_transport_projection(db, row, facility, source, now)
        if projection is None:
            continue
        db.add(projection)
        if isinstance(projection, Hospital):
            hospital_count += 1
        elif isinstance(projection, (BusStop, BusRoute, RailwayStation)):
            transport_count += 1
    db.flush()
    route_external_ids = [
        row.external_id for row in rows if row.target in TRANSPORT_ROUTES
    ]
    routes = (
        db.query(BusRoute)
        .filter(
            BusRoute.data_source_id == source.id,
            BusRoute.external_id.in_(route_external_ids),
        )
        .all()
    ) if route_external_ids else []
    routes_by_external_id = {route.external_id: route for route in routes}
    _link_osm_route_stops(
        db,
        source,
        [
            (row, routes_by_external_id[row.external_id])
            for row in rows
            if row.target in TRANSPORT_ROUTES
            and row.external_id in routes_by_external_id
        ],
    )

    summary = _summary(rows)
    source.last_sync_at = now
    source.last_sync_status = "success" if not summary["rejected"] else "partial"
    source.last_sync_count = len(created)
    source.last_sync_message = (
        f"{len(created)} created, {transport_count} transport records, "
        f"{summary['duplicates']} duplicates, {summary['rejected']} rejected"
    )
    import_history_service.record_run(
        db,
        source_id=source.id,
        kind="osm_overpass",
        status="succeeded" if not summary["rejected"] else "partial",
        actor=actor,
        total=summary["total"],
        accepted=len(created),
        duplicates=summary["duplicates"],
        rejected=summary["rejected"],
        message=source.last_sync_message,
        issues=[
            {
                "external_id": row.external_id,
                "status": row.status,
                "errors": row.errors,
            }
            for row in rows
            if row.status != "valid"
        ],
    )
    audit_service.record(
        db,
        "facility_import_committed",
        actor=actor,
        target_type="data_source",
        target_id=source.id,
        detail=(
            f"OSM import from '{source.name}': {len(created)} created, "
            f"{summary['duplicates']} duplicates, {summary['rejected']} rejected"
        ),
        ip_address=ip_address,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise OsmImportError(
            409, "Import conflicted with an existing facility; nothing was written"
        ) from None
    for facility in created:
        db.refresh(facility)
    return {
        "source_id": source.id,
        "source_name": source.name,
        "data_origin": data_origin,
        "summary": summary,
        "created_ids": [facility.id for facility in created],
        "created_transport_records": transport_count,
        "created_hospital_profiles": hospital_count,
        "rows": [row.as_payload() for row in rows],
    }
