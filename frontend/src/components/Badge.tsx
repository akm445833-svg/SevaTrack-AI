import type { ReactNode } from "react";
import { normalizeRisk, RISK_TONES, QUALITY_TONES } from "@/utils/format";

interface BadgeProps {
  children: ReactNode;
  tone?: "brand" | "green" | "amber" | "red" | "slate" | "sky" | "violet";
  className?: string;
}

const BADGE_TONES: Record<NonNullable<BadgeProps["tone"]>, string> = {
  brand: "bg-brand-50 text-brand-700 ring-brand-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  amber: "bg-amber-50 text-amber-700 ring-amber-200",
  red: "bg-red-50 text-red-700 ring-red-200",
  slate: "bg-slate-100 text-slate-600 ring-slate-200",
  sky: "bg-sky-50 text-sky-700 ring-sky-200",
  violet: "bg-violet-50 text-violet-700 ring-violet-200",
};

export function Badge({ children, tone = "slate", className = "" }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${BADGE_TONES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function RiskBadge({ risk, className = "" }: { risk: string | null | undefined; className?: string }) {
  const level = normalizeRisk(risk);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${RISK_TONES[level]} ${className}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {level === "Unknown" ? "No prediction" : `${level} risk`}
    </span>
  );
}

export function QualityBadge({ status }: { status: string }) {
  const tone = QUALITY_TONES[status] ?? QUALITY_TONES.Fair;
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${tone}`}
    >
      {status}
    </span>
  );
}

export function SyntheticBadge({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-violet-700 ring-1 ring-inset ring-violet-200 ${className}`}
      title="Synthetic demonstration record generated for this project. Not government data."
    >
      Synthetic demo data
    </span>
  );
}
