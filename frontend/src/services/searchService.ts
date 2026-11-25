import type { GlobalSearchResponse } from "@/types/api";
import { api } from "./api";

export async function globalSearch(query: string, limit = 5): Promise<GlobalSearchResponse> {
  const { data } = await api.get<GlobalSearchResponse>("/api/v1/facilities/search/all", {
    params: { q: query, limit },
  });
  return data;
}
