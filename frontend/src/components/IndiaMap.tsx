import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet";
import { Link } from "react-router-dom";
import type { Facility } from "@/types/api";
import {
  RISK_MARKER_COLORS,
  formatDecimal,
  formatPercent,
  normalizeRisk,
} from "@/utils/format";

interface IndiaMapProps {
  facilities: Facility[];
  height?: string;
  className?: string;
  showLegend?: boolean;
}

const INDIA_CENTER: [number, number] = [22.8, 80.2];

export function IndiaMap({ facilities, height = "540px", className = "", showLegend = true }: IndiaMapProps) {
  return (
    <div className={`overflow-hidden rounded-2xl border border-slate-200 ${className}`}>
      <MapContainer
        center={INDIA_CENTER}
        zoom={5}
        scrollWheelZoom
        style={{ height, width: "100%" }}
        attributionControl
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {facilities.map((facility) => {
          const risk = normalizeRisk(facility.latest_prediction?.risk_category);
          const color = RISK_MARKER_COLORS[risk];
          return (
            <CircleMarker
              key={facility.id}
              center={[facility.latitude, facility.longitude]}
              radius={7}
              pathOptions={{ color: "#ffffff", weight: 1.2, fillColor: color, fillOpacity: 0.85 }}
            >
              <Tooltip direction="top" offset={[0, -6]} opacity={1}>
                {facility.facility_name}
              </Tooltip>
              <Popup>
                <div className="min-w-[200px] space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    {facility.facility_type}
                  </p>
                  <p className="text-sm font-semibold text-slate-900">{facility.facility_name}</p>
                  <p className="text-xs text-slate-500">
                    {facility.city}, {facility.state}
                  </p>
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
              </Popup>
            </CircleMarker>
          );
        })}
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
          <span className="ml-auto text-slate-400">Grey markers have no prediction snapshot</span>
        </div>
      ) : null}
    </div>
  );
}
