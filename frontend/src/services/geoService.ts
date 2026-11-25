import type {
  GeoCoverageResponse,
  GeoHierarchyResponse,
  PlaceSearchResponse,
} from "@/types/api";
import { api } from "./api";

export async function searchPlaces(query: string, limit = 5): Promise<PlaceSearchResponse> {
  const { data } = await api.get<PlaceSearchResponse>("/api/v1/geo/search", {
    params: { q: query, limit },
  });
  return data;
}

export async function getGeoCoverage(): Promise<GeoCoverageResponse> {
  const { data } = await api.get<GeoCoverageResponse>("/api/v1/geo/coverage");
  return data;
}

export async function getHierarchyStates(): Promise<GeoHierarchyResponse> {
  const { data } = await api.get<GeoHierarchyResponse>("/api/v1/geo/hierarchy/states");
  return data;
}

export async function getHierarchyChildren(
  parent: string,
  level: "district" | "city",
): Promise<GeoHierarchyResponse> {
  const { data } = await api.get<GeoHierarchyResponse>("/api/v1/geo/hierarchy/children", {
    params: { parent, level },
  });
  return data;
}
