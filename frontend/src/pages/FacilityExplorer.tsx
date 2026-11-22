import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { MapPin, RefreshCw } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import { fetchFilterMeta, listFacilities } from "@/services/facilityService";
import {
  DEFAULT_FILTERS,
  FacilityFilters,
  type FacilityFilterState,
} from "@/components/FacilityFilters";
import { FacilityCard } from "@/components/FacilityCard";
import { Pagination } from "@/components/Pagination";
import { EmptyState, ErrorState, Spinner } from "@/components/Feedback";
import { formatNumber } from "@/utils/format";

const PAGE_SIZE = 12;

export function FacilityExplorer() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState<FacilityFilterState>(() => ({
    search: searchParams.get("search") ?? "",
    state: searchParams.get("state") ?? "",
    district: searchParams.get("district") ?? "",
    facilityType: searchParams.get("type") ?? "",
    verificationStatus: (searchParams.get("verification") ?? "") as FacilityFilterState["verificationStatus"],
    dataOrigin: (searchParams.get("origin") ?? "") as FacilityFilterState["dataOrigin"],
    sort: searchParams.get("sort") ?? "name",
  }));
  const [page, setPage] = useState(() => Math.max(1, Number(searchParams.get("page") ?? 1) || 1));
  const debouncedSearch = useDebounce(filters.search, 350);
  const [refreshToken, setRefreshToken] = useState(0);

  const meta = useFetch(() => fetchFilterMeta(), []);
  const facilities = useFetch(
    () =>
      listFacilities({
        page,
        page_size: PAGE_SIZE,
        search: debouncedSearch || undefined,
        state: filters.state || undefined,
        district: filters.district || undefined,
        facility_type: filters.facilityType || undefined,
        verification_status: filters.verificationStatus || undefined,
        data_origin: filters.dataOrigin || undefined,
        sort: filters.sort as "name" | "state" | "reliability" | "risk" | "availability",
      }),
    [
      page,
      debouncedSearch,
      filters.state,
      filters.district,
      filters.facilityType,
      filters.verificationStatus,
      filters.dataOrigin,
      filters.sort,
      refreshToken,
    ],
  );

  useEffect(() => {
    const next = new URLSearchParams();
    if (filters.search) next.set("search", filters.search);
    if (filters.state) next.set("state", filters.state);
    if (filters.district) next.set("district", filters.district);
    if (filters.facilityType) next.set("type", filters.facilityType);
    if (filters.verificationStatus) next.set("verification", filters.verificationStatus);
    if (filters.dataOrigin) next.set("origin", filters.dataOrigin);
    if (filters.sort !== "name") next.set("sort", filters.sort);
    if (page > 1) next.set("page", String(page));
    setSearchParams(next, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters, page]);

  const activeFilterCount = useMemo(
    () =>
      [
        filters.search,
        filters.state,
        filters.district,
        filters.facilityType,
        filters.verificationStatus,
        filters.dataOrigin,
      ].filter(Boolean).length,
    [filters],
  );

  const handleFilterChange = (next: FacilityFilterState) => {
    setFilters(next);
    setPage(1);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            {activeFilterCount > 0 ? `${activeFilterCount} active filter(s)` : "All public facility categories"}
          </p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">Facility Explorer</h2>
          <p className="mt-1 text-sm text-slate-500">
            Search facilities across Indian states and districts, then inspect AI predictions and history.
          </p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => {
            facilities.refetch();
            setRefreshToken((value) => value + 1);
          }}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh results
        </button>
      </div>

      <FacilityFilters value={filters} meta={meta.data} onChange={handleFilterChange} />

      {facilities.loading ? (
        <Spinner label="Loading facilities…" />
      ) : facilities.error ? (
        <ErrorState message={facilities.error} onRetry={facilities.refetch} />
      ) : !facilities.data || facilities.data.items.length === 0 ? (
        <div className="card-pad">
          <EmptyState
            title="No facilities match these filters"
            description="Try clearing a filter or searching for a different city or facility name."
            action={
              <button type="button" className="btn-secondary" onClick={() => handleFilterChange(DEFAULT_FILTERS)}>
                Clear all filters
              </button>
            }
          />
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-500">
              Showing{" "}
              <span className="font-semibold text-slate-800">
                {(facilities.data.page - 1) * facilities.data.page_size + 1}–
                {Math.min(
                  facilities.data.page * facilities.data.page_size,
                  facilities.data.total,
                )}
              </span>{" "}
              of <span className="font-semibold text-slate-800">{formatNumber(facilities.data.total)}</span>{" "}
              facilities
            </p>
            <p className="inline-flex items-center gap-1.5 text-xs text-slate-400">
              <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
              Predictions, not live status
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {facilities.data.items.map((facility) => (
              <FacilityCard key={facility.id} facility={facility} />
            ))}
          </div>

          <div className="card-pad">
            <Pagination
              page={facilities.data.page}
              pages={facilities.data.pages}
              total={facilities.data.total}
              onPageChange={(next) => {
                setPage(next);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
            />
          </div>
        </>
      )}
    </div>
  );
}
