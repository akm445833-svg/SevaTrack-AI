import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ModelPerformance } from "@/types/api";
import { formatDecimal } from "@/utils/format";

function formatEce(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(3);
}

export function ModelPerformanceChart({ performance }: { performance: ModelPerformance }) {
  const data = performance.scores.map((score) => ({
    model: score.model,
    rocAuc: Number((score.roc_auc * 100).toFixed(1)),
    accuracy: Number((score.accuracy * 100).toFixed(1)),
    selected: score.model === performance.selected,
  }));

  return (
    <div>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
          <XAxis dataKey="model" tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
          <YAxis
            domain={[0, 100]}
            tick={{ fontSize: 11, fill: "#64748b" }}
            tickLine={false}
            axisLine={false}
            unit="%"
          />
          <Tooltip
            contentStyle={{ borderRadius: 12, borderColor: "#e2e8f0", fontSize: 12 }}
            formatter={(value: number) => [`${formatDecimal(value)}%`, "ROC AUC"]}
          />
          <Bar dataKey="rocAuc" radius={[6, 6, 0, 0]} maxBarSize={64}>
            {data.map((entry) => (
              <Cell key={entry.model} fill={entry.selected ? "#1d4ed8" : "#93c5fd"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <p className="mt-2 text-xs text-slate-500">
        Selected production model: <span className="font-semibold text-slate-800">{performance.selected}</span> ·
        chosen by highest ROC AUC on a chronological validation tail
        {performance.calibrated ? " · probabilities calibrated with Platt scaling" : ""}
      </p>
      <div className="mt-3 overflow-x-auto thin-scrollbar">
        <table className="min-w-full text-xs">
          <thead>
            <tr className="table-head">
              <th className="px-2 py-2">Model</th>
              <th className="px-2 py-2">ROC AUC</th>
              <th className="px-2 py-2">Accuracy</th>
              <th className="px-2 py-2">Precision</th>
              <th className="px-2 py-2">Recall</th>
              <th className="px-2 py-2">F1</th>
              <th className="px-2 py-2">Brier</th>
              <th className="px-2 py-2">ECE</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {performance.scores.map((score) => (
              <tr key={score.model} className={score.model === performance.selected ? "bg-brand-50/60" : ""}>
                <td className="px-2 py-2 font-medium text-slate-800">
                  {score.model}
                  {score.model === performance.selected ? (
                    <span className="ml-1.5 text-[10px] font-semibold uppercase text-brand-700">active</span>
                  ) : null}
                </td>
                <td className="px-2 py-2">{formatDecimal(score.roc_auc * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.accuracy * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.precision * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.recall * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.f1 * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.brier_score)}</td>
                <td className="px-2 py-2">{formatEce(score.ece)}</td>
              </tr>
            ))}
            {(performance.baselines ?? []).map((score) => (
              <tr key={`baseline-${score.model}`} className="text-slate-500">
                <td className="px-2 py-2">
                  {score.model.replaceAll("_", " ")}
                  <span className="ml-1.5 text-[10px] font-semibold uppercase text-slate-400">baseline</span>
                </td>
                <td className="px-2 py-2">{formatDecimal(score.roc_auc * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.accuracy * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.precision * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.recall * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.f1 * 100)}%</td>
                <td className="px-2 py-2">{formatDecimal(score.brier_score)}</td>
                <td className="px-2 py-2">{formatEce(score.ece)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
