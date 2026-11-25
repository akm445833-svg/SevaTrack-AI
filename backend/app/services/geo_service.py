"""Distance maths and a cached, rate-limited geocoding client.

The default provider is OpenStreetMap Nominatim. Its usage policy requires a
descriptive User-Agent and at most one request per second, so outbound calls are
serialised and results are cached in memory. No location is ever inferred from
a facility's name; coordinates come only from stored records or this provider.
"""
from __future__ import annotations

import math
import threading
import time
from typing import Any, Callable

import httpx
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Facility
from app.utils.dates import utcnow

EARTH_RADIUS_KM = 6371.0088


class GeocodingDisabled(RuntimeError):
    """Location search is turned off by configuration."""


class GeocodingError(RuntimeError):
    """The configured provider could not be reached or returned unusable data."""


_cache: dict[str, tuple[float, list[dict]]] = {}
_cache_lock = threading.Lock()
_last_request_at = 0.0
_request_lock = threading.Lock()


def haversine_km(latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float) -> float:
    """Great-circle distance in kilometres between two WGS84 points."""
    phi_a = math.radians(latitude_a)
    phi_b = math.radians(latitude_b)
    delta_phi = phi_b - phi_a
    delta_lambda = math.radians(longitude_b - longitude_a)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _respect_provider_interval() -> None:
    global _last_request_at
    with _request_lock:
        gap = time.monotonic() - _last_request_at
        wait = settings.geocoding_min_interval_seconds - gap
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _parse_results(payload: object, limit: int) -> list[dict]:
    if not isinstance(payload, list):
        return []
    results: list[dict] = []
    for item in payload[:limit]:
        if not isinstance(item, dict):
            continue
        try:
            latitude = float(item["lat"])
            longitude = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        address = item.get("address") if isinstance(item.get("address"), dict) else {}
        importance = item.get("importance")
        results.append(
            {
                "display_name": str(item.get("display_name") or item.get("name") or "").strip(),
                "name": item.get("name") or address.get("name") or None,
                "latitude": latitude,
                "longitude": longitude,
                "category": item.get("category") or None,
                "place_type": item.get("type") or None,
                "city": address.get("city") or address.get("town") or address.get("village") or None,
                "district": address.get("state_district") or address.get("county") or None,
                "state": address.get("state") or None,
                "importance": float(importance) if importance is not None else None,
            }
        )
    return results


def _request_provider(query: str, limit: int) -> list[dict]:
    url = f"{settings.geocoding_base_url.rstrip('/')}/search"
    params: dict[str, str | int] = {
        "q": query,
        "format": "jsonv2",
        "limit": limit,
        "addressdetails": 1,
    }
    country_codes = settings.geocoding_country_codes.strip()
    if country_codes:
        params["countrycodes"] = country_codes
    try:
        with httpx.Client(
            timeout=settings.geocoding_timeout_seconds,
            trust_env=False,
            headers={
                "User-Agent": settings.geocoding_user_agent,
                "Accept": "application/json",
            },
        ) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise GeocodingError("Location search provider is currently unavailable") from exc
    return _parse_results(payload, limit)


def search_places(query: str, limit: int = 5) -> tuple[list[dict], bool]:
    """Return ``(results, served_from_cache)`` for a free-text place query."""
    if not settings.geocoding_enabled:
        raise GeocodingDisabled("Location search is disabled on this server")

    normalized = " ".join(query.split()).lower()
    if not normalized:
        return [], False
    bounded_limit = max(1, min(limit, 10))
    cache_key = f"{normalized}|{bounded_limit}"
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1], True

    _respect_provider_interval()
    results = _request_provider(normalized, bounded_limit)
    with _cache_lock:
        _cache[cache_key] = (
            time.monotonic() + settings.geocoding_cache_ttl_seconds,
            results,
        )
    return results, False


def reset_geocoding_state() -> None:
    """Clear the cache and throttle state (used by tests)."""
    global _last_request_at
    with _cache_lock:
        _cache.clear()
    with _request_lock:
        _last_request_at = 0.0


# ---------------------------------------------------------------------------
# Read-only coverage and hierarchy aggregation.
#
# These helpers are strictly read-only: they issue SELECT/aggregate queries and
# never call an importer or write a row. Coverage is therefore safe to serve
# from a public GET, cannot race with concurrent inserts, and cannot mutate the
# database while a reader is looking at it.
# ---------------------------------------------------------------------------

COVERAGE_CACHE_TTL_SECONDS = 60.0
_coverage_cache: dict[str, tuple[float, Any]] = {}
_coverage_cache_lock = threading.Lock()


def _cached(key: str, build: Callable[[], Any]) -> tuple[Any, bool]:
    now = time.monotonic()
    with _coverage_cache_lock:
        cached = _coverage_cache.get(key)
        if cached and cached[0] > now:
            return cached[1], True
    payload = build()
    with _coverage_cache_lock:
        _coverage_cache[key] = (now + COVERAGE_CACHE_TTL_SECONDS, payload)
    return payload, False


def _text(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None


def _verified_count_expression():
    return func.sum(case((Facility.verification_status == "verified", 1), else_=0))


def _coverage_rows(db: Session) -> list[tuple]:
    """One grouped aggregate query; no rows are loaded into the ORM."""
    return (
        db.query(
            Facility.state,
            Facility.district,
            Facility.city,
            func.count(Facility.id),
            func.count(func.distinct(Facility.locality)),
            func.count(func.distinct(Facility.postal_code)),
            _verified_count_expression(),
        )
        .group_by(Facility.state, Facility.district, Facility.city)
        .order_by(Facility.state, Facility.district, Facility.city)
        .all()
    )


def coverage(db: Session) -> tuple[dict, bool]:
    """Aggregate facility coverage by state/district/city, cached briefly."""

    def build() -> dict:
        rows = _coverage_rows(db)
        cities: list[dict] = []
        total_facilities = 0
        with_locality = 0
        with_postal_code = 0
        states: set[str] = set()
        districts: set[tuple[str, str]] = set()
        for (
            state,
            district,
            city,
            count,
            locality_count,
            postal_count,
            verified_count,
        ) in rows:
            state_name = _text(state) or "Unknown"
            district_name = _text(district) or "Unknown"
            city_name = _text(city) or "Unknown"
            facility_count = int(count or 0)
            verified_total = int(verified_count or 0)
            total_facilities += facility_count
            cities.append(
                {
                    "state": state_name,
                    "district": district_name,
                    "city": city_name,
                    "facility_count": facility_count,
                    "locality_count": int(locality_count or 0),
                    "postal_code_count": int(postal_count or 0),
                    "verified_count": verified_total,
                    "unverified_count": facility_count - verified_total,
                }
            )
            states.add(state_name)
            districts.add((state_name, district_name))
        # Presence counts are facility counts, so use cheap conditional sums
        # instead of inferring them from the per-city distinct counts.
        with_locality = int(
            db.query(func.count(Facility.id))
            .filter(Facility.locality.isnot(None), Facility.locality != "")
            .scalar()
            or 0
        )
        with_postal_code = int(
            db.query(func.count(Facility.id))
            .filter(Facility.postal_code.isnot(None), Facility.postal_code != "")
            .scalar()
            or 0
        )
        return {
            "total_facilities": total_facilities,
            "total_states": len(states),
            "total_districts": len(districts),
            "total_cities": len(cities),
            "with_locality": with_locality,
            "with_postal_code": with_postal_code,
            "cities": cities,
            "generated_at": utcnow(),
            "note": (
                "Counts are aggregated read-only from stored facility records. "
                "Missing locality or PIN values are shown as absent, never "
                "inferred from a city."
            ),
        }

    return _cached("coverage", build)


def _hierarchy_nodes(
    db: Session, column, extra_filter=None
) -> list[dict]:
    query = db.query(column, func.count(Facility.id)).group_by(column)
    if extra_filter is not None:
        query = query.filter(extra_filter)
    rows = query.order_by(column).all()
    return [
        {"name": _text(name) or "Unknown", "facility_count": int(count or 0)}
        for name, count in rows
    ]


def hierarchy_states(db: Session) -> tuple[dict, bool]:
    def build() -> dict:
        nodes = _hierarchy_nodes(db, Facility.state)
        return {
            "level": "state",
            "parent": None,
            "nodes": [
                {"name": node["name"], "level": "state", "facility_count": node["facility_count"]}
                for node in nodes
            ],
            "generated_at": utcnow(),
        }

    return _cached("hierarchy:states", build)


def hierarchy_children(db: Session, parent: str, level: str) -> tuple[dict, bool]:
    parent_clean = " ".join(parent.split())
    cache_key = f"hierarchy:children:{level}:{parent_clean.casefold()}"

    def build() -> dict:
        if level == "district":
            nodes = _hierarchy_nodes(db, Facility.district, Facility.state == parent_clean)
        elif level == "city":
            nodes = _hierarchy_nodes(db, Facility.city, Facility.district == parent_clean)
        else:  # pragma: no cover - guarded by the request schema
            nodes = []
        return {
            "level": level,
            "parent": parent_clean,
            "nodes": [
                {"name": node["name"], "level": level, "facility_count": node["facility_count"]}
                for node in nodes
            ],
            "generated_at": utcnow(),
        }

    return _cached(cache_key, build)


def reset_coverage_cache() -> None:
    """Clear the read-only aggregation cache (used by tests)."""
    with _coverage_cache_lock:
        _coverage_cache.clear()
