import type {
  BusRoute,
  BusRouteListResponse,
  BusStop,
  BusStopDetail,
  GTFSImportPreview,
  GTFSImportResult,
  RailwayImportPreview,
  RailwayImportResult,
  RailwayStation,
  Train,
  TrainListResponse,
  TransportMeta,
} from "@/types/api";
import { api } from "./api";

export interface RouteQuery {
  page?: number;
  page_size?: number;
  search?: string;
  route_type?: string;
  operator?: string;
  active_only?: boolean;
}

export interface StopQuery {
  search?: string;
  mode?: "bus" | "metro";
  latitude?: number;
  longitude?: number;
  radius_km?: number;
  limit?: number;
}

export interface TrainQuery {
  page?: number;
  page_size?: number;
  search?: string;
  station_id?: number;
  active_only?: boolean;
}

function params<T extends object>(query: T): Record<string, string | number | boolean> {
  return Object.fromEntries(
    Object.entries(query).filter(
      ([, value]) => value !== undefined && value !== "" && value !== null,
    ),
  ) as Record<string, string | number | boolean>;
}

export async function getTransportMeta(): Promise<TransportMeta> {
  const { data } = await api.get<TransportMeta>("/api/v1/transport/meta");
  return data;
}

export async function listBusRoutes(query: RouteQuery = {}): Promise<BusRouteListResponse> {
  const { data } = await api.get<BusRouteListResponse>("/api/v1/transport/routes", {
    params: params(query),
  });
  return data;
}

export async function getBusRoute(routeId: number): Promise<BusRoute> {
  const { data } = await api.get<BusRoute>(`/api/v1/transport/routes/${routeId}`);
  return data;
}

export async function listBusStops(query: StopQuery = {}): Promise<BusStop[]> {
  const { data } = await api.get<BusStop[]>("/api/v1/transport/stops", {
    params: params(query),
  });
  return data;
}

export async function getBusStop(stopId: number): Promise<BusStopDetail> {
  const { data } = await api.get<BusStopDetail>(`/api/v1/transport/stops/${stopId}`);
  return data;
}

export async function listRailwayStations(query: StopQuery = {}): Promise<RailwayStation[]> {
  const { data } = await api.get<RailwayStation[]>("/api/v1/transport/stations", {
    params: params(query),
  });
  return data;
}

export async function listTrains(query: TrainQuery = {}): Promise<TrainListResponse> {
  const { data } = await api.get<TrainListResponse>("/api/v1/transport/trains", {
    params: params(query),
  });
  return data;
}

export async function getTrain(trainId: number): Promise<Train> {
  const { data } = await api.get<Train>(`/api/v1/transport/trains/${trainId}`);
  return data;
}

// --- Administrator workflows ------------------------------------------------

export async function previewGTFS(sourceId: number, file: File): Promise<GTFSImportPreview> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<GTFSImportPreview>(
    `/api/v1/admin/transport/data-sources/${sourceId}/gtfs/preview`,
    form,
  );
  return data;
}

export async function commitGTFS(sourceId: number, file: File): Promise<GTFSImportResult> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<GTFSImportResult>(
    `/api/v1/admin/transport/data-sources/${sourceId}/gtfs/import`,
    form,
  );
  return data;
}

export async function previewRailway(
  sourceId: number,
  file: File,
): Promise<RailwayImportPreview> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<RailwayImportPreview>(
    `/api/v1/admin/transport/data-sources/${sourceId}/railway/preview`,
    form,
  );
  return data;
}

export async function commitRailway(
  sourceId: number,
  file: File,
): Promise<RailwayImportResult> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<RailwayImportResult>(
    `/api/v1/admin/transport/data-sources/${sourceId}/railway/import`,
    form,
  );
  return data;
}
