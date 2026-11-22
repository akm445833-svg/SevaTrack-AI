const rawTileUrl = import.meta.env.VITE_MAP_TILE_URL?.trim();
const rawAttribution = import.meta.env.VITE_MAP_TILE_ATTRIBUTION?.trim();
const rawProvider = import.meta.env.VITE_MAP_PROVIDER_LABEL?.trim();

export const MAP_TILE_URL = rawTileUrl || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
export const MAP_TILE_ATTRIBUTION =
  rawAttribution ||
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
export const MAP_PROVIDER_LABEL = rawProvider || "OpenStreetMap";

export const INDIA_CENTER: [number, number] = [22.8, 80.2];
export const INDIA_ZOOM = 5;
