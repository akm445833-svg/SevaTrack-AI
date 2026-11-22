export function formatDistance(km: number | null | undefined): string {
  if (km === null || km === undefined || !Number.isFinite(km)) return "—";
  if (km < 1) return `${Math.max(10, Math.round((km * 1000) / 10) * 10)} m`;
  return `${km.toFixed(km < 10 ? 1 : 0)} km`;
}

export function availabilityBucket(
  probability: number | null | undefined,
): "available" | "unavailable" | "unknown" {
  if (probability === null || probability === undefined) return "unknown";
  return probability >= 50 ? "available" : "unavailable";
}
