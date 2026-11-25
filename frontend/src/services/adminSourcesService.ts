import type {
  DataSource,
  DataSourceDeleteResult,
  DataSourcePayload,
  FacilityImage,
  FacilityImageReviewPayload,
  ImportHistory,
  MissingPhotoCount,
  OsmImportPreview,
  OsmImportRequest,
  OsmImportResult,
} from "@/types/api";
import { api } from "./api";

export async function listDataSources(): Promise<DataSource[]> {
  const { data } = await api.get<DataSource[]>("/api/v1/admin/data-sources");
  return data;
}

export async function createDataSource(payload: DataSourcePayload): Promise<DataSource> {
  const { data } = await api.post<DataSource>("/api/v1/admin/data-sources", payload);
  return data;
}

export async function updateDataSource(
  sourceId: number,
  payload: Partial<DataSourcePayload>,
): Promise<DataSource> {
  const { data } = await api.put<DataSource>(`/api/v1/admin/data-sources/${sourceId}`, payload);
  return data;
}

export async function deleteDataSource(
  sourceId: number,
  detachFacilities = false,
): Promise<DataSourceDeleteResult> {
  const { data } = await api.delete<DataSourceDeleteResult>(
    `/api/v1/admin/data-sources/${sourceId}`,
    { params: { detach_facilities: detachFacilities } },
  );
  return data;
}

export async function previewOsmImport(
  sourceId: number,
  payload: OsmImportRequest,
): Promise<OsmImportPreview> {
  const { data } = await api.post<OsmImportPreview>(
    `/api/v1/admin/data-sources/${sourceId}/osm/preview`,
    payload,
  );
  return data;
}

export async function commitOsmImport(
  sourceId: number,
  payload: OsmImportRequest,
): Promise<OsmImportResult> {
  const { data } = await api.post<OsmImportResult>(
    `/api/v1/admin/data-sources/${sourceId}/osm/import`,
    payload,
  );
  return data;
}

export async function getImportHistory(params: {
  limit?: number;
  source_id?: number;
  status?: "succeeded" | "partial" | "failed";
} = {}): Promise<ImportHistory> {
  const filtered = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined),
  );
  const { data } = await api.get<ImportHistory>("/api/v1/admin/import-runs", {
    params: filtered,
  });
  return data;
}

export async function listPhotoReviewQueue(
  status: "pending" | "approved" | "rejected" | "all" = "pending",
): Promise<FacilityImage[]> {
  const { data } = await api.get<FacilityImage[]>("/api/v1/admin/images/review", {
    params: { status },
  });
  return data;
}

export async function reviewFacilityPhoto(
  imageId: number,
  payload: FacilityImageReviewPayload,
): Promise<FacilityImage> {
  const { data } = await api.post<FacilityImage>(
    `/api/v1/admin/images/${imageId}/review`,
    payload,
  );
  return data;
}

export async function getMissingPhotoCount(): Promise<MissingPhotoCount> {
  const { data } = await api.get<MissingPhotoCount>("/api/v1/admin/photos/missing-count");
  return data;
}
