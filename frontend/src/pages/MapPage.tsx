import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Filter, Map as MapIcon, MapPin, Search, ShieldAlert } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { fetchAllFacilitiesForMap, fetchFilterMeta } from "@/services/facilityService";
import { IndiaMap } from "@/components/IndiaMap";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { RiskBadge } from "@/components/Badge";
import { ORIGIN_LABELS } from "@/components/Provenance";
import {
  formatDecimal,
  formatNumber,
  formatPercent,
  normalizeRisk,
  RISK_MARKER_COLORS,
} from "@/utils/format";

export function MapPage() {
  const facilities = useFetch(() => fetchAllFacilitiesForMap(600), []);
  const meta = useFetch(() => fetchFilterMeta(), []);
  const [type, setType] = useState("");
  const [risk, setRisk] = useState("");
  const [search, setSearch] = useState("");
  const [state, setState] = useState("");
  const [origin, setOrigin] = useState("");
  const [verification, setVerification] = useState("");

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (facilities.data ?? []).filter((facility) => {
      if (type && facility.facility_type !== type) return false;
      if (state && facility.state !== state) return false;
      if (origin && facility.data_origin !== origin) return false;
      if (verification && facility.verification_status !== verification) return false;
      if (risk && normalizeRisk(facility.latest_prediction?.risk_category) !== risk) return false;
      if (
        term &&
        !facility.facility_name.toLowerCase().includes(term) &&
        !facility.city.toLowerCase().includes(term)
      ) {
        return false;
      }
      return true;
    });
  }, [facilities.data, type, risk, state, origin, verification, search]);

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

  if (facilities.loading) return <Spinner label="Loading facility coordinates…" />;
  if (facilities.error) return <ErrorState message={facilities.error} onRetry={facilities.refetch} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Leaflet · OpenStreetMap · {formatNumber(filtered.length)} facilities shown</p>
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
        Markers show <strong>predicted</strong> 7-day failure risk and availability from the latest model
        snapshots. This map does not display verified live facility status.
      </InlineNotice>

      <div className="grid gap-5 lg:grid-cols-4">
        <div className="space-y-4 lg:col-span-1">
          <div className="card-pad space-y-3">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Filter className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Map filters
            </h3>
            <div>
              <label htmlFor="map-search" className="label">
                Search
              </label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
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
            {(search || state || type || risk || origin || verification) ? (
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
                }}
              >
                Reset filters
              </button>
            ) : null}
          </div>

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
                  <li key={facility.id}>
                    <Link to={`/facilities/${facility.id}`} className="block px-4 py-2.5 hover:bg-slate-50">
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
                        {facility.city}, {facility.state} · {ORIGIN_LABELS[facility.data_origin]} · failure{" "}
                        {formatPercent(facility.latest_prediction?.failure_probability)}
                      </p>
                    </Link>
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
          {filtered.length === 0 ? (
            <div className="card-pad flex h-[540px] flex-col items-center justify-center text-center">
              <MapPin className="h-10 w-10 text-slate-300" aria-hidden="true" />
              <p className="mt-3 text-sm font-medium text-slate-700">No markers match the current filters</p>
              <p className="mt-1 text-xs text-slate-500">Broaden the state, category or risk selection.</p>
            </div>
          ) : (
            <IndiaMap facilities={filtered} height="600px" />
          )}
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
