import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { OperationalRecord } from "@/types/api";

export function OperationalChart({ records }: { records: OperationalRecord[] }) {
  const data = records.map((record) => {
    const date = new Date(record.recorded_at);
    return {
      date: `${String(date.getDate()).padStart(2, "0")}/${String(date.getMonth() + 1).padStart(2, "0")}`,
      Uptime: Number(record.uptime_hours.toFixed(1)),
      Downtime: Number(record.downtime_hours.toFixed(1)),
      "Utilisation %": Number((record.utilization_rate * 100).toFixed(1)),
    };
  });

  return (
    <ResponsiveContainer width="100%" height={300}>
      <ComposedChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
        <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#64748b" }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
        <YAxis yAxisId="hours" domain={[0, 24]} tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
        <YAxis
          yAxisId="percent"
          orientation="right"
          domain={[0, 100]}
          tick={{ fontSize: 11, fill: "#64748b" }}
          tickLine={false}
          axisLine={false}
          unit="%"
        />
        <Tooltip contentStyle={{ borderRadius: 12, borderColor: "#e2e8f0", fontSize: 12 }} />
        <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11 }} />
        <Bar yAxisId="hours" dataKey="Uptime" stackId="hours" fill="#10b981" radius={[0, 0, 0, 0]} maxBarSize={14} />
        <Bar yAxisId="hours" dataKey="Downtime" stackId="hours" fill="#f97316" radius={[3, 3, 0, 0]} maxBarSize={14} />
        <Line
          yAxisId="percent"
          type="monotone"
          dataKey="Utilisation %"
          stroke="#1d4ed8"
          strokeWidth={1.8}
          dot={false}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
