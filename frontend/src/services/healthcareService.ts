import type {
  Doctor,
  DoctorAffiliationPayload,
  DoctorImportPreview,
  DoctorImportResult,
  DoctorListResponse,
  DoctorPayload,
  HealthcareMeta,
  Hospital,
  HospitalListResponse,
  HospitalProfilePayload,
  OPDSchedule,
  OPDSchedulePayload,
  Specialization,
  VerificationStatus,
} from "@/types/api";
import { api } from "./api";

export interface HospitalQuery {
  page?: number;
  page_size?: number;
  search?: string;
  state?: string;
  hospital_type?: string;
  verification_status?: VerificationStatus;
  latitude?: number;
  longitude?: number;
  radius_km?: number;
}

export interface DoctorQuery {
  page?: number;
  page_size?: number;
  search?: string;
  specialization_id?: number;
  specialization?: string;
  hospital_id?: number;
  verification_status?: VerificationStatus;
}

function params<T extends object>(query: T): Record<string, string | number | boolean> {
  return Object.fromEntries(
    Object.entries(query).filter(
      ([, value]) => value !== undefined && value !== "" && value !== null,
    ),
  ) as Record<string, string | number | boolean>;
}

export async function getHealthcareMeta(): Promise<HealthcareMeta> {
  const { data } = await api.get<HealthcareMeta>("/api/v1/healthcare/meta");
  return data;
}

export async function listHospitals(query: HospitalQuery = {}): Promise<HospitalListResponse> {
  const { data } = await api.get<HospitalListResponse>("/api/v1/healthcare/hospitals", {
    params: params(query),
  });
  return data;
}

export async function getHospital(hospitalId: number): Promise<Hospital> {
  const { data } = await api.get<Hospital>(`/api/v1/healthcare/hospitals/${hospitalId}`);
  return data;
}

export async function listDoctors(query: DoctorQuery = {}): Promise<DoctorListResponse> {
  const { data } = await api.get<DoctorListResponse>("/api/v1/healthcare/doctors", {
    params: params(query),
  });
  return data;
}

export async function getDoctor(doctorId: number): Promise<Doctor> {
  const { data } = await api.get<Doctor>(`/api/v1/healthcare/doctors/${doctorId}`);
  return data;
}

// --- Administrator workflows ------------------------------------------------

export async function createSpecialization(payload: {
  name: string;
  description?: string | null;
}): Promise<Specialization> {
  const { data } = await api.post<Specialization>(
    "/api/v1/admin/healthcare/specializations",
    payload,
  );
  return data;
}
export async function createHospitalProfile(
  payload: HospitalProfilePayload,
): Promise<Hospital> {
  const { data } = await api.post<Hospital>("/api/v1/admin/healthcare/hospitals", payload);
  return data;
}

export async function updateHospitalProfile(
  hospitalId: number,
  payload: Partial<HospitalProfilePayload>,
): Promise<Hospital> {
  const { data } = await api.put<Hospital>(
    `/api/v1/admin/healthcare/hospitals/${hospitalId}`,
    payload,
  );
  return data;
}

export async function verifyHospital(
  hospitalId: number,
  action: "verify" | "reject",
  note: string,
): Promise<Hospital> {
  const { data } = await api.post<Hospital>(
    `/api/v1/admin/healthcare/hospitals/${hospitalId}/verification`,
    { action, note: note.trim() || null },
  );
  return data;
}

export async function createDoctor(payload: DoctorPayload): Promise<Doctor> {
  const { data } = await api.post<Doctor>("/api/v1/admin/healthcare/doctors", payload);
  return data;
}

export async function verifyDoctor(
  doctorId: number,
  action: "verify" | "reject",
  note: string,
): Promise<Doctor> {
  const { data } = await api.post<Doctor>(
    `/api/v1/admin/healthcare/doctors/${doctorId}/verification`,
    { action, note: note.trim() || null },
  );
  return data;
}

export async function addDoctorAffiliation(
  doctorId: number,
  payload: DoctorAffiliationPayload,
): Promise<Doctor> {
  const { data } = await api.post<Doctor>(
    `/api/v1/admin/healthcare/doctors/${doctorId}/affiliations`,
    payload,
  );
  return data;
}

export async function createOPDSchedule(payload: OPDSchedulePayload): Promise<OPDSchedule> {
  const { data } = await api.post<OPDSchedule>(
    "/api/v1/admin/healthcare/opd-schedules",
    payload,
  );
  return data;
}

export async function deleteOPDSchedule(scheduleId: number): Promise<void> {
  await api.delete(`/api/v1/admin/healthcare/opd-schedules/${scheduleId}`);
}

export async function previewDoctorImport(
  file: File,
  sourceId?: number,
): Promise<DoctorImportPreview> {
  const form = new FormData();
  form.append("file", file);
  if (sourceId) form.append("source_id", String(sourceId));
  const { data } = await api.post<DoctorImportPreview>(
    "/api/v1/admin/healthcare/doctors/import/preview",
    form,
  );
  return data;
}

export async function commitDoctorImport(
  file: File,
  sourceId?: number,
): Promise<DoctorImportResult> {
  const form = new FormData();
  form.append("file", file);
  if (sourceId) form.append("source_id", String(sourceId));
  const { data } = await api.post<DoctorImportResult>(
    "/api/v1/admin/healthcare/doctors/import",
    form,
  );
  return data;
}

