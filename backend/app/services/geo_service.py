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

import httpx

from app.core.config import settings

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
