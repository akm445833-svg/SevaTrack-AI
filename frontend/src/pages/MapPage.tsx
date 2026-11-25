import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Crosshair,
  Eye,
  Filter,
  LocateFixed,
  Map as MapIcon,
  MapPin,
  Search,
  ShieldAlert,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import {
  fetchAllFacilitiesForMap,
  fetchFilterMeta,
  listNearbyFacilities,
} from "@/services/facilityService";
import { searchPlaces } from "@/services/geoService";
import { extractErrorMessage } from "@/services/api";
import { IndiaMap, type MapFocus, type MapUserLocation } from "@/components/IndiaMap";
import { StreetViewPanel } from "@/components/StreetViewPanel";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { RiskBadge } from "@/components/Badge";
import { ORIGIN_LABELS } from "@/components/Provenance";
import { MAP_PROVIDER_LABEL } from "@/utils/mapConfig";
import { availabilityBucket, formatDistance } from "@/utils/geo";
import {
  formatDecimal,
  formatNumber,
  formatPercent,
  normalizeRisk,
  RISK_MARKER_COLORS,
} from "@/utils/format";
import type { AvailabilityFilter, Facility, PlaceSearchResult } from "@/types/api";

type LocationState = "idle" | "requesting" | "granted" | "denied" | "error";
type PlaceState = "idle" | "loading" | "empty" | "error";

function hasCoordinates(facility: Facility): boolean {
  return Number.isFinite(facility.latitude) && Number.isFinite(facility.longitude);
}

export function MapPage() {
  const facilities = useFetch(() => fetchAllFacilitiesForMap(600), []);
  const meta = useFetch(() => fetchFilterMeta(), []);
  const [type, setType] = useState("");
  const [risk, setRisk] = useState("");
  const [search, setSearch] = useState("");
  const [state, setState] = useState("");
  const [origin, setOrigin] = useState("");
  const [verification, setVerification] = useState("");
  const [availability, setAvailability] = useState<AvailabilityFilter | "">("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [focus, setFocus] = useState<MapFocus | null>(null);
  const [userLocation, setUserLocation] = useState<MapUserLocation | null>(null);
  const [locationState, setLocationState] = useState<LocationState>("idle");
  const [locationMessage, setLocationMessage] = useState("");
  const [radiusKm, setRadiusKm] = useState(25);
  const [placeQuery, setPlaceQuery] = useState("");
  const [placeResults, setPlaceResults] = useState<PlaceSearchResult[]>([]);
  const [placeState, setPlaceState] = useState<PlaceState>("idle");
  const [placeError, setPlaceError] = useState("");
  const [placeLabel, setPlaceLabel] = useState("");
  const [selectedPlace, setSelectedPlace] = useState<PlaceSearchResult | null>(null);
  const [streetViewOpen, setStreetViewOpen] = useState(false);

  const nearby = useFetch(
    () =>
      listNearbyFacilities({
        latitude: userLocation!.latitude,
        longitude: userLocation!.longitude,
        radius_km: radiusKm,
        limit: 12,
        facility_type: type || undefined,
        availability: availability || undefined,
      }),
    [userLocation?.latitude, userLocation?.longitude, radiusKm, type, availability],
    { enabled: Boolean(userLocation) },
  );

  useEffect(() => {
    const query = placeQuery.trim();
    if (query.length < 2) {
      setPlaceResults([]);
      setPlaceState("idle");
      setPlaceError("");
      return;
    }
    let cancelled = false;
    setPlaceState("loading");
    setPlaceError("");
    const timer = window.setTimeout(() => {
      searchPlaces(query, 5)
        .then((response) => {
          if (cancelled) return;
          setPlaceResults(response.results);
          setPlaceState(response.results.length ? "idle" : "empty");
        })
        .catch((error: unknown) => {
          if (cancelled) return;
          setPlaceResults([]);
          setPlaceError(extractErrorMessage(error));
          setPlaceState("error");
        });
    }, 450);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [placeQuery]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (facilities.data ?? []).filter((facility) => {
      if (type && facility.facility_type !== type) return false;
      if (state && facility.state !== state) return false;
      if (origin && facility.data_origin !== origin) return false;
      if (verification && facility.verification_status !== verification) return false;
      if (risk && normalizeRisk(facility.latest_prediction?.risk_category) !== risk) return false;
      if (
        availability &&
        availabilityBucket(facility.latest_prediction?.availability_probability) !== availability
      ) {
        return false;
      }
      if (
        term &&
        !facility.facility_name.toLowerCase().includes(term) &&
        !facility.city.toLowerCase().includes(term)
      ) {
        return false;
      }
      return true;
    });
  }, [facilities.data, type, risk, state, origin, verification, availability, search]);

  const mappable = useMemo(() => filtered.filter(hasCoordinates), [filtered]);
  const withoutCoordinates = filtered.length - mappable.length;
  const selected = useMemo(
    () => (facilities.data ?? []).find((facility) => facility.id === selectedId) ?? null,
    [facilities.data, selectedId],
  );

  const nearbyDistances = useMemo(() => {
    const distances: Record<number, number> = {};
    for (const facility of nearby.data ?? []) {
      distances[facility.id] = facility.distance_km;
    }
    return distances;
  }, [nearby.data]);

  const averageReliability = useMemo(() => {
    const values = filtered
      .map((facility) => facility.latest_prediction?.reliability_score)
      .filter((value): value is number => value !== null && value !== undefined);
    if (!values.length) return null;
    return values.reduce((sum, value) => sum + value, 0) / values.length;
  }, [filtered]);

  const highRiskCount = filtered.filter((facility) => {
    const level = normalizeRisk(facility.latest_prediction?.risk_category);
    return level === "High" || level === "Critical";
  }).length;

  function selectFacility(facility: Facility, zoom = 11) {
    setSelectedId(facility.id);
    setSelectedPlace(null);
    setStreetViewOpen(false);
    setPlaceLabel("");
    setFocus({
      latitude: facility.latitude,
      longitude: facility.longitude,
      zoom,
      key: Date.now(),
    });
  }

  function handleMapSelect(facility: Facility) {
    setSelectedId(facility.id);
    setSelectedPlace(null);
    setStreetViewOpen(false);
    setPlaceLabel("");
    const element = document.getElementById(`map-facility-${facility.id}`);
    if (element && typeof element.scrollIntoView === "function") {
      element.scrollIntoView({ block: "nearest" });
    }
  }

  function selectPlace(place: PlaceSearchResult) {
    setSelectedId(null);
    setSelectedPlace(place);
    setStreetViewOpen(false);
    setPlaceResults([]);
    setPlaceState("idle");
    setPlaceError("");
    setPlaceLabel(place.display_name);
    setFocus({
      latitude: place.latitude,
      longitude: place.longitude,
      zoom: 12,
      key: Date.now(),
    });
  }

  function requestLocation() {
    if (!navigator.geolocation) {
      setLocationState("error");
      setLocationMessage("This browser does not expose location services.");
      return;
    }
    setLocationState("requesting");
    setLocationMessage("");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const next: MapUserLocation = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy,
        };
        setUserLocation(next);
        setLocationState("granted");
        setLocationMessage(
          position.coords.accuracy
            ? `Using your approximate location (±${Math.round(position.coords.accuracy)} m).`
            : "Using your approximate location.",
        );
        setFocus({
          latitude: next.latitude,
          longitude: next.longitude,
          zoom: 11,
          key: Date.now(),
        });
      },
      (error) => {
        if (error.code === 1 || error.code === error.PERMISSION_DENIED) {
          setLocationState("denied");
          setLocationMessage(
            "Location permission was denied. You can still search for a city or browse the map.",
          );
        } else {
          setLocationState("error");
          setLocationMessage(
            "Your location could not be determined. Try again or search for a city.",
          );
        }
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  if (facilities.loading) return <Spinner label="Loading facility coordinates…" />;
  if (facilities.error) return <ErrorState message={facilities.error} onRetry={facilities.refetch} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Leaflet · {MAP_PROVIDER_LABEL} · {formatNumber(filtered.length)} facilities shown
          </p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <MapIcon className="h-6 w-6 text-brand-700" aria-hidden="true" />
            India Facility Map
          </h2>
        </div>
        <div className="flex flex-wrap gap-3 text-sm">
          <div className="rounded-xl border border-slate-200 bg-white px-4 py-2">
            <span className="text-xs text-slate-500">Avg reliability</span>
            <p className="font-bold text-slate-900">{formatDecimal(averageReliability)}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-4 py-2">
            <span className="text-xs text-slate-500">High / critical</span>
            <p className="font-bold text-red-600">{formatNumber(highRiskCount)}</p>
          </div>
        </div>
      </div>

      <InlineNotice tone="warning" icon={ShieldAlert}>
        Markers show <strong>predicted</strong> 7-day failure risk and availability from the latest
        model snapshots. This map does not display verified live facility status, and nearby
        distances are straight-line estimates from stored coordinates.
      </InlineNotice>

      <div className="grid gap-5 lg:grid-cols-4">
        <div className="space-y-4 lg:col-span-1">
          <div className="card-pad space-y-3">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Filter className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Map filters
            </h3>
            <div>
              <label htmlFor="map-place-search" className="label">
                Find a city or area
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="map-place-search"
                  type="search"
                  className="input pl-9"
                  placeholder="e.g. Pune, Maharashtra"
                  autoComplete="off"
                  value={placeQuery}
                  onChange={(event) => setPlaceQuery(event.target.value)}
                />
                {placeState === "loading" ? (
                  <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[11px] text-slate-400">
                    Searching…
                  </span>
                ) : null}
              </div>
              {placeError ? <p className="mt-1 text-xs text-red-600">{placeError}</p> : null}
              {placeState === "empty" ? (
                <p className="mt-1 text-xs text-slate-500">No places matched that search.</p>
              ) : null}
              {placeResults.length ? (
                <ul className="mt-1 max-h-44 overflow-y-auto rounded-lg border border-slate-200 bg-white text-xs shadow-sm">
                  {placeResults.map((place, index) => (
                    <li key={`${place.latitude}-${place.longitude}-${index}`}>
                      <button
                        type="button"
                        onClick={() => selectPlace(place)}
                        className="block w-full px-3 py-2 text-left hover:bg-slate-50"
                      >
                        <span className="font-medium text-slate-800">
                          {place.name ?? place.display_name.split(",")[0]}
                        </span>
                        <span className="block text-[11px] text-slate-500">{place.display_name}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : null}
              {placeLabel ? (
                <p className="mt-1 text-[11px] text-slate-500">Centred on: {placeLabel}</p>
              ) : null}
              <p className="mt-1 text-[11px] text-slate-400">
                Search results come from {MAP_PROVIDER_LABEL}. Facility locations are never inferred
                from names.
              </p>
            </div>
            <div>
              <label htmlFor="map-search" className="label">
                Filter loaded facilities
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="map-search"
                  type="search"
                  className="input pl-9"
                  placeholder="Facility or city"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </div>
            </div>
            <div>
              <label htmlFor="map-state" className="label">
                State
              </label>
              <select id="map-state" className="input" value={state} onChange={(event) => setState(event.target.value)}>
                <option value="">All states</option>
                {meta.data?.states.map((entry) => (
                  <option key={entry} value={entry}>
                    {entry}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="map-type" className="label">
                Category
              </label>
              <select id="map-type" className="input" value={type} onChange={(event) => setType(event.target.value)}>
                <option value="">All categories</option>
                {meta.data?.facility_types.map((entry) => (
                  <option key={entry.facility_type} value={entry.facility_type}>
                    {entry.facility_type}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="map-risk" className="label">
                Predicted risk
              </label>
              <select id="map-risk" className="input" value={risk} onChange={(event) => setRisk(event.target.value)}>
                <option value="">All risk levels</option>
                {["Low", "Moderate", "High", "Critical"].map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="map-availability" className="label">
                Predicted availability
              </label>
              <select
                id="map-availability"
                className="input"
                value={availability}
                onChange={(event) => setAvailability(event.target.value as AvailabilityFilter | "")}
              >
                <option value="">All availability states</option>
                <option value="available">Predicted available (≥50%)</option>
                <option value="unavailable">Predicted unavailable (&lt;50%)</option>
                <option value="unknown">No prediction</option>
              </select>
            </div>
            <div>
              <label htmlFor="map-verification" className="label">
                Verification
              </label>
              <select
                id="map-verification"
                className="input"
                value={verification}
                onChange={(event) => setVerification(event.target.value)}
              >
                <option value="">All verification states</option>
                <option value="verified">Verified</option>
                <option value="unverified">Unverified</option>
                <option value="rejected">Rejected</option>
              </select>
            </div>
            <div>
              <label htmlFor="map-origin" className="label">
                Data origin
              </label>
              <select id="map-origin" className="input" value={origin} onChange={(event) => setOrigin(event.target.value)}>
                <option value="">All data origins</option>
                {meta.data?.data_origins.map((entry) => (
                  <option key={entry.origin} value={entry.origin}>
                    {ORIGIN_LABELS[entry.origin]} ({entry.count})
                  </option>
                ))}
              </select>
            </div>
            {search || state || type || risk || origin || verification || availability ? (
              <button
                type="button"
                className="btn-ghost w-full"
                onClick={() => {
                  setSearch("");
                  setState("");
                  setType("");
                  setRisk("");
                  setOrigin("");
                  setVerification("");
                  setAvailability("");
                }}
              >
                Reset filters
              </button>
            ) : null}
          </div>

          <div className="card-pad space-y-3">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Crosshair className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Nearby facilities
            </h3>
            <p className="text-xs text-slate-500">
              Your browser location is requested only when you press the button, and is kept in this
              page session only.
            </p>
            <button
              type="button"
              className="btn-secondary w-full justify-center"
              onClick={requestLocation}
              disabled={locationState === "requesting"}
            >
              <LocateFixed className="h-4 w-4" aria-hidden="true" />
              {locationState === "requesting"
                ? "Locating…"
                : userLocation
                  ? "Update my location"
                  : "Use my location"}
            </button>
            {locationMessage ? (
              <p
                role="status"
                className={`text-xs ${
                  locationState === "denied" || locationState === "error"
                    ? "text-amber-700"
                    : "text-slate-600"
                }`}
              >
                {locationMessage}
              </p>
            ) : null}
            {userLocation ? (
              <>
                <div>
                  <label htmlFor="map-radius" className="label">
                    Search radius
                  </label>
                  <select
                    id="map-radius"
                    className="input"
                    value={radiusKm}
                    onChange={(event) => setRadiusKm(Number(event.target.value))}
                  >
                    {[5, 10, 25, 50, 100].map((km) => (
                      <option key={km} value={km}>
                        {km} km
                      </option>
                    ))}
                  </select>
                </div>
                <p className="text-[11px] text-slate-400">
                  Straight-line distance from your approximate position, not a travel route.
                </p>
                {nearby.loading ? (
                  <p className="text-xs text-slate-500">Finding nearby facilities…</p>
                ) : nearby.error ? (
                  <p className="text-xs text-red-600">{nearby.error}</p>
                ) : (
                  <ul className="space-y-1">
                    {(nearby.data ?? []).map((facility) => (
                      <li key={facility.id}>
                        <button
                          type="button"
                          onClick={() => selectFacility(facility, 12)}
                          className={`block w-full rounded-lg px-2 py-1.5 text-left text-xs ${
                            selectedId === facility.id
                              ? "bg-brand-50 ring-1 ring-inset ring-brand-200"
                              : "hover:bg-slate-50"
                          }`}
                        >
                          <span className="flex items-center justify-between gap-2">
                            <span className="line-clamp-1 font-medium text-slate-800">
                              {facility.facility_name}
                            </span>
                            <span className="shrink-0 font-semibold text-brand-700">
                              {formatDistance(facility.distance_km)}
                            </span>
                          </span>
                          <span className="text-slate-500">
                            {facility.facility_type} ·{" "}
                            {facility.verification_status === "verified"
                              ? "Verified"
                              : facility.verification_status === "rejected"
                                ? "Rejected"
                                : "Unverified"}
                          </span>
                        </button>
                      </li>
                    ))}
                    {!nearby.data?.length ? (
                      <li className="text-xs text-slate-500">
                        No stored facilities within {radiusKm} km. Widen the radius or clear filters.
                      </li>
                    ) : null}
                  </ul>
                )}
              </>
            ) : null}
          </div>

          {selected ? (
            <div className="card-pad space-y-2" aria-label="Selected facility">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    {selected.facility_type}
                  </p>
                  <h3 className="text-sm font-semibold text-slate-900">{selected.facility_name}</h3>
                  <p className="text-xs text-slate-500">
                    {selected.city}, {selected.state}
                  </p>
                </div>
                <RiskBadge risk={selected.latest_prediction?.risk_category} />
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
                <span>Availability {formatPercent(selected.latest_prediction?.availability_probability)}</span>
                <span aria-hidden="true">·</span>
                <span>Reliability {formatDecimal(selected.latest_prediction?.reliability_score)}</span>
                {nearbyDistances[selected.id] !== undefined ? (
                  <span className="font-semibold text-brand-700">
                    · {formatDistance(nearbyDistances[selected.id])} away
                  </span>
                ) : null}
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-slate-400">Prediction, not live status</span>
                <Link to={`/facilities/${selected.id}`} className="link text-xs">
                  Open details →
                </Link>
              </div>
            </div>
          ) : null}

          {selected || selectedPlace ? (
            <div className="card-pad space-y-3" aria-label="Street View location">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Google Street View</h3>
                <p className="mt-1 text-xs text-slate-500">
                  {selected
                    ? `${selected.facility_name}, ${selected.city}`
                    : selectedPlace?.display_name}
                </p>
              </div>
              {!streetViewOpen ? (
                <button
                  type="button"
                  className="btn-secondary w-full justify-center"
                  onClick={() => setStreetViewOpen(true)}
                >
                  <Eye className="h-4 w-4" aria-hidden="true" />
                  Open Street View
                </button>
              ) : null}
              {streetViewOpen && selected ? (
                <StreetViewPanel
                  key={`facility-${selected.id}`}
                  latitude={selected.latitude}
                  longitude={selected.longitude}
                  label={`${selected.facility_name}, ${selected.city}`}
                  onClose={() => setStreetViewOpen(false)}
                />
              ) : null}
              {streetViewOpen && selectedPlace ? (
                <StreetViewPanel
                  key={`place-${selectedPlace.latitude}-${selectedPlace.longitude}`}
                  latitude={selectedPlace.latitude}
                  longitude={selectedPlace.longitude}
                  label={selectedPlace.display_name}
                  onClose={() => setStreetViewOpen(false)}
                />
              ) : null}
            </div>
          ) : null}

          <div className="card overflow-hidden">
            <div className="border-b border-slate-100 px-4 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Visible facilities</h3>
              <p className="text-xs text-slate-500">Top {Math.min(filtered.length, 40)} by failure risk</p>
            </div>
            <ul className="max-h-[420px] divide-y divide-slate-100 overflow-y-auto thin-scrollbar">
              {[...filtered]
                .sort(
                  (a, b) =>
                    (b.latest_prediction?.failure_probability ?? -1) -
                    (a.latest_prediction?.failure_probability ?? -1),
                )
                .slice(0, 40)
                .map((facility) => (
                  <li
                    key={facility.id}
                    id={`map-facility-${facility.id}`}
                    className={selectedId === facility.id ? "bg-brand-50" : ""}
                  >
                    <div className="flex items-start">
                      <button
                        type="button"
                        onClick={() => selectFacility(facility)}
                        aria-pressed={selectedId === facility.id}
                        className="min-w-0 flex-1 px-4 py-2.5 text-left hover:bg-slate-50"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="line-clamp-1 text-sm font-medium text-slate-800">
                            {facility.facility_name}
                          </span>
                          <span
                            className="mt-1 h-2 w-2 shrink-0 rounded-full"
                            style={{
                              backgroundColor:
                                RISK_MARKER_COLORS[normalizeRisk(facility.latest_prediction?.risk_category)],
                            }}
                            aria-hidden="true"
                          />
                        </div>
                        <p className="text-xs text-slate-500">
                          {facility.city}, {facility.state} · {ORIGIN_LABELS[facility.data_origin]} ·
                          failure {formatPercent(facility.latest_prediction?.failure_probability)}
                        </p>
                      </button>
                      <Link
                        to={`/facilities/${facility.id}`}
                        className="mr-3 mt-2.5 shrink-0 text-[11px] font-semibold text-brand-700 hover:underline"
                      >
                        Details
                      </Link>
                    </div>
                  </li>
                ))}
              {filtered.length === 0 ? (
                <li className="px-4 py-8 text-center text-sm text-slate-500">
                  No facilities match the selected filters.
                </li>
              ) : null}
            </ul>
          </div>
        </div>

        <div className="lg:col-span-3">
          {mappable.length === 0 ? (
            <div className="card-pad flex h-[540px] flex-col items-center justify-center text-center">
              <MapPin className="h-10 w-10 text-slate-300" aria-hidden="true" />
              <p className="mt-3 text-sm font-medium text-slate-700">No markers match the current filters</p>
              <p className="mt-1 text-xs text-slate-500">
                {filtered.length
                  ? "Matching facilities have no stored coordinates."
                  : "Broaden the state, category or availability selection."}
              </p>
            </div>
          ) : (
            <IndiaMap
              facilities={mappable}
              height="600px"
              selectedId={selectedId}
              onSelect={handleMapSelect}
              focus={focus}
              distances={nearbyDistances}
              userLocation={userLocation}
            />
          )}
          {withoutCoordinates > 0 ? (
            <p className="mt-2 text-xs text-amber-700">
              {formatNumber(withoutCoordinates)} matching facilit
              {withoutCoordinates === 1 ? "y has" : "ies have"} no stored coordinates and cannot be
              placed on the map.
            </p>
          ) : null}
          <div className="mt-3 flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5 text-red-500" aria-hidden="true" />
              {formatNumber(highRiskCount)} high or critical risk facilities visible
            </span>
            <span className="inline-flex items-center gap-1.5">
              <RiskBadge risk="Critical" />
              markers coloured by predicted risk
            </span>
            <Link to="/facilities" className="ml-auto font-semibold text-brand-700 hover:underline">
              Browse facility list →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
