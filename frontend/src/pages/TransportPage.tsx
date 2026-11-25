import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ArrowRightLeft,
  Bus,
  Clock,
  MapPin,
  RefreshCw,
  Search,
  TrainFront,
  TramFront,
  TriangleAlert,
  X,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import {
  getBusRoute,
  getBusStop,
  getTrain,
  getTransportMeta,
  listBusRoutes,
  listBusStops,
  listRailwayStations,
  listTrains,
} from "@/services/transportService";
import type {
  BusRoute,
  BusStopDetail,
  RailwayStation,
  Train,
  TransportMeta,
} from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { formatDateTime, formatNumber, titleCase } from "@/utils/format";
import { safeExternalUrl } from "@/utils/url";

const PAGE_SIZE = 10;

type Tab = "routes" | "stops" | "trains" | "stations";

function LiveBadge({ meta, kind }: { meta: TransportMeta; kind: "bus" | "railway" }) {
  const status = kind === "bus" ? meta.live : meta.railway_live;
  return (
    <Badge tone={status.available ? "green" : "amber"}>
      <TriangleAlert className="h-3 w-3" aria-hidden="true" />
      {status.available ? "Live feed connected" : "Live tracking unavailable"}
    </Badge>
  );
}

function RouteStops({ route }: { route: BusRoute }) {
  if (route.stops.length === 0) {
    return <p className="text-xs text-slate-500">No stop sequence has been published for this route.</p>;
  }
  return (
    <ol className="mt-1 space-y-1">
      {route.stops.map((stop) => (
        <li key={`${stop.stop_id}-${stop.direction}-${stop.stop_sequence}`} className="flex items-center gap-2 text-xs text-slate-600">
          <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-slate-100 text-[10px] font-bold text-slate-600">
            {stop.stop_sequence}
          </span>
          <span className="font-medium text-slate-800">{stop.stop_name}</span>
          {stop.stop_code ? <span className="text-slate-400">({stop.stop_code})</span> : null}
        </li>
      ))}
    </ol>
  );
}

function RouteCard({ route }: { route: BusRoute }) {
  const sourceUrl = safeExternalUrl(route.source_url);
  const firstTrip = route.trips[0];
  const ModeIcon = route.route_type === "metro" ? TramFront : Bus;
  return (
    <article className="card-pad space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <ModeIcon className="h-4 w-4 text-brand-600" aria-hidden="true" />
            Route {route.short_name}
          </h3>
          <p className="text-xs text-slate-500">
            {route.long_name ?? route.description ?? "Published bus route"} · {titleCase(route.route_type)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {route.operator_name ? <Badge tone="sky">{route.operator_name}</Badge> : null}
          <Badge tone={route.is_active ? "green" : "slate"}>
            {route.is_active ? "Active" : "Inactive"}
          </Badge>
        </div>
      </div>

      <RouteStops route={route} />

      {firstTrip ? (
        <details className="rounded-xl bg-slate-50 px-3 py-2">
          <summary className="cursor-pointer text-xs font-semibold text-slate-700">
            First published trip · {firstTrip.headsign ?? route.long_name ?? "timetable"}
          </summary>
          <ul className="mt-2 space-y-1">
            {firstTrip.stop_times.map((stopTime) => (
              <li
                key={`${stopTime.stop_id}-${stopTime.stop_sequence}`}
                className="flex items-center justify-between gap-3 text-xs text-slate-600"
              >
                <span>{stopTime.stop_name}</span>
                <span className="font-mono text-slate-800">
                  {stopTime.departure_time ?? stopTime.arrival_time ?? "—"}
                </span>
              </li>
            ))}
          </ul>
        </details>
      ) : (
        <p className="text-xs text-slate-500">No trip timetable has been published for this route.</p>
      )}

      <p className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">{route.schedule_note}</p>
      <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
        {route.data_source_name ? <span>Source: {route.data_source_name}</span> : null}
        {sourceUrl ? (
          <a
            href={sourceUrl}
            target="_blank"
            rel="noreferrer noopener"
            className="font-semibold text-brand-700 hover:underline"
          >
            Source record
          </a>
        ) : null}
      </div>
    </article>
  );
}

function TrainCard({ train }: { train: Train }) {
  return (
    <article className="card-pad space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <TrainFront className="h-4 w-4 text-brand-600" aria-hidden="true" />
            {train.train_number} · {train.train_name}
          </h3>
          <p className="text-xs text-slate-500">
            {train.operator_name ?? "Operator not recorded"}
            {train.data_source_name ? ` · source: ${train.data_source_name}` : ""}
          </p>
        </div>
        <Badge tone={train.live.available ? "green" : "amber"}>
          {train.live.available ? "Live information available" : "Live running status unavailable"}
        </Badge>
      </div>

      {train.stops.length === 0 ? (
        <p className="text-xs text-slate-500">No station sequence has been published for this train.</p>
      ) : (
        <div className="overflow-x-auto thin-scrollbar">
          <table className="min-w-full divide-y divide-slate-100 text-xs">
            <thead>
              <tr className="table-head">
                <th className="px-2 py-1.5">#</th>
                <th className="px-2 py-1.5">Station</th>
                <th className="px-2 py-1.5">Arrival</th>
                <th className="px-2 py-1.5">Departure</th>
                <th className="px-2 py-1.5">Platform</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {train.stops.map((stop) => (
                <tr key={`${stop.station_id}-${stop.stop_sequence}`}>
                  <td className="px-2 py-1.5 text-slate-400">{stop.stop_sequence}</td>
                  <td className="px-2 py-1.5 font-medium text-slate-800">
                    {stop.station_name}
                    {stop.station_code ? (
                      <span className="ml-1 text-slate-400">({stop.station_code})</span>
                    ) : null}
                  </td>
                  <td className="px-2 py-1.5 font-mono text-slate-600">{stop.arrival_time ?? "—"}</td>
                  <td className="px-2 py-1.5 font-mono text-slate-600">{stop.departure_time ?? "—"}</td>
                  <td className="px-2 py-1.5 text-slate-600">{stop.platform ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {train.delays.length > 0 ? (
        <div>
          <p className="text-xs font-semibold text-slate-800">Recorded delay observations</p>
          <ul className="mt-1 space-y-1">
            {train.delays.slice(0, 5).map((delay) => (
              <li key={delay.id} className="text-xs text-slate-600">
                {delay.station_name ?? "Network"} · {delay.delay_minutes} min ·{" "}
                {formatDateTime(delay.recorded_at)} · {delay.source}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">{train.schedule_note}</p>
    </article>
  );
}

export function TransportPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawTab = searchParams.get("tab") ?? "routes";
  const tab: Tab = (["routes", "stops", "trains", "stations"] as const).includes(rawTab as Tab)
    ? (rawTab as Tab)
    : "routes";
  const routeId = Number(searchParams.get("route") ?? 0);
  const stopId = Number(searchParams.get("stop") ?? 0);
  const trainId = Number(searchParams.get("train") ?? 0);
  const stationId = Number(searchParams.get("station") ?? 0);
  const stopMode = searchParams.get("mode") ?? "all";

  const meta = useFetch(() => getTransportMeta(), []);
  const search = searchParams.get("q") ?? "";
  const debounced = useDebounce(search, 350);
  const page = Math.max(1, Number(searchParams.get("page") ?? 1));

  const setParam = (key: string, value: string | null) => {
    const params = new URLSearchParams(searchParams);
    if (value) params.set(key, value);
    else params.delete(key);
    if (key !== "page") params.delete("page");
    setSearchParams(params, { replace: true });
  };

  const setTab = (next: Tab) => {
    const params = new URLSearchParams(searchParams);
    params.set("tab", next);
    params.delete("page");
    params.delete("route");
    params.delete("stop");
    params.delete("train");
    params.delete("station");
    params.delete("mode");
    setSearchParams(params, { replace: true });
  };

  const routes = useFetch(
    () =>
      listBusRoutes({
        page,
        page_size: PAGE_SIZE,
        search: debounced || undefined,
      }),
    [page, debounced, tab],
    { enabled: tab === "routes" },
  );
  const stops = useFetch(
    () =>
      listBusStops({
        search: debounced || undefined,
        mode: stopMode === "bus" || stopMode === "metro" ? stopMode : undefined,
        limit: 100,
      }),
    [debounced, stopMode, tab],
    { enabled: tab === "stops" },
  );
  const trains = useFetch(
    () =>
      listTrains({
        page,
        page_size: PAGE_SIZE,
        search: debounced || undefined,
      }),
    [page, debounced, tab],
    { enabled: tab === "trains" },
  );
  const stations = useFetch(
    () => listRailwayStations({ search: debounced || undefined, limit: 100 }),
    [debounced, tab],
    { enabled: tab === "stations" },
  );

  const selectedStop = useFetch(() => getBusStop(stopId), [stopId], { enabled: stopId > 0 });
  const selectedRoute = useFetch(() => getBusRoute(routeId), [routeId], {
    enabled: routeId > 0,
  });
  const selectedTrain = useFetch(() => getTrain(trainId), [trainId], { enabled: trainId > 0 });
  const selectedStation = useMemo(
    () => (stations.data ?? []).find((station) => station.id === stationId) ?? null,
    [stations.data, stationId],
  );

  const hasContent =
    tab === "routes"
      ? (routes.data?.items.length ?? 0) > 0
      : tab === "stops"
        ? (stops.data?.length ?? 0) > 0
        : tab === "trains"
          ? (trains.data?.items.length ?? 0) > 0
          : (stations.data?.length ?? 0) > 0;

  const loading =
    tab === "routes"
      ? routes.loading
      : tab === "stops"
        ? stops.loading
        : tab === "trains"
          ? trains.loading
          : stations.loading;
  const error =
    tab === "routes"
      ? routes.error
      : tab === "stops"
        ? stops.error
        : tab === "trains"
          ? trains.error
          : stations.error;
  const refetch =
    tab === "routes"
      ? routes.refetch
      : tab === "stops"
        ? stops.refetch
        : tab === "trains"
          ? trains.refetch
          : stations.refetch;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Imported bus, metro and railway records. Timetables and live vehicle positions appear
            only when an authorised source or feed provides them.
          </p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <Bus className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Transport schedules
          </h2>
        </div>
        {meta.data ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <LiveBadge meta={meta.data} kind="bus" />
            <LiveBadge meta={meta.data} kind="railway" />
          </div>
        ) : null}
      </div>

      {meta.data ? (
        <div className="space-y-2">
          <InlineNotice tone="warning">{meta.data.schedule_disclaimer}</InlineNotice>
          <div className="grid gap-3 sm:grid-cols-5">
            {[
              { label: "Bus routes", value: meta.data.bus_routes },
              { label: "Bus stops", value: meta.data.bus_stops },
              { label: "Metro stations", value: meta.data.metro_stations },
              { label: "Trains", value: meta.data.trains },
              { label: "Railway stations", value: meta.data.railway_stations },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-slate-200 bg-white px-3 py-2">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  {item.label}
                </p>
                <p className="text-lg font-bold text-slate-900">{formatNumber(item.value)}</p>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1.5">
        {[
          { key: "routes" as const, label: "Bus routes", icon: Bus },
          { key: "stops" as const, label: "Bus stops", icon: MapPin },
          { key: "trains" as const, label: "Trains", icon: TrainFront },
          { key: "stations" as const, label: "Railway stations", icon: TramFront },
        ].map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key)}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-semibold transition ${
              tab === item.key ? "bg-brand-700 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <item.icon className="h-4 w-4" aria-hidden="true" />
            {item.label}
          </button>
        ))}
      </div>

      <div className="card-pad flex flex-wrap items-end gap-3">
        <div className="min-w-[240px] flex-1">
          <label htmlFor="transport-search" className="label">
            Search
          </label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="transport-search"
              type="search"
              className="input pl-9"
              value={search}
              placeholder={
                tab === "routes"
                  ? "Route number or name…"
                  : tab === "stops"
                    ? "Stop name or code…"
                    : tab === "trains"
                      ? "Train number or name…"
                      : "Station name or code…"
              }
              onChange={(event) => setParam("q", event.target.value || null)}
            />
          </div>
        </div>
        {tab === "stops" ? (
          <div className="min-w-[150px]">
            <label className="label" htmlFor="transport-stop-mode">Stop type</label>
            <select
              id="transport-stop-mode"
              className="input"
              value={stopMode}
              onChange={(event) => setParam("mode", event.target.value === "all" ? null : event.target.value)}
            >
              <option value="all">Bus and metro</option>
              <option value="bus">Bus stops</option>
              <option value="metro">Metro stations</option>
            </select>
          </div>
        ) : null}
        <button type="button" className="btn-secondary" onClick={refetch}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh
        </button>
      </div>

      {routeId > 0 ? (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Route detail</h3>
            <button type="button" className="btn-ghost px-2 py-1" onClick={() => setParam("route", null)} aria-label="Close route">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          {selectedRoute.loading ? (
            <Spinner label="Loading route…" />
          ) : selectedRoute.error ? (
            <ErrorState message={selectedRoute.error} onRetry={selectedRoute.refetch} />
          ) : selectedRoute.data ? (
            <RouteCard route={selectedRoute.data} />
          ) : null}
        </div>
      ) : null}

      {stopId > 0 ? (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Stop detail</h3>
            <button type="button" className="btn-ghost px-2 py-1" onClick={() => setParam("stop", null)} aria-label="Close stop">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          {selectedStop.loading ? (
            <Spinner label="Loading stop…" />
          ) : selectedStop.error ? (
            <ErrorState message={selectedStop.error} onRetry={selectedStop.refetch} />
          ) : selectedStop.data ? (
            <StopDetail detail={selectedStop.data} />
          ) : null}
        </div>
      ) : null}

      {trainId > 0 ? (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Train detail</h3>
            <button type="button" className="btn-ghost px-2 py-1" onClick={() => setParam("train", null)} aria-label="Close train">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          {selectedTrain.loading ? (
            <Spinner label="Loading train…" />
          ) : selectedTrain.error ? (
            <ErrorState message={selectedTrain.error} onRetry={selectedTrain.refetch} />
          ) : selectedTrain.data ? (
            <TrainCard train={selectedTrain.data} />
          ) : null}
        </div>
      ) : null}

      {stationId > 0 && selectedStation ? (
        <div className="card-pad space-y-1">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Station detail</h3>
            <button type="button" className="btn-ghost px-2 py-1" onClick={() => setParam("station", null)} aria-label="Close station">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <p className="text-base font-bold text-slate-900">
            {selectedStation.name} {selectedStation.code ? `(${selectedStation.code})` : ""}
          </p>
          <p className="text-xs text-slate-500">
            {[selectedStation.address, selectedStation.data_source_name].filter(Boolean).join(" · ") ||
              "No address has been published."}
          </p>
          <p className="text-xs text-slate-500">
            Station facilities are listed separately in the facility explorer.
          </p>
        </div>
      ) : null}

      {loading ? (
        <Spinner label="Loading schedules…" />
      ) : error ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : !hasContent ? (
        <div className="card-pad">
          <EmptyState
            title="No published transport records yet"
            description="Records appear after an administrator imports OpenStreetMap data or an authorised GTFS/railway dataset. SevaTrack never fabricates routes, stops, stations or times."
          />
        </div>
      ) : tab === "routes" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            {routes.data?.items.map((route) => (
              <div key={route.id} className="space-y-2">
                <RouteCard route={route} />
                <button
                  type="button"
                  className="btn-secondary w-full"
                  onClick={() => setParam("route", String(route.id))}
                >
                  Open full route schedule
                </button>
              </div>
            ))}
          </div>
          <Pagination
            page={routes.data?.page ?? 1}
            pages={routes.data?.pages ?? 1}
            total={routes.data?.total}
            onPageChange={(next) => setParam("page", String(next))}
          />
        </div>
      ) : tab === "stops" ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(stops.data ?? []).map((stop) => (
            <button
              key={stop.id}
              type="button"
              className="card-pad text-left transition hover:border-brand-300"
              onClick={() => setParam("stop", String(stop.id))}
            >
              <p className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                <MapPin className="h-4 w-4 text-brand-600" aria-hidden="true" />
                {stop.name}
              </p>
              <p className="mt-0.5 text-xs text-slate-500">
                {titleCase(stop.mode)}{stop.city ? ` · ${stop.city}` : ""}
                {stop.code ? ` · Code ${stop.code}` : ""}
                <span className="block">{stop.data_source_name ?? "Source not recorded"}</span>
              </p>
            </button>
          ))}
        </div>
      ) : tab === "trains" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            {trains.data?.items.map((train) => (
              <div key={train.id} className="space-y-2">
                <TrainCard train={train} />
                <button
                  type="button"
                  className="btn-secondary w-full"
                  onClick={() => setParam("train", String(train.id))}
                >
                  Open full train timetable
                </button>
              </div>
            ))}
          </div>
          <Pagination
            page={trains.data?.page ?? 1}
            pages={trains.data?.pages ?? 1}
            total={trains.data?.total}
            onPageChange={(next) => setParam("page", String(next))}
          />
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(stations.data ?? []).map((station) => (
            <StationButton
              key={station.id}
              station={station}
              onSelect={() => setParam("station", String(station.id))}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function StationButton({
  station,
  onSelect,
}: {
  station: RailwayStation;
  onSelect: () => void;
}) {
  return (
    <button type="button" className="card-pad text-left transition hover:border-brand-300" onClick={onSelect}>
      <p className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
        <TrainFront className="h-4 w-4 text-brand-600" aria-hidden="true" />
        {station.name}
      </p>
      <p className="mt-0.5 text-xs text-slate-500">
        {station.code ? `Code ${station.code} · ` : ""}
        {station.data_source_name ?? "Source not recorded"}
      </p>
    </button>
  );
}

function StopDetail({ detail }: { detail: BusStopDetail }) {
  return (
    <div className="card-pad space-y-3">
      <div>
        <h3 className="text-base font-bold text-slate-900">
          {detail.stop.name} {detail.stop.code ? `(${detail.stop.code})` : ""}
        </h3>
        <p className="text-xs text-slate-500">
          {[titleCase(detail.stop.mode), detail.stop.city, detail.stop.data_source_name]
            .filter(Boolean)
            .join(" · ") || "Source not recorded"}
        </p>
      </div>

      <div>
        <p className="flex items-center gap-1 text-xs font-semibold text-slate-800">
          <ArrowRightLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Routes serving this stop
        </p>
        {detail.routes.length === 0 ? (
          <p className="text-xs text-slate-500">No published route lists this stop.</p>
        ) : (
          <ul className="mt-1 space-y-1">
            {detail.routes.map((route) => (
              <li key={route.id} className="text-xs text-slate-600">
                <span className="font-semibold text-slate-800">Route {route.short_name}</span>
                {route.long_name ? ` · ${route.long_name}` : ""}
                {route.operator_name ? ` · ${route.operator_name}` : ""}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <p className="flex items-center gap-1 text-xs font-semibold text-slate-800">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          Upcoming scheduled departures
        </p>
        {detail.upcoming_departures.length === 0 ? (
          <p className="text-xs text-slate-500">
            No departures remain in today&apos;s published timetable. This is not a live absence signal.
          </p>
        ) : (
          <ul className="mt-1 space-y-1">
            {detail.upcoming_departures.map((departure, index) => (
              <li
                key={`${departure.route_id}-${departure.scheduled_time}-${index}`}
                className="flex items-center justify-between gap-3 text-xs text-slate-600"
              >
                <span>
                  Route {departure.route_short_name}
                  {departure.headsign ? ` → ${departure.headsign}` : ""}
                </span>
                <span className="font-mono text-slate-800">{departure.scheduled_time}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <p className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">
        {detail.schedule_note}
      </p>
    </div>
  );
}
