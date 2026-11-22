import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import { Link } from "react-router-dom";
import type { Facility } from "@/types/api";
import {
  INDIA_CENTER,
  INDIA_ZOOM,
  MAP_TILE_ATTRIBUTION,
  MAP_TILE_URL,
} from "@/utils/mapConfig";
import { formatDistance } from "@/utils/geo";
import { ORIGIN_LABELS } from "@/components/Provenance";
import {
  RISK_MARKER_COLORS,
  formatDecimal,
  formatPercent,
  normalizeRisk,
} from "@/utils/format";

export interface MapFocus {
  latitude: number;
  longitude: number;
  zoom?: number;
  key: number;
}

export interface MapUserLocation {
  latitude: number;
  longitude: number;
  accuracy?: number | null;
}

interface IndiaMapProps {
  facilities: Facility[];
  height?: string;
  className?: string;
  showLegend?: boolean;
  selectedId?: number | null;
  onSelect?: (facility: Facility) => void;
  focus?: MapFocus | null;
  distances?: Record<number, number>;
  userLocation?: MapUserLocation | null;
}

interface ClusterGroup {
  key: string;
  latitude: number;
  longitude: number;
  facilities: Facility[];
}

function hasCoordinates(facility: Facility): boolean {
  return (
    typeof facility.latitude === "number" &&
    typeof facility.longitude === "number" &&
    Number.isFinite(facility.latitude) &&
    Number.isFinite(facility.longitude)
  );
}

function clusterFacilities(facilities: Facility[], zoom: number): ClusterGroup[] {
  // 22.5 degrees per zoom level approximates the on-screen size of a marker,
  // so nearby markers group only while they would visually overlap.
  const cellSize = 22.5 / Math.pow(2, zoom);
  const groups = new Map<string, Facility[]>();
  for (const facility of facilities) {
    if (!hasCoordinates(facility)) continue;
    const cellX = Math.floor((facility.longitude + 180) / cellSize);
    const cellY = Math.floor((facility.latitude + 90) / cellSize);
    const key = `${cellX}:${cellY}`;
    const bucket = groups.get(key);
    if (bucket) bucket.push(facility);
    else groups.set(key, [facility]);
  }
  return [...groups.entries()].map(([key, members]) => ({
    key,
    latitude: members.reduce((sum, facility) => sum + facility.latitude, 0) / members.length,
    longitude: members.reduce((sum, facility) => sum + facility.longitude, 0) / members.length,
    facilities: members,
  }));
}

function verificationTone(status: Facility["verification_status"]): {
  label: string;
  className: string;
} {
  if (status === "verified") {
    return { label: "Verified record", className: "bg-emerald-50 text-emerald-700 ring-emerald-200" };
  }
  if (status === "rejected") {
    return { label: "Rejected record", className: "bg-red-50 text-red-700 ring-red-200" };
  }
  return { label: "Unverified", className: "bg-slate-100 text-slate-600 ring-slate-200" };
}

function VerificationTag({ status }: { status: Facility["verification_status"] }) {
  const tone = verificationTone(status);
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ring-inset ${tone.className}`}
    >
      {tone.label}
    </span>
  );
}

function FacilityPopup({ facility, distance }: { facility: Facility; distance?: number }) {
  return (
    <div className="min-w-[220px] space-y-1.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <VerificationTag status={facility.verification_status} />
        <span className="inline-flex items-center rounded-full bg-violet-50 px-2 py-0.5 text-[10px] font-semibold text-violet-700 ring-1 ring-inset ring-violet-200">
          {ORIGIN_LABELS[facility.data_origin] ?? facility.data_origin}
        </span>
      </div>
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        {facility.facility_type}
      </p>
      <p className="text-sm font-semibold text-slate-900">{facility.facility_name}</p>
      <p className="text-xs text-slate-500">
        {facility.city}, {facility.state}
      </p>
      {distance !== undefined ? (
        <p className="text-xs font-semibold text-brand-700">
          {formatDistance(distance)} away (straight line)
        </p>
      ) : null}
      <div className="grid grid-cols-2 gap-1 pt-1 text-xs">
        <span className="text-slate-500">Availability</span>
        <span className="font-semibold text-slate-800">
          {formatPercent(facility.latest_prediction?.availability_probability)}
        </span>
        <span className="text-slate-500">Reliability</span>
        <span className="font-semibold text-slate-800">
          {formatDecimal(facility.latest_prediction?.reliability_score)}
        </span>
        <span className="text-slate-500">Failure risk</span>
        <span className="font-semibold text-slate-800">
          {formatPercent(facility.latest_prediction?.failure_probability)}
        </span>
      </div>
      <p className="pt-1 text-[11px] font-medium text-slate-400">
        Predicted values — not live operational status
      </p>
      <Link to={`/facilities/${facility.id}`} className="link text-xs">
        Open facility details →
      </Link>
    </div>
  );
}

function FacilityMarker({
  facility,
  selected,
  distance,
  onSelect,
}: {
  facility: Facility;
  selected: boolean;
  distance?: number;
  onSelect?: (facility: Facility) => void;
}) {
  const risk = normalizeRisk(facility.latest_prediction?.risk_category);
  const color = RISK_MARKER_COLORS[risk];
  const verified = facility.verification_status === "verified";
  const rejected = facility.verification_status === "rejected";
  return (
    <>
      {selected ? (
        <CircleMarker
          center={[facility.latitude, facility.longitude]}
          radius={15}
          pathOptions={{ color: "#0f766e", weight: 2, fillColor: "#0f766e", fillOpacity: 0.12 }}
          interactive={false}
        />
      ) : null}
      <CircleMarker
        center={[facility.latitude, facility.longitude]}
        radius={selected ? 9 : 7}
        pathOptions={{
          color: verified ? "#0f766e" : rejected ? "#475569" : "#ffffff",
          weight: verified ? 2.6 : 1.3,
          dashArray: verified ? undefined : "3 2",
          fillColor: color,
          fillOpacity: 0.88,
        }}
        eventHandlers={onSelect ? { click: () => onSelect(facility) } : undefined}
      >
        <Tooltip direction="top" offset={[0, -6]} opacity={1}>
          {facility.facility_name}
        </Tooltip>
        <Popup>
          <FacilityPopup facility={facility} distance={distance} />
        </Popup>
      </CircleMarker>
    </>
  );
}

function ClusterMarker({
  group,
  onSelect,
}: {
  group: ClusterGroup;
  onSelect?: (facility: Facility) => void;
}) {
  const count = group.facilities.length;
  const radius = Math.min(26, 13 + Math.log2(count) * 4);
  const preview = group.facilities.slice(0, 8);
  return (
    <CircleMarker
      center={[group.latitude, group.longitude]}
      radius={radius}
      pathOptions={{ color: "#0f766e", weight: 2, fillColor: "#0f766e", fillOpacity: 0.32 }}
    >
      <Tooltip permanent direction="center" className="sevatrack-cluster-tooltip" opacity={1}>
        <span className="text-xs font-bold">{count}</span>
      </Tooltip>
      <Popup>
        <div className="min-w-[220px] space-y-1">
          <p className="text-sm font-semibold text-slate-900">{count} facilities in this area</p>
          <p className="text-[11px] text-slate-500">Zoom in or pick a facility below.</p>
          <div className="max-h-52 space-y-0.5 overflow-y-auto pt-1">
            {preview.map((facility) => (
              <button
                key={facility.id}
                type="button"
                onClick={() => onSelect?.(facility)}
                className="block w-full rounded px-1.5 py-1 text-left text-xs text-slate-700 hover:bg-slate-100"
              >
                {facility.facility_name}
                <span className="text-slate-400"> · {facility.city}</span>
              </button>
            ))}
          </div>
          {count > preview.length ? (
            <p className="text-[11px] text-slate-400">…and {count - preview.length} more</p>
          ) : null}
        </div>
      </Popup>
    </CircleMarker>
  );
}

function FacilityLayer({
  facilities,
  selectedId,
  distances,
  onSelect,
}: {
  facilities: Facility[];
  selectedId?: number | null;
  distances?: Record<number, number>;
  onSelect?: (facility: Facility) => void;
}) {
  const map = useMap();
  const [zoom, setZoom] = useState(map.getZoom());
  useMapEvents({
    zoomend: () => setZoom(map.getZoom()),
  });
  const clusters = useMemo(() => clusterFacilities(facilities, zoom), [facilities, zoom]);

  return (
    <>
      {clusters.map((group) =>
        group.facilities.length === 1 ? (
          <FacilityMarker
            key={`marker-${group.facilities[0].id}`}
            facility={group.facilities[0]}
            selected={group.facilities[0].id === selectedId}
            distance={distances?.[group.facilities[0].id]}
            onSelect={onSelect}
          />
        ) : (
          <ClusterMarker key={`cluster-${group.key}`} group={group} onSelect={onSelect} />
        ),
      )}
    </>
  );
}

function MapFocusController({ focus }: { focus?: MapFocus | null }) {
  const map = useMap();
  useEffect(() => {
    if (!focus) return;
    map.flyTo([focus.latitude, focus.longitude], focus.zoom ?? 11, { duration: 0.8 });
  }, [map, focus]);
  return null;
}

export function IndiaMap({
  facilities,
  height = "540px",
  className = "",
  showLegend = true,
  selectedId = null,
  onSelect,
  focus = null,
  distances,
  userLocation = null,
}: IndiaMapProps) {
  const mappable = useMemo(() => facilities.filter(hasCoordinates), [facilities]);

  return (
    <div className={`overflow-hidden rounded-2xl border border-slate-200 ${className}`}>
      <MapContainer
        center={INDIA_CENTER}
        zoom={INDIA_ZOOM}
        scrollWheelZoom
        style={{ height, width: "100%" }}
        attributionControl
      >
        <TileLayer attribution={MAP_TILE_ATTRIBUTION} url={MAP_TILE_URL} />
        <MapFocusController focus={focus} />
        <FacilityLayer
          facilities={mappable}
          selectedId={selectedId}
          distances={distances}
          onSelect={onSelect}
        />
        {userLocation ? (
          <CircleMarker
            center={[userLocation.latitude, userLocation.longitude]}
            radius={8}
            pathOptions={{ color: "#1d4ed8", weight: 3, fillColor: "#3b82f6", fillOpacity: 0.4 }}
          >
            <Tooltip direction="top" offset={[0, -8]} opacity={1}>
              Your approximate location
            </Tooltip>
            <Popup>
              <div className="space-y-1 text-xs">
                <p className="text-sm font-semibold text-slate-900">Your approximate location</p>
                <p className="text-slate-500">
                  Shared by your browser for this session only. This is not a facility.
                </p>
              </div>
            </Popup>
          </CircleMarker>
        ) : null}
      </MapContainer>
      {showLegend ? (
        <div className="flex flex-wrap items-center gap-4 border-t border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
          <span className="font-semibold text-slate-700">Predicted 7-day risk</span>
          {(["Low", "Moderate", "High", "Critical"] as const).map((level) => (
            <span key={level} className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full ring-1 ring-white"
                style={{ backgroundColor: RISK_MARKER_COLORS[level] }}
                aria-hidden="true"
              />
              {level}
            </span>
          ))}
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full border-2 border-brand-700" aria-hidden="true" />
            Verified record
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full border border-dashed border-slate-400" aria-hidden="true" />
            Unverified
          </span>
          <span className="ml-auto text-slate-400">
            Nearby markers group into clusters · grey markers have no prediction
          </span>
        </div>
      ) : null}
    </div>
  );
}
