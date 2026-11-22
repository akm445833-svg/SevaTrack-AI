import type {
  AvailabilityFilter,
  DataOrigin,
  Facility,
  FacilityDetail,
  FacilityFiltersMeta,
  FacilityFormValues,
  FacilityHistory,
  FacilityImage,
  FacilityListResponse,
  NearbyFacility,
  OperationalRecord,
  VerificationStatus,
} from "@/types/api";
import { API_BASE_URL, api } from "./api";

export interface FacilityQuery {
  page?: number;
  page_size?: number;
  search?: string;
  state?: string;
  district?: string;
  facility_type?: string;
  verification_status?: VerificationStatus;
  data_origin?: DataOrigin;
  sort?: "name" | "state" | "reliability" | "risk" | "availability";
}

export async function listFacilities(query: FacilityQuery = {}): Promise<FacilityListResponse> {
  const params = Object.fromEntries(
    Object.entries(query).filter(([, value]) => value !== undefined && value !== "" && value !== null),
  );
  const { data } = await api.get<FacilityListResponse>("/api/v1/facilities", { params });
  return data;
}

export async function fetchFilterMeta(): Promise<FacilityFiltersMeta> {
  const { data } = await api.get<FacilityFiltersMeta>("/api/v1/facilities/meta/filters");
  return data;
}

export async function getFacility(facilityId: number): Promise<FacilityDetail> {
  const { data } = await api.get<FacilityDetail>(`/api/v1/facilities/${facilityId}`);
  return data;
}

export async function getFacilityHistory(facilityId: number, days = 120): Promise<FacilityHistory> {
  const { data } = await api.get<FacilityHistory>(`/api/v1/facilities/${facilityId}/history`, {
    params: { days },
  });
  return data;
}

export async function createFacility(values: FacilityFormValues): Promise<Facility> {
  const { data } = await api.post<Facility>("/api/v1/facilities", values);
  return data;
}

export async function updateFacility(
  facilityId: number,
  values: Partial<FacilityFormValues>,
): Promise<FacilityDetail> {
  const { data } = await api.put<FacilityDetail>(`/api/v1/facilities/${facilityId}`, values);
  return data;
}

export async function deleteFacility(facilityId: number): Promise<{ message: string }> {
  const { data } = await api.delete<{ message: string }>(`/api/v1/facilities/${facilityId}`);
  return data;
}

export interface OperationalRecordPayload {
  recorded_at: string;
  operational_status: string;
  uptime_hours: number;
  downtime_hours: number;
  utilization_rate: number;
  data_source?: string;
}

export interface OperationalRecordResponse {
  record: OperationalRecord;
  prediction_refreshed: boolean;
  message: string;
}

export async function addOperationalRecord(
  facilityId: number,
  payload: OperationalRecordPayload,
): Promise<OperationalRecordResponse> {
  const { data } = await api.post<OperationalRecordResponse>(
    `/api/v1/facilities/${facilityId}/records`,
    payload,
  );
  return data;
}

export async function listOperationalRecords(
  facilityId: number,
  limit = 60,
): Promise<OperationalRecord[]> {
  const { data } = await api.get<OperationalRecord[]>(`/api/v1/facilities/${facilityId}/records`, {
    params: { limit },
  });
  return data;
}

export async function fetchAllFacilitiesForMap(maxFacilities = 600): Promise<Facility[]> {
  const pageSize = 100;
  const facilities: Facility[] = [];
  let page = 1;
  while (facilities.length < maxFacilities) {
    const response = await listFacilities({ page, page_size: pageSize, sort: "risk" });
    facilities.push(...response.items);
    if (page >= response.pages || response.items.length === 0) break;
    page += 1;
  }
  return facilities.slice(0, maxFacilities);
}

export async function listFacilityImages(facilityId: number): Promise<FacilityImage[]> {
  const { data } = await api.get<FacilityImage[]>(`/api/v1/facilities/${facilityId}/images`);
  return data;
}

export async function uploadFacilityImage(
  facilityId: number,
  file: File,
  caption?: string,
): Promise<FacilityImage> {
  const form = new FormData();
  form.append("file", file);
  if (caption) form.append("caption", caption);
  const { data } = await api.post<FacilityImage>(
    `/api/v1/facilities/${facilityId}/images`,
    form,
  );
  return data;
}

export async function deleteFacilityImage(
  facilityId: number,
  imageId: number,
): Promise<void> {
  await api.delete(`/api/v1/facilities/${facilityId}/images/${imageId}`);
}

export function facilityImageUrl(facilityId: number, imageId: number): string {
  return `${API_BASE_URL}/api/v1/facilities/${facilityId}/images/${imageId}/content`;
}

export interface NearbyQuery {
  latitude: number;
  longitude: number;
  radius_km?: number;
  limit?: number;
  facility_type?: string;
  availability?: AvailabilityFilter;
  search?: string;
}

export async function listNearbyFacilities(query: NearbyQuery): Promise<NearbyFacility[]> {
  const params = Object.fromEntries(
    Object.entries(query).filter(([, value]) => value !== undefined && value !== "" && value !== null),
  );
  const { data } = await api.get<NearbyFacility[]>("/api/v1/facilities/nearby", { params });
  return data;
}
