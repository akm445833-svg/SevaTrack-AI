import type {
  DataOrigin,
  FacilityImportPreview,
  FacilityImportResult,
  FacilityListResponse,
  VerificationEvent,
  VerificationResult,
  VerificationStatus,
} from "@/types/api";
import { api } from "./api";

export const MAX_IMPORT_BYTES = 5 * 1024 * 1024;

export interface ImportOptions {
  data_origin: DataOrigin;
  source_name: string;
  source_url: string;
}

function buildFormData(file: File, options: ImportOptions): FormData {
  const form = new FormData();
  form.append("file", file);
  form.append("data_origin", options.data_origin);
  if (options.source_name.trim()) form.append("source_name", options.source_name.trim());
  if (options.source_url.trim()) form.append("source_url", options.source_url.trim());
  return form;
}

export async function previewFacilityImport(
  file: File,
  options: ImportOptions,
): Promise<FacilityImportPreview> {
  const { data } = await api.post<FacilityImportPreview>(
    "/api/v1/admin/facilities/import/preview",
    buildFormData(file, options),
  );
  return data;
}

export async function commitFacilityImport(
  file: File,
  options: ImportOptions,
): Promise<FacilityImportResult> {
  const { data } = await api.post<FacilityImportResult>(
    "/api/v1/admin/facilities/import",
    buildFormData(file, options),
  );
  return data;
}

export interface ReviewQueueQuery {
  page?: number;
  page_size?: number;
  search?: string;
  verification_status?: VerificationStatus;
  data_origin?: DataOrigin;
  sort?: "name" | "state" | "reliability" | "risk" | "availability";
}

export async function getReviewQueue(query: ReviewQueueQuery = {}): Promise<FacilityListResponse> {
  const params = Object.fromEntries(
    Object.entries(query).filter(([, value]) => value !== undefined && value !== "" && value !== null),
  );
  const { data } = await api.get<FacilityListResponse>("/api/v1/admin/facilities/review", { params });
  return data;
}

export async function decideFacilityVerification(
  facilityId: number,
  action: "verify" | "reject",
  note: string,
): Promise<VerificationResult> {
  const { data } = await api.post<VerificationResult>(
    `/api/v1/admin/facilities/${facilityId}/verification`,
    { action, note: note.trim() || null },
  );
  return data;
}

export async function getVerificationHistory(facilityId: number): Promise<VerificationEvent[]> {
  const { data } = await api.get<VerificationEvent[]>(
    `/api/v1/admin/facilities/${facilityId}/verification-history`,
  );
  return data;
}
