import { RadialBar, RadialBarChart, ResponsiveContainer, PolarAngleAxis } from "recharts";

export function ScoreGauge({
  value,
  label,
  color = "#1d4ed8",
  size = 150,
}: {
  value: number | null;
  label: string;
  color?: string;
  size?: number;
}) {
  const safe = Math.min(100, Math.max(0, value ?? 0));
  const data = [{ name: label, value: safe, fill: color }];
  return (
    <div className="flex flex-col items-center" style={{ width: size }}>
      <div className="relative" style={{ width: size, height: size * 0.75 }}>
        <ResponsiveContainer width="100%" height="100%">
          <RadialBarChart
            innerRadius="72%"
            outerRadius="100%"
            data={data}
            startAngle={220}
            endAngle={-40}
            barSize={10}
          >
            <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
            <RadialBar dataKey="value" background={{ fill: "#e2e8f0" }} cornerRadius={8} />
          </RadialBarChart>
        </ResponsiveContainer>
        <span className="absolute inset-0 flex items-end justify-center pb-1 text-xl font-bold text-slate-900">
          {value === null || value === undefined ? "—" : `${safe.toFixed(0)}%`}
        </span>
      </div>
      <span className="mt-1 text-xs font-medium text-slate-500">{label}</span>
    </div>
  );
}
