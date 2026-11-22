import { Activity, AlertTriangle, Database, Gauge, ShieldCheck } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { getModelStatus } from "@/services/mlService";
import { Badge } from "@/components/Badge";
import { ErrorState, Spinner } from "@/components/Feedback";
import { formatDate, formatDecimal, formatNumber, formatPercent } from "@/utils/format";
import type { MLMetricsSummary } from "@/types/api";

function statusTone(status: string): "green" | "amber" | "red" {
  if (status === "active") return "green";
  if (status === "unregistered") return "amber";
  return "red";
}

function MetricRow({ label, metrics }: { label: string; metrics: MLMetricsSummary | null }) {
  if (!metrics) {
    return (
      <tr>
        <td className="px-2 py-2 font-medium text-slate-700">{label}</td>
        <td colSpan={3} className="px-2 py-2 text-slate-400">
          No metrics
        </td>
      </tr>
    );
  }
  return (
    <tr>
      <td className="px-2 py-2 font-medium text-slate-700">{label}</td>
      <td className="px-2 py-2 text-slate-600">{metrics.selected}</td>
      <td className="px-2 py-2 text-slate-800">{formatDecimal(metrics.roc_auc)}</td>
      <td className="px-2 py-2 text-slate-800">
        {metrics.ece === null ? "—" : metrics.ece.toFixed(3)}
      </td>
    </tr>
  );
}

export function ModelStatusPanel({ refreshKey = 0 }: { refreshKey?: number }) {
  const status = useFetch(() => getModelStatus(), [refreshKey]);

  if (status.loading) return <Spinner label="Loading model status…" />;
  if (status.error) {
    return <ErrorState message={status.error} onRetry={status.refetch} title="Model status unavailable" />;
  }
  if (!status.data) return null;

  const data = status.data;
  const dataset = data.dataset;
  const monitoring = data.monitoring;

  return (
    <section className="card-pad" aria-labelledby="model-status-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3
            id="model-status-heading"
            className="flex items-center gap-2 text-base font-semibold text-slate-900"
          >
            <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden="true" />
            Served model and data lineage
          </h3>
          <p className="text-xs text-slate-500">
            The deployed artifact, its calibration metrics and prediction coverage, read from the live registry.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data.is_stale ? (
            <Badge tone="amber">
              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
              Stale model
            </Badge>
          ) : null}
          <Badge tone={statusTone(data.registry_status)}>{data.registry_status}</Badge>
        </div>
      </div>

      <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl bg-slate-50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            Model version
          </p>
          <p className="mt-1 break-all text-sm font-semibold text-slate-900">{data.model_version}</p>
          <p className="mt-1 text-xs text-slate-500">
            Trained {formatDate(data.trained_at)}
            {data.age_days !== null ? ` · ${formatDecimal(data.age_days)} days old` : ""}
          </p>
          <p className="mt-0.5 text-xs text-slate-400">Staleness threshold {data.staleness_days} days</p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Database className="h-3.5 w-3.5" aria-hidden="true" />
            Dataset version
          </p>
          <p className="mt-1 break-all text-sm font-semibold text-slate-900">
            {dataset?.dataset_version ?? "—"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {dataset?.date_range ? `${dataset.date_range[0]} → ${dataset.date_range[1]}` : "Date range unavailable"}
          </p>
          <p className="mt-0.5 text-xs text-slate-400">
            {dataset?.rows ? `${formatNumber(dataset.rows.operational_records ?? 0)} operational rows` : "Row counts unavailable"}
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Gauge className="h-3.5 w-3.5" aria-hidden="true" />
            Prediction coverage
          </p>
          <p className="mt-1 text-sm font-semibold text-slate-900">
            {formatPercent(monitoring.coverage_ratio * 100)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {formatNumber(monitoring.facilities_covered)} of {formatNumber(monitoring.total_facilities)} facilities
          </p>
          <p className="mt-0.5 text-xs text-slate-400">
            {formatNumber(monitoring.stale_predictions)} older than {monitoring.stale_after_days} days
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3">
          <p className="text-xs font-medium text-slate-500">Dataset fingerprint</p>
          <p className="mt-1 break-all font-mono text-xs text-slate-700">{dataset?.sha256 ?? "—"}</p>
          <p className="mt-1 text-xs text-slate-500">
            {dataset?.synthetic_ratio === null || dataset?.synthetic_ratio === undefined
              ? "Synthetic ratio unavailable"
              : `${formatPercent(dataset.synthetic_ratio * 100)} synthetic demonstration data`}
          </p>
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-100 text-sm">
          <thead>
            <tr className="table-head">
              <th className="px-2 py-2">Target</th>
              <th className="px-2 py-2">Served engine</th>
              <th className="px-2 py-2">ROC-AUC</th>
              <th className="px-2 py-2">ECE</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            <MetricRow label="Availability" metrics={data.availability} />
            <MetricRow label="Failure risk" metrics={data.failure} />
          </tbody>
        </table>
      </div>

      <p className="mt-3 text-xs text-slate-400">
        Test-split metrics for the served artifact. Scores are model estimates over demonstration data, not
        real-world accuracy claims.
      </p>
    </section>
  );
}
