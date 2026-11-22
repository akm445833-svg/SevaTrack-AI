import { useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Brain, Info, RefreshCw, ShieldAlert, TrendingUp } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useAuth } from "@/context/AuthContext";
import { getDashboardAnalytics } from "@/services/dashboardService";
import { DistributionChart } from "@/charts/DistributionChart";
import { CategoryComparisonChart } from "@/charts/CategoryComparisonChart";
import { TrendChart } from "@/charts/TrendChart";
import { ModelPerformanceChart } from "@/charts/ModelPerformanceChart";
import { ModelStatusPanel } from "@/components/ModelStatusPanel";
import { ModelRegistryPanel } from "@/components/ModelRegistryPanel";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Badge } from "@/components/Badge";
import { ProgressBar } from "@/components/ProgressBar";
import { formatDate, formatDecimal, formatNumber, formatPercent } from "@/utils/format";
import type { ModelPerformance } from "@/types/api";

function TopFeatures({ performance }: { performance: ModelPerformance }) {
  const max = performance.top_features.reduce((acc, item) => Math.max(acc, item.importance), 0) || 1;
  return (
    <div className="mt-4">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
        Most influential features
      </p>
      <ul className="space-y-2">
        {performance.top_features.slice(0, 6).map((feature) => (
          <li key={feature.feature}>
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="text-slate-600">{feature.feature.replaceAll("_", " ")}</span>
              <span className="font-semibold text-slate-800">{formatDecimal(feature.importance * 100)}%</span>
            </div>
            <ProgressBar value={(feature.importance / max) * 100} size="sm" tone="brand" />
          </li>
        ))}
      </ul>
    </div>
  );
}

function ModelCard({ title, description, performance }: { title: string; description: string; performance: ModelPerformance | null }) {
  return (
    <div className="card-pad">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Brain className="h-4 w-4 text-brand-600" aria-hidden="true" />
            {title}
          </h3>
          <p className="mt-1 text-xs text-slate-500">{description}</p>
        </div>
        {performance ? <Badge tone="brand">{performance.version}</Badge> : <Badge tone="slate">unavailable</Badge>}
      </div>
      {performance ? (
        <>
          <div className="mt-4">
            <ModelPerformanceChart performance={performance} />
          </div>
          <TopFeatures performance={performance} />
          <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-xs">
            <div>
              <p className="text-slate-500">Trained</p>
              <p className="font-semibold text-slate-800">{formatDate(performance.trained_at)}</p>
            </div>
            <div>
              <p className="text-slate-500">Training rows</p>
              <p className="font-semibold text-slate-800">
                {formatNumber(Number(performance.training.train_rows ?? 0))}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Test rows</p>
              <p className="font-semibold text-slate-800">
                {formatNumber(Number(performance.training.test_rows ?? 0))}
              </p>
            </div>
          </div>
        </>
      ) : (
        <p className="mt-4 text-sm text-slate-500">
          Model metrics are unavailable. Train the models with <code>python ml/train.py</code>.
        </p>
      )}
    </div>
  );
}

export function AnalyticsPage() {
  const { isAdmin } = useAuth();
  const analytics = useFetch(() => getDashboardAnalytics(), []);
  const [modelRefreshKey, setModelRefreshKey] = useState(0);

  const refreshAll = () => {
    analytics.refetch();
    setModelRefreshKey((value) => value + 1);
  };

  if (analytics.loading) return <Spinner label="Loading AI analytics…" />;
  if (analytics.error) return <ErrorState message={analytics.error} onRetry={analytics.refetch} />;
  if (!analytics.data) return null;

  const data = analytics.data;
  const totalCategories = data.category_comparison.reduce((sum, item) => sum + item.facilities, 0);
  const highRisk = data.category_comparison.reduce((sum, item) => sum + item.high_risk, 0);
  const latestTrend = data.prediction_trend.length ? data.prediction_trend[data.prediction_trend.length - 1] : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Model outputs, distributions and measured performance</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">AI Analytics</h2>
        </div>
        <button type="button" className="btn-secondary" onClick={refreshAll}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh analytics
        </button>
      </div>

      <InlineNotice tone="info" icon={ShieldAlert}>
        All metrics below are computed from live API queries over the synthetic demonstration dataset. Model
        scores come from a chronological test split; selection and calibration use only the last 15% of the
        training window, and are not claims of real-world accuracy.
      </InlineNotice>

      <ModelStatusPanel refreshKey={modelRefreshKey} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="card-pad">
          <p className="text-sm font-medium text-slate-500">Facilities compared</p>
          <p className="mt-1 text-3xl font-bold text-slate-900">{formatNumber(totalCategories)}</p>
          <p className="mt-1 text-xs text-slate-500">{data.category_comparison.length} categories</p>
        </div>
        <div className="card-pad">
          <p className="text-sm font-medium text-slate-500">High / critical risk</p>
          <p className="mt-1 text-3xl font-bold text-red-600">{formatNumber(highRisk)}</p>
          <p className="mt-1 text-xs text-slate-500">
            {formatPercent((highRisk / Math.max(1, totalCategories)) * 100)} of compared facilities
          </p>
        </div>
        <div className="card-pad">
          <p className="text-sm font-medium text-slate-500">Latest prediction day</p>
          <p className="mt-1 text-3xl font-bold text-brand-700">
            {latestTrend ? formatNumber(latestTrend.predictions) : "—"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {latestTrend ? `Snapshots on ${formatDate(latestTrend.date)}` : "No prediction trend available"}
          </p>
        </div>
        <div className="card-pad">
          <p className="text-sm font-medium text-slate-500">Latest avg reliability</p>
          <p className="mt-1 text-3xl font-bold text-emerald-600">
            {formatDecimal(latestTrend?.avg_reliability ?? null)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Avg availability {formatPercent(latestTrend?.avg_availability ?? null)}
          </p>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
        <div className="card-pad">
          <h3 className="text-sm font-semibold text-slate-900">Availability probability</h3>
          <p className="text-xs text-slate-500">Distribution of stored predictions (%)</p>
          <div className="mt-2">
            <DistributionChart data={data.availability_distribution} color="#1d4ed8" height={220} />
          </div>
        </div>
        <div className="card-pad">
          <h3 className="text-sm font-semibold text-slate-900">Reliability score</h3>
          <p className="text-xs text-slate-500">Distribution of stored predictions (0–100)</p>
          <div className="mt-2">
            <DistributionChart data={data.reliability_distribution} color="#10b981" height={220} />
          </div>
        </div>
        <div className="card-pad">
          <h3 className="text-sm font-semibold text-slate-900">Failure risk category</h3>
          <p className="text-xs text-slate-500">7-day interruption risk bands</p>
          <div className="mt-2">
            <DistributionChart data={data.risk_distribution} color="#ef4444" height={220} />
          </div>
        </div>
        <div className="card-pad">
          <h3 className="text-sm font-semibold text-slate-900">Prediction confidence</h3>
          <p className="text-xs text-slate-500">Model agreement blended with data quality</p>
          <div className="mt-2">
            <DistributionChart data={data.confidence_distribution} color="#f59e0b" height={220} />
          </div>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-5">
        <div className="card-pad xl:col-span-3">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <BarChart3 className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Category comparison
              </h3>
              <p className="text-xs text-slate-500">Average predicted availability, reliability and failure risk</p>
            </div>
          </div>
          <div className="mt-3">
            <CategoryComparisonChart data={data.category_comparison} />
          </div>
        </div>

        <div className="card-pad xl:col-span-2">
          <h3 className="text-base font-semibold text-slate-900">State summary</h3>
          <p className="text-xs text-slate-500">Ranked by average reliability</p>
          <div className="mt-3 max-h-[420px] overflow-y-auto thin-scrollbar">
            <table className="min-w-full divide-y divide-slate-100 text-sm">
              <thead className="sticky top-0 bg-white">
                <tr className="table-head">
                  <th className="px-2 py-2">State</th>
                  <th className="px-2 py-2">Facilities</th>
                  <th className="px-2 py-2">Reliability</th>
                  <th className="px-2 py-2">High risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {[...data.state_summary]
                  .sort((a, b) => (b.avg_reliability ?? 0) - (a.avg_reliability ?? 0))
                  .map((state) => (
                    <tr key={state.state} className="hover:bg-slate-50">
                      <td className="px-2 py-2 font-medium text-slate-800">
                        <Link to={`/facilities?state=${encodeURIComponent(state.state)}`} className="hover:text-brand-700">
                          {state.state}
                        </Link>
                      </td>
                      <td className="px-2 py-2 text-slate-600">{formatNumber(state.facilities)}</td>
                      <td className="px-2 py-2 font-semibold text-slate-800">
                        {formatDecimal(state.avg_reliability)}
                      </td>
                      <td className="px-2 py-2 text-red-600">{formatNumber(state.high_risk)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <ModelCard
          title="Availability model"
          description="Predicts whether a facility is operational on the target day. Candidates: Logistic Regression, Random Forest, XGBoost."
          performance={data.availability_model}
        />
        <ModelCard
          title="Failure-risk model"
          description="Predicts a service interruption within the next 7 days. Candidates: Logistic Regression, Random Forest, XGBoost."
          performance={data.failure_model}
        />
      </div>

      {isAdmin ? (
        <ModelRegistryPanel onActivated={() => setModelRefreshKey((value) => value + 1)} />
      ) : null}

      <div className="card-pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <TrendingUp className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Prediction trend
            </h3>
            <p className="text-xs text-slate-500">Daily averages of stored prediction snapshots</p>
          </div>
          <Badge tone="slate">{data.prediction_trend.length} days</Badge>
        </div>
        {data.prediction_trend.length === 0 ? (
          <p className="py-10 text-center text-sm text-slate-500">No prediction snapshots recorded yet.</p>
        ) : (
          <div className="mt-3">
            <TrendChart data={data.prediction_trend} />
          </div>
        )}
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
        <p>{data.disclaimer}</p>
      </div>
    </div>
  );
}
