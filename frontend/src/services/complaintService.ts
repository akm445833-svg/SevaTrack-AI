import type {
  AdminComplaintDetail,
  AdminComplaintListResponse,
  AdminComplaintMeta,
  CitizenComplaintDetail,
  CitizenComplaintListResponse,
  ComplaintMeta,
  ComplaintStatus,
  ComplaintUpdatePayload,
} from "@/types/api";
import { api } from "./api";

export interface ComplaintSubmitPayload {
  facility_id: number;
  category: string;
  description: string;
  location_details?: string;
}

export interface ComplaintQuery {
  page?: number;
  page_size?: number;
  status?: ComplaintStatus | "";
  sort?: "updated" | "created";
}

export interface AdminComplaintQuery {
  page?: number;
  page_size?: number;
  status?: ComplaintStatus | "";
  category?: string;
  priority?: string;
  facility_id?: number;
  assigned_admin_id?: number;
  search?: string;
}

function cleanParams(query: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(query).filter(
      ([, value]) => value !== undefined && value !== "" && value !== null,
    ),
  );
}

export async function submitComplaint(
  payload: ComplaintSubmitPayload,
  files: File[],
): Promise<CitizenComplaintDetail> {
  const form = new FormData();
  form.append("facility_id", String(payload.facility_id));
  form.append("category", payload.category);
  form.append("description", payload.description.trim());
  if (payload.location_details?.trim()) {
    form.append("location_details", payload.location_details.trim());
  }
  files.forEach((file) => form.append("files", file));
  const { data } = await api.post<CitizenComplaintDetail>("/api/v1/complaints", form);
  return data;
}

export async function getComplaintMeta(): Promise<ComplaintMeta> {
  const { data } = await api.get<ComplaintMeta>("/api/v1/complaints/meta");
  return data;
}

export async function listMyComplaints(
  query: ComplaintQuery = {},
): Promise<CitizenComplaintListResponse> {
  const { data } = await api.get<CitizenComplaintListResponse>("/api/v1/complaints/mine", {
    params: cleanParams(query as Record<string, unknown>),
  });
  return data;
}

export async function getMyComplaint(complaintId: number): Promise<CitizenComplaintDetail> {
  const { data } = await api.get<CitizenComplaintDetail>(
    `/api/v1/complaints/mine/${complaintId}`,
  );
  return data;
}

export async function fetchComplaintAttachment(
  complaintId: number,
  attachmentId: number,
  scope: "citizen" | "admin",
): Promise<Blob> {
  const base =
    scope === "admin"
      ? `/api/v1/admin/complaints/${complaintId}/attachments/${attachmentId}`
      : `/api/v1/complaints/mine/${complaintId}/attachments/${attachmentId}`;
  const { data } = await api.get<Blob>(base, { responseType: "blob" });
  return data;
}

export async function getAdminComplaintMeta(): Promise<AdminComplaintMeta> {
  const { data } = await api.get<AdminComplaintMeta>("/api/v1/admin/complaints/meta");
  return data;
}

export async function listAdminComplaints(
  query: AdminComplaintQuery = {},
): Promise<AdminComplaintListResponse> {
  const { data } = await api.get<AdminComplaintListResponse>("/api/v1/admin/complaints", {
    params: cleanParams(query as Record<string, unknown>),
  });
  return data;
}

export async function getAdminComplaint(complaintId: number): Promise<AdminComplaintDetail> {
  const { data } = await api.get<AdminComplaintDetail>(
    `/api/v1/admin/complaints/${complaintId}`,
  );
  return data;
}

export async function updateAdminComplaint(
  complaintId: number,
  payload: ComplaintUpdatePayload,
): Promise<AdminComplaintDetail> {
  const { data } = await api.patch<AdminComplaintDetail>(
    `/api/v1/admin/complaints/${complaintId}`,
    payload,
  );
  return data;
}
