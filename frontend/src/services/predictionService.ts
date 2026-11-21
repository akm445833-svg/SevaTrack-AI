import type {
  AvailabilityResponse,
  FailureRiskResponse,
  PredictionHistory,
  ReliabilityResponse,
} from "@/types/api";
import { api } from "./api";

export async function predictAvailability(
  facilityId: number,
  targetDate?: string,
): Promise<AvailabilityResponse> {
  const { data } = await api.post<AvailabilityResponse>("/api/v1/predictions/availability", {
    facility_id: facilityId,
    target_date: targetDate ?? null,
  });
  return data;
}

export async function predictReliability(facilityId: number): Promise<ReliabilityResponse> {
  const { data } = await api.post<ReliabilityResponse>("/api/v1/predictions/reliability", {
    facility_id: facilityId,
  });
  return data;
}

export async function predictFailureRisk(facilityId: number): Promise<FailureRiskResponse> {
  const { data } = await api.post<FailureRiskResponse>("/api/v1/predictions/failure-risk", {
    facility_id: facilityId,
    horizon_days: 7,
  });
  return data;
}

export async function getPredictionHistory(facilityId: number): Promise<PredictionHistory> {
  const { data } = await api.get<PredictionHistory>(`/api/v1/predictions/${facilityId}`);
  return data;
}
