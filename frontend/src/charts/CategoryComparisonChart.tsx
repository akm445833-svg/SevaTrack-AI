import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CategoryComparison } from "@/types/api";

export function CategoryComparisonChart({ data }: { data: CategoryComparison[] }) {
  const chartData = data.map((entry) => ({
    name: entry.facility_type
      .replace("Government ", "Govt. ")
      .replace(" Facility", "")
      .replace(" Infrastructure", ""),
    Availability: entry.avg_availability ?? 0,
    Reliability: entry.avg_reliability ?? 0,
    "Failure risk": entry.avg_failure ?? 0,
  }));

  return (
    <ResponsiveContainer width="100%" height={Math.max(300, chartData.length * 42)}>
      <BarChart layout="vertical" data={chartData} margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
        <XAxis
          type="number"
          domain={[0, 100]}
          tick={{ fontSize: 11, fill: "#64748b" }}
          axisLine={false}
          tickLine={false}
          unit="%"
        />
        <YAxis
          type="category"
          dataKey="name"
          width={120}
          tick={{ fontSize: 11, fill: "#475569" }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip
          contentStyle={{ borderRadius: 12, borderColor: "#e2e8f0", fontSize: 12 }}
          formatter={(value: number) => `${value.toFixed(1)}%`}
        />
        <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="Availability" fill="#1d4ed8" radius={[0, 4, 4, 0]} maxBarSize={9} />
        <Bar dataKey="Reliability" fill="#10b981" radius={[0, 4, 4, 0]} maxBarSize={9} />
        <Bar dataKey="Failure risk" fill="#ef4444" radius={[0, 4, 4, 0]} maxBarSize={9} />
      </BarChart>
    </ResponsiveContainer>
  );
}
