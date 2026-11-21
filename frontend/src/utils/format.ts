const numberFormatter = new Intl.NumberFormat("en-IN");
const decimalFormatter = new Intl.NumberFormat("en-IN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return numberFormatter.format(value);
}

export function formatDecimal(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return decimalFormatter.format(value);
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${decimalFormatter.format(value)}%`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function todayISO(offsetDays = 0): string {
  const date = new Date();
  date.setDate(date.getDate() + offsetDays);
  return date.toISOString().slice(0, 10);
}

export function daysSince(value: string | null | undefined): number | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  const diff = Date.now() - date.getTime();
  return Math.max(0, Math.floor(diff / 86_400_000));
}

export type RiskLevel = "Low" | "Moderate" | "High" | "Critical" | "Unknown";

export const RISK_TONES: Record<RiskLevel, string> = {
  Low: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  Moderate: "bg-amber-50 text-amber-700 ring-amber-200",
  High: "bg-orange-50 text-orange-700 ring-orange-200",
  Critical: "bg-red-50 text-red-700 ring-red-200",
  Unknown: "bg-slate-100 text-slate-600 ring-slate-200",
};

export const RISK_MARKER_COLORS: Record<RiskLevel, string> = {
  Low: "#10b981",
  Moderate: "#f59e0b",
  High: "#f97316",
  Critical: "#dc2626",
  Unknown: "#64748b",
};

export function normalizeRisk(value: string | null | undefined): RiskLevel {
  if (value === "Low" || value === "Moderate" || value === "High" || value === "Critical") {
    return value;
  }
  return "Unknown";
}

export const QUALITY_TONES: Record<string, string> = {
  Excellent: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  Good: "bg-sky-50 text-sky-700 ring-sky-200",
  Fair: "bg-amber-50 text-amber-700 ring-amber-200",
  Poor: "bg-red-50 text-red-700 ring-red-200",
};

export function availabilityTone(probability: number | null | undefined): string {
  if (probability === null || probability === undefined) return "text-slate-500";
  if (probability >= 70) return "text-emerald-600";
  if (probability >= 50) return "text-sky-600";
  if (probability >= 30) return "text-amber-600";
  return "text-red-600";
}

export function reliabilityTone(score: number | null | undefined): string {
  if (score === null || score === undefined) return "text-slate-500";
  if (score >= 80) return "text-emerald-600";
  if (score >= 60) return "text-sky-600";
  if (score >= 40) return "text-amber-600";
  return "text-red-600";
}

export function failureTone(probability: number | null | undefined): string {
  if (probability === null || probability === undefined) return "text-slate-500";
  if (probability < 25) return "text-emerald-600";
  if (probability < 50) return "text-amber-600";
  if (probability < 75) return "text-orange-600";
  return "text-red-600";
}

export function titleCase(value: string): string {
  return value.replace(/\b\w/g, (char) => char.toUpperCase());
}
