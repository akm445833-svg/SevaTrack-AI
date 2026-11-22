import type { MLStatusResponse, ModelRegistryEntry } from "@/types/api";
import { api } from "./api";

export interface RegistryDecisionPayload {
  notes?: string;
}

export async function getModelStatus(): Promise<MLStatusResponse> {
  const { data } = await api.get<MLStatusResponse>("/api/v1/ml/status");
  return data;
}

export async function listModelRegistry(): Promise<ModelRegistryEntry[]> {
  const { data } = await api.get<{ items: ModelRegistryEntry[] }>("/api/v1/admin/ml/registry", {
    params: { limit: 50 },
  });
  return data.items;
}

export async function registerCandidate(version?: string): Promise<ModelRegistryEntry> {
  const { data } = await api.post<ModelRegistryEntry>("/api/v1/admin/ml/candidates/register", {
    version: version || null,
  });
  return data;
}

export async function approveModel(id: number, notes?: string): Promise<ModelRegistryEntry> {
  const { data } = await api.post<ModelRegistryEntry>(`/api/v1/admin/ml/registry/${id}/approve`, {
    notes: notes || null,
  });
  return data;
}

export async function rejectModel(id: number, notes?: string): Promise<ModelRegistryEntry> {
  const { data } = await api.post<ModelRegistryEntry>(`/api/v1/admin/ml/registry/${id}/reject`, {
    notes: notes || null,
  });
  return data;
}

export async function activateModel(id: number): Promise<ModelRegistryEntry> {
  const { data } = await api.post<ModelRegistryEntry>(
    `/api/v1/admin/ml/registry/${id}/activate`,
  );
  return data;
}
