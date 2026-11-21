import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TrendPoint } from "@/types/api";
import { formatDate } from "@/utils/format";

export function TrendChart({ data }: { data: TrendPoint[] }) {
  const chartData = data.map((point) => ({
    date: formatDate(point.date),
    Availability: point.avg_availability ?? 0,
    Reliability: point.avg_reliability ?? 0,
    "Failure risk": point.avg_failure ?? 0,
    Predictions: point.predictions,
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
        <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
        <YAxis
          domain={[0, 100]}
          tick={{ fontSize: 11, fill: "#64748b" }}
          tickLine={false}
          axisLine={false}
          unit="%"
        />
        <Tooltip
          contentStyle={{ borderRadius: 12, borderColor: "#e2e8f0", fontSize: 12 }}
          formatter={(value: number) => `${value.toFixed(1)}%`}
        />
        <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
        <Line type="monotone" dataKey="Availability" stroke="#1d4ed8" strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="Reliability" stroke="#10b981" strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="Failure risk" stroke="#ef4444" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
