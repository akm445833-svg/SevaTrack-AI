import type { AnalyticsResponse, DashboardSummary, RiskItem } from "@/types/api";
import { api } from "./api";

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>("/api/v1/dashboard/summary");
  return data;
}

export async function getDashboardAnalytics(): Promise<AnalyticsResponse> {
  const { data } = await api.get<AnalyticsResponse>("/api/v1/dashboard/analytics");
  return data;
}

export async function getRiskList(params: { limit?: number; risk?: string } = {}): Promise<RiskItem[]> {
  const { data } = await api.get<RiskItem[]>("/api/v1/admin/risks", { params });
  return data;
}

export async function refreshAllPredictions(): Promise<{ updated: number; message: string }> {
  const { data } = await api.post<{ updated: number; message: string }>(
    "/api/v1/admin/predictions/refresh",
  );
  return data;
}
