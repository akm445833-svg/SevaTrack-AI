import type { DataQualityResponse, DataStatistics } from "@/types/api";
import { api } from "./api";

export async function getDataQuality(params: { limit?: number; status?: string } = {}): Promise<DataQualityResponse> {
  const { data } = await api.get<DataQualityResponse>("/api/v1/data/quality", { params });
  return data;
}

export async function getDataStatistics(): Promise<DataStatistics> {
  const { data } = await api.get<DataStatistics>("/api/v1/data/statistics");
  return data;
}
