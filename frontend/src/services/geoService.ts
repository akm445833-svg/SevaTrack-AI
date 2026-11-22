import type { PlaceSearchResponse } from "@/types/api";
import { api } from "./api";

export async function searchPlaces(query: string, limit = 5): Promise<PlaceSearchResponse> {
  const { data } = await api.get<PlaceSearchResponse>("/api/v1/geo/search", {
    params: { q: query, limit },
  });
  return data;
}
