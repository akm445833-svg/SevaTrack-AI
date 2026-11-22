import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Clock,
  Gauge,
  MapPin,
  MessageSquare,
  Plus,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { getDashboardSummary } from "@/services/dashboardService";
import { listFacilities } from "@/services/facilityService";
import { listMyComplaints } from "@/services/complaintService";
import { ComplaintStatusBadge } from "@/components/ComplaintStatusBadge";
import { categoryLabel } from "@/utils/complaints";
import { StatCard } from "@/components/StatCard";
import { Spinner, ErrorState, InlineNotice } from "@/components/Feedback";
import { RiskBadge } from "@/components/Badge";
import { ProvenanceBadge } from "@/components/Provenance";
import { ProgressBar } from "@/components/ProgressBar";
import { CategoryDonut, CategoryRiskBars } from "@/charts/DistributionChart";
import {
  availabilityTone,
  failureTone,
  formatDateTime,
  formatDecimal,
  formatNumber,
  formatPercent,
  reliabilityTone,
} from "@/utils/format";

export function CitizenDashboard() {
  const summary = useFetch(() => getDashboardSummary(), []);
  const highRisk = useFetch(() => listFacilities({ page_size: 6, sort: "risk" }), []);
  const myReports = useFetch(() => listMyComplaints({ page_size: 4, sort: "updated" }), []);

  if (summary.loading) return <Spinner label="Loading dashboard…" />;
  if (summary.error) return <ErrorState message={summary.error} onRetry={summary.refetch} />;
  if (!summary.data) return null;

  const data = summary.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Network-wide AI snapshot ·{" "}
            {data.last_updated ? `updated ${formatDateTime(data.last_updated)}` : "latest stored predictions"}
          </p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">Public service health at a glance</h2>
        </div>
        <div className="flex items-center gap-2">
          <ProvenanceBadge />
          <button type="button" className="btn-secondary" onClick={() => summary.refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <InlineNotice tone="info" icon={ShieldAlert}>
        Predictions are model estimates derived from provenance-labelled records. Synthetic, imported and
        citizen-reported records stay clearly labelled, and only facilities reviewed by an administrator
        appear as verified. This is not live verification of whether a facility is open right now.
      </InlineNotice>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Facilities tracked"
          value={formatNumber(data.total_facilities)}
          hint={`${formatNumber(data.facilities_with_predictions)} with prediction snapshots`}
          icon={MapPin}
          tone="brand"
        />
        <StatCard
          label="Predicted available"
          value={formatNumber(data.predicted_available)}
          hint={`${formatPercent((data.predicted_available / Math.max(1, data.total_facilities)) * 100)} of the network`}
          icon={CheckCircle2}
          tone="green"
        />
        <StatCard
          label="High / critical risk"
          value={formatNumber(data.high_risk_facilities)}
          hint="7-day failure probability ≥ 50%"
          icon={AlertTriangle}
          tone="red"
        />
        <StatCard
          label="Average reliability"
          value={formatDecimal(data.average_reliability)}
          hint={`Average predicted availability ${formatPercent(data.average_availability)}`}
          icon={Gauge}
          tone="amber"
        />
      </div>

      <div className="card-pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <ClipboardList className="h-4 w-4 text-brand-600" aria-hidden="true" />
              My reports
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Latest status updates and administrator responses on issues you reported
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link to="/complaints" className="btn-secondary">
              View all
            </Link>
            <Link to="/complaints/new" className="btn-primary">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Report an issue
            </Link>
          </div>
        </div>

        {myReports.loading ? (
          <Spinner label="Loading your reports…" />
        ) : myReports.error ? (
          <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">
            {myReports.error}
          </p>
        ) : (myReports.data?.items.length ?? 0) === 0 ? (
          <p className="mt-3 rounded-xl bg-slate-50 px-3 py-3 text-sm text-slate-500">
            You have not reported an issue yet. Reports about unavailable, damaged or unsafe
            facilities help administrators act faster.
          </p>
        ) : (
          <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {myReports.data?.items.map((report) => (
              <li key={report.id}>
                <Link
                  to={`/complaints/${report.id}`}
                  className="block h-full rounded-xl border border-slate-100 bg-slate-50/60 px-3 py-2.5 transition hover:border-brand-200 hover:bg-brand-50/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <code className="truncate text-[11px] font-bold tracking-wide text-slate-700">
                      {report.reference_id}
                    </code>
                    <ComplaintStatusBadge status={report.status} />
                  </div>
                  <p className="mt-1.5 truncate text-sm font-semibold text-slate-800">
                    {categoryLabel(report.category)}
                  </p>
                  <p className="truncate text-xs text-slate-500">{report.facility_name}</p>
                  {report.admin_response ? (
                    <p className="mt-1 flex items-start gap-1 text-[11px] text-brand-800">
                      <MessageSquare className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                      <span className="line-clamp-2">{report.admin_response}</span>
                    </p>
                  ) : (
                    <p className="mt-1 text-[11px] text-slate-500">
                      Updated {formatDateTime(report.last_status_at)}
                    </p>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card p-5 sm:p-6 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-900">Facility categories</h3>
            <Link to="/facilities" className="text-xs font-semibold text-brand-700 hover:underline">
              Explore all
            </Link>
          </div>
          <CategoryDonut data={data.category_distribution} />
        </div>

        <div className="card p-5 sm:p-6 lg:col-span-3">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-900">Facilities per category</h3>
            <span className="text-xs text-slate-500">{formatNumber(data.total_facilities)} total</span>
          </div>
          <div className="mt-2">
            <CategoryRiskBars data={data.category_distribution} />
          </div>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-5">
        <div className="card overflow-hidden xl:col-span-3">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <h3 className="text-base font-semibold text-slate-900">Recent predictions</h3>
            <Link to="/analytics" className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline">
              Analytics
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
          <div className="overflow-x-auto thin-scrollbar">
            <table className="min-w-full divide-y divide-slate-100 text-sm">
              <thead>
                <tr className="table-head">
                  <th className="px-5 py-3">Facility</th>
                  <th className="px-3 py-3">Availability</th>
                  <th className="px-3 py-3">Reliability</th>
                  <th className="px-3 py-3">Failure risk</th>
                  <th className="px-3 py-3">Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.recent_predictions.map((prediction) => (
                  <tr key={`${prediction.facility_id}-${prediction.prediction_timestamp}`} className="hover:bg-slate-50">
                    <td className="max-w-[220px] px-5 py-3">
                      <Link
                        to={`/facilities/${prediction.facility_id}`}
                        className="block truncate font-medium text-slate-900 hover:text-brand-700"
                      >
                        {prediction.facility_name}
                      </Link>
                      <span className="text-xs text-slate-500">
                        {prediction.facility_type} · {prediction.state}
                      </span>
                    </td>
                    <td className={`px-3 py-3 font-semibold ${availabilityTone(prediction.availability_probability)}`}>
                      {formatPercent(prediction.availability_probability)}
                    </td>
                    <td className={`px-3 py-3 font-semibold ${reliabilityTone(prediction.reliability_score)}`}>
                      {formatDecimal(prediction.reliability_score)}
                    </td>
                    <td className={`px-3 py-3 font-semibold ${failureTone(prediction.failure_probability)}`}>
                      {formatPercent(prediction.failure_probability)}
                    </td>
                    <td className="px-3 py-3">
                      <RiskBadge risk={prediction.risk_category} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card p-5 sm:p-6 xl:col-span-2">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-900">Priority watchlist</h3>
            <Link to="/map" className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline">
              Map view
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
          <p className="mt-1 text-xs text-slate-500">Highest predicted 7-day failure risk</p>

          {highRisk.loading ? (
            <Spinner label="Loading watchlist…" />
          ) : highRisk.error ? (
            <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">{highRisk.error}</p>
          ) : (
            <ul className="mt-4 space-y-3">
              {(highRisk.data?.items ?? []).map((facility) => (
                <li key={facility.id}>
                  <Link
                    to={`/facilities/${facility.id}`}
                    className="block rounded-xl border border-slate-100 p-3 transition hover:border-brand-200 hover:bg-brand-50/40"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="line-clamp-1 text-sm font-semibold text-slate-800">
                        {facility.facility_name}
                      </span>
                      <RiskBadge risk={facility.latest_prediction?.risk_category} />
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {facility.facility_type} · {facility.state}
                    </p>
                    <div className="mt-2">
                      <ProgressBar
                        value={facility.latest_prediction?.failure_probability}
                        tone={
                          (facility.latest_prediction?.failure_probability ?? 0) >= 75
                            ? "red"
                            : (facility.latest_prediction?.failure_probability ?? 0) >= 50
                              ? "amber"
                              : "green"
                        }
                        size="sm"
                      />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2.5 text-xs text-slate-500">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            Predictions refresh when operational records are added.
            <TrendingUp className="ml-auto h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
          </div>
        </div>
      </div>
    </div>
  );
}
