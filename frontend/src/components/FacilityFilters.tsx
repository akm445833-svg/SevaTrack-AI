import { useMemo } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";
import type { DataOrigin, FacilityFiltersMeta, VerificationStatus } from "@/types/api";
import { ORIGIN_LABELS, VERIFICATION_LABELS } from "./Provenance";

export interface FacilityFilterState {
  search: string;
  state: string;
  district: string;
  facilityType: string;
  verificationStatus: VerificationStatus | "";
  dataOrigin: DataOrigin | "";
  sort: string;
}

export const DEFAULT_FILTERS: FacilityFilterState = {
  search: "",
  state: "",
  district: "",
  facilityType: "",
  verificationStatus: "",
  dataOrigin: "",
  sort: "name",
};

interface FacilityFiltersProps {
  value: FacilityFilterState;
  meta: FacilityFiltersMeta | null;
  onChange: (next: FacilityFilterState) => void;
}

export function FacilityFilters({ value, meta, onChange }: FacilityFiltersProps) {
  const districts = useMemo(() => {
    if (!meta) return [];
    const entries = value.state
      ? meta.districts.filter((district) => district.state === value.state)
      : meta.districts;
    return Array.from(new Set(entries.map((entry) => entry.district))).sort((a, b) => a.localeCompare(b));
  }, [meta, value.state]);

  const set = (patch: Partial<FacilityFilterState>) => onChange({ ...value, ...patch });
  const hasFilters =
    Boolean(value.search) ||
    Boolean(value.state) ||
    Boolean(value.district) ||
    Boolean(value.facilityType) ||
    Boolean(value.verificationStatus) ||
    Boolean(value.dataOrigin);

  return (
    <div className="card-pad">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <SlidersHorizontal className="h-4 w-4 text-brand-600" aria-hidden="true" />
          Filter facilities
        </h2>
        {hasFilters ? (
          <button
            type="button"
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-800"
            onClick={() => onChange({ ...DEFAULT_FILTERS, sort: value.sort })}
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            Clear filters
          </button>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <label htmlFor="filter-search" className="label">
            Search
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <input
              id="filter-search"
              type="search"
              className="input pl-9"
              placeholder="Facility name or city…"
              value={value.search}
              onChange={(event) => set({ search: event.target.value })}
            />
          </div>
        </div>

        <div className="lg:col-span-2">
          <label htmlFor="filter-state" className="label">
            State
          </label>
          <select
            id="filter-state"
            className="input"
            value={value.state}
            onChange={(event) => set({ state: event.target.value, district: "" })}
          >
            <option value="">All states</option>
            {meta?.states.map((state) => (
              <option key={state} value={state}>
                {state}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label htmlFor="filter-district" className="label">
            District
          </label>
          <select
            id="filter-district"
            className="input"
            value={value.district}
            onChange={(event) => set({ district: event.target.value })}
          >
            <option value="">All districts</option>
            {districts.map((district) => (
              <option key={district} value={district}>
                {district}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label htmlFor="filter-type" className="label">
            Category
          </label>
          <select
            id="filter-type"
            className="input"
            value={value.facilityType}
            onChange={(event) => set({ facilityType: event.target.value })}
          >
            <option value="">All categories</option>
            {meta?.facility_types.map((entry) => (
              <option key={entry.facility_type} value={entry.facility_type}>
                {entry.facility_type} ({entry.count})
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label htmlFor="filter-sort" className="label">
            Sort by
          </label>
          <select
            id="filter-sort"
            className="input"
            value={value.sort}
            onChange={(event) => set({ sort: event.target.value })}
          >
            <option value="name">Name (A–Z)</option>
            <option value="state">State</option>
            <option value="reliability">Reliability (high → low)</option>
            <option value="availability">Availability (high → low)</option>
            <option value="risk">Failure risk (high → low)</option>
          </select>
        </div>
      </div>

      <div className="mt-3 grid gap-3 border-t border-slate-100 pt-3 sm:grid-cols-2 lg:grid-cols-12">
        <div className="lg:col-span-3">
          <label htmlFor="filter-verification" className="label">
            Verification
          </label>
          <select
            id="filter-verification"
            className="input"
            value={value.verificationStatus}
            onChange={(event) =>
              set({ verificationStatus: event.target.value as VerificationStatus | "" })
            }
          >
            <option value="">All verification states</option>
            {(meta?.verification_statuses ?? []).map((entry) => (
              <option key={entry.status} value={entry.status}>
                {VERIFICATION_LABELS[entry.status]} ({entry.count})
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-3">
          <label htmlFor="filter-origin" className="label">
            Data origin
          </label>
          <select
            id="filter-origin"
            className="input"
            value={value.dataOrigin}
            onChange={(event) => set({ dataOrigin: event.target.value as DataOrigin | "" })}
          >
            <option value="">All data origins</option>
            {(meta?.data_origins ?? []).map((entry) => (
              <option key={entry.origin} value={entry.origin}>
                {ORIGIN_LABELS[entry.origin]} ({entry.count})
              </option>
            ))}
          </select>
        </div>

        <p className="self-end text-xs text-slate-500 lg:col-span-6">
          Synthetic and unverified records stay clearly labelled. Only facilities reviewed by an
          administrator appear as verified.
        </p>
      </div>
    </div>
  );
}
