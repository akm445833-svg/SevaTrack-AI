interface ProgressBarProps {
  value: number | null | undefined;
  tone?: "brand" | "green" | "amber" | "red" | "sky";
  label?: string;
  showValue?: boolean;
  size?: "sm" | "md";
}

const TONES = {
  brand: "bg-brand-600",
  green: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  sky: "bg-sky-500",
};

export function ProgressBar({ value, tone = "brand", label, showValue = false, size = "md" }: ProgressBarProps) {
  const safe = Math.min(100, Math.max(0, value ?? 0));
  return (
    <div>
      {label || showValue ? (
        <div className="mb-1.5 flex items-center justify-between text-xs">
          {label ? <span className="font-medium text-slate-600">{label}</span> : <span />}
          {showValue ? <span className="font-semibold text-slate-800">{safe.toFixed(1)}%</span> : null}
        </div>
      ) : null}
      <div
        className={`w-full overflow-hidden rounded-full bg-slate-100 ${size === "sm" ? "h-1.5" : "h-2.5"}`}
        role="progressbar"
        aria-valuenow={Math.round(safe)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={`h-full rounded-full transition-all duration-500 ${TONES[tone]}`} style={{ width: `${safe}%` }} />
      </div>
    </div>
  );
}
