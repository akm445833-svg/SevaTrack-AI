import { useState } from "react";
import {
  Building2,
  ChevronRight,
  Database,
  Layers,
  MapPin,
  RefreshCw,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import {
  getGeoCoverage,
  getHierarchyChildren,
  getHierarchyStates,
} from "@/services/geoService";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { StatCard } from "@/components/StatCard";
import { formatDateTime, formatNumber, formatPercent } from "@/utils/format";

function completenessPercent(value: number, total: number): number {
  if (total <= 0) return 0;
  return (value / total) * 100;
}

function HierarchyBrowser() {
  const states = useFetch(() => getHierarchyStates(), []);
  const [stateName, setStateName] = useState<string | null>(null);
  const [districtName, setDistrictName] = useState<string | null>(null);
  const districts = useFetch(
    () => getHierarchyChildren(stateName ?? "", "district"),
    [stateName],
    { enabled: Boolean(stateName) },
  );
  const cities = useFetch(
    () => getHierarchyChildren(districtName ?? "", "city"),
    [districtName],
    { enabled: Boolean(districtName) },
  );

  return (
    <section className="card-pad" aria-label="Browse stored geography">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Browse stored geography</h2>
          <p className="mt-1 text-sm text-slate-500">
            States, districts and cities are read directly from stored facilities. Nothing is
            created while you browse.
          </p>
        </div>
        {states.data ? (
          <span className="text-xs text-slate-500">
            {formatNumber(states.data.nodes.length)} states
          </span>
        ) : null}
      </div>

      {states.loading ? <Spinner label="Loading states…" /> : null}
      {states.error ? (
        <ErrorState message={states.error} onRetry={states.refetch} title="States unavailable" />
      ) : null}
      {states.data && states.data.nodes.length === 0 ? (
        <EmptyState title="No states stored yet" description="Import facilities to populate geography." />
      ) : null}

      {states.data && states.data.nodes.length > 0 ? (
        <div className="mt-4 space-y-4">
          <div className="flex flex-wrap gap-2">
            {states.data.nodes.map((node) => (
              <button
                key={node.name}
                type="button"
                onClick={() => {
                  setStateName(node.name);
                  setDistrictName(null);
                }}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm transition ${
                  stateName === node.name
                    ? "border-brand-300 bg-brand-50 text-brand-800"
                    : "border-slate-200 text-slate-600 hover:border-brand-200 hover:text-brand-700"
                }`}
              >
                {node.name}
                <span className="text-xs text-slate-400">{formatNumber(node.facility_count)}</span>
              </button>
            ))}
          </div>

          {stateName ? (
            <div className="rounded-xl border border-slate-200 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Districts in {stateName}
              </p>
              {districts.loading ? <Spinner label="Loading districts…" /> : null}
              {districts.error ? (
                <p className="mt-2 text-sm text-red-600" role="alert">
                  {districts.error}
                </p>
              ) : null}
              {districts.data ? (
                <div className="mt-2 flex flex-wrap gap-2">
                  {districts.data.nodes.map((node) => (
                    <button
                      key={node.name}
                      type="button"
                      onClick={() => setDistrictName(node.name)}
                      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-sm transition ${
                        districtName === node.name
                          ? "border-brand-300 bg-brand-50 text-brand-800"
                          : "border-slate-200 text-slate-600 hover:border-brand-200 hover:text-brand-700"
                      }`}
                    >
                      {node.name}
                      <span className="text-xs text-slate-400">
                        {formatNumber(node.facility_count)}
                      </span>
                    </button>
                  ))}
                  {districts.data.nodes.length === 0 ? (
                    <p className="text-sm text-slate-500">No districts stored for this state.</p>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}

          {stateName && districtName ? (
            <div className="rounded-xl border border-slate-200 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Cities in {districtName}
              </p>
              {cities.loading ? <Spinner label="Loading cities…" /> : null}
              {cities.error ? (
                <p className="mt-2 text-sm text-red-600" role="alert">
                  {cities.error}
                </p>
              ) : null}
              {cities.data ? (
                <div className="mt-2 flex flex-wrap gap-2">
                  {cities.data.nodes.map((node) => (
                    <span
                      key={node.name}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-sm text-slate-700"
                    >
                      {node.name}
                      <span className="text-xs text-slate-400">
                        {formatNumber(node.facility_count)}
                      </span>
                    </span>
                  ))}
                  {cities.data.nodes.length === 0 ? (
                    <p className="text-sm text-slate-500">No cities stored for this district.</p>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

export function CoveragePage() {
  const coverage = useFetch(() => getGeoCoverage(), []);

  if (coverage.loading) {
    return (
      <div className="container-page py-10">
        <Spinner label="Loading coverage…" />
      </div>
    );
  }

  if (coverage.error) {
    return (
      <div className="container-page py-10">
        <ErrorState
          title="Coverage unavailable"
          message={coverage.error}
          onRetry={coverage.refetch}
        />
      </div>
    );
  }

  const data = coverage.data;
  if (!data) return null;

  const localityPercent = completenessPercent(data.with_locality, data.total_facilities);
  const postalPercent = completenessPercent(data.with_postal_code, data.total_facilities);

  return (
    <div className="container-page space-y-6 py-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Data coverage</h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-600">
            Aggregated read-only from stored facility records. Use this view to see where data
            exists before planning an import.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">
            Generated {formatDateTime(data.generated_at)}
            {data.cached ? " · cached" : ""}
          </span>
          <button
            type="button"
            className="btn-secondary"
            onClick={coverage.refetch}
            aria-label="Refresh coverage"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard
          label="Facilities"
          value={formatNumber(data.total_facilities)}
          icon={Building2}
          tone="brand"
        />
        <StatCard label="States" value={formatNumber(data.total_states)} icon={MapPin} tone="green" />
        <StatCard
          label="Districts"
          value={formatNumber(data.total_districts)}
          icon={Layers}
          tone="amber"
        />
        <StatCard label="Cities" value={formatNumber(data.total_cities)} icon={Database} tone="slate" />
      </div>

      <section className="card-pad" aria-label="Locality and PIN completeness">
        <h2 className="text-base font-semibold text-slate-900">Locality and PIN completeness</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-slate-700">Facilities with a locality</span>
              <span className="text-slate-500">
                {formatNumber(data.with_locality)} / {formatNumber(data.total_facilities)}
              </span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-brand-600"
                style={{ width: `${localityPercent}%` }}
              />
            </div>
            <p className="mt-1 text-xs text-slate-500">{formatPercent(localityPercent)} coverage</p>
          </div>
          <div>
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-slate-700">Facilities with a PIN</span>
              <span className="text-slate-500">
                {formatNumber(data.with_postal_code)} / {formatNumber(data.total_facilities)}
              </span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-emerald-600"
                style={{ width: `${postalPercent}%` }}
              />
            </div>
            <p className="mt-1 text-xs text-slate-500">{formatPercent(postalPercent)} coverage</p>
          </div>
        </div>
        <div className="mt-4">
          <InlineNotice tone="info">
            {data.note} Locality and PIN are only shown when the source supplied them; a city name
            is never treated as a locality or a city-level PIN as authoritative.
          </InlineNotice>
        </div>
      </section>

      <section className="card overflow-hidden" aria-label="City coverage">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <h2 className="text-base font-semibold text-slate-900">Coverage by city</h2>
          <span className="text-xs text-slate-500">
            {formatNumber(data.cities.length)} cities with stored facilities
          </span>
        </div>
        {data.cities.length === 0 ? (
          <EmptyState
            title="No facilities stored yet"
            description="Coverage appears here after facilities are imported or created."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">State</th>
                  <th className="px-4 py-2.5 font-semibold">District</th>
                  <th className="px-4 py-2.5 font-semibold">City</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Facilities</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Locality</th>
                  <th className="px-4 py-2.5 text-right font-semibold">PIN</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Verified</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Unverified</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.cities.map((city) => (
                  <tr key={`${city.state}|${city.district}|${city.city}`} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 text-slate-700">{city.state}</td>
                    <td className="px-4 py-2.5 text-slate-700">{city.district}</td>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{city.city}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {formatNumber(city.facility_count)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {formatNumber(city.locality_count)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                      {formatNumber(city.postal_code_count)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-emerald-700">
                      {formatNumber(city.verified_count)}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-amber-700">
                      {formatNumber(city.unverified_count)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <HierarchyBrowser />

      <p className="flex items-center gap-1.5 text-xs text-slate-500">
        <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        Read-only aggregation. Missing locality or PIN values are reported as absent.
      </p>
    </div>
  );
}
