import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowUpRight,
  ArrowDownRight,
  Bell,
  BellOff,
  Building2,
  CalendarDays,
  Clock,
  Gauge,
  Loader2,
  MapPin,
  ShieldCheck,
  Sparkles,
  Wrench,
  AlertTriangle,
  ExternalLink,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { getFacility, getFacilityHistory } from "@/services/facilityService";
import { getFacilityWatch, unwatchFacility, watchFacility } from "@/services/notificationService";
import {
  getPredictionHistory,
  predictAvailability,
  predictFailureRisk,
  predictReliability,
} from "@/services/predictionService";
import type {
  AvailabilityResponse,
  ContributingFactor,
  FailureRiskResponse,
  ReliabilityResponse,
} from "@/types/api";
import { extractErrorMessage } from "@/services/api";
import { Badge, RiskBadge, QualityBadge } from "@/components/Badge";
import { ORIGIN_LABELS, ProvenanceBadges, VERIFICATION_LABELS } from "@/components/Provenance";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { FacilityImages } from "@/components/FacilityImages";
import { ProgressBar } from "@/components/ProgressBar";
import { ScoreGauge } from "@/charts/ScoreGauge";
import { OperationalChart } from "@/charts/OperationalChart";
import { IndiaMap } from "@/components/IndiaMap";
import { useAuth } from "@/context/AuthContext";
import { safeExternalUrl } from "@/utils/url";
import {
  availabilityTone,
  failureTone,
  formatDate,
  formatDateTime,
  formatDecimal,
  formatNumber,
  formatPercent,
  reliabilityTone,
  todayISO,
} from "@/utils/format";

type PredictionKind = "availability" | "reliability" | "failure";

interface PredictionResults {
  availability: AvailabilityResponse | null;
  reliability: ReliabilityResponse | null;
  failure: FailureRiskResponse | null;
}

function FactorList({ factors }: { factors: ContributingFactor[] }) {
  if (!factors.length) {
    return <p className="text-sm text-slate-500">No dominant factors were identified for this prediction.</p>;
  }
  return (
    <ul className="space-y-2">
      {factors.map((factor) => (
        <li key={factor.feature} className="flex items-start gap-3 rounded-xl bg-slate-50 px-3 py-2.5">
          <span
            className={`mt-0.5 rounded-full p-1 ${
              factor.direction === "above_average" ? "bg-orange-100 text-orange-700" : "bg-emerald-100 text-emerald-700"
            }`}
          >
            {factor.direction === "above_average" ? (
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium text-slate-800">{factor.label}</p>
            <p className="text-xs text-slate-500">
              Facility value {formatDecimal(factor.value)} · dataset average {formatDecimal(factor.average)} ·{" "}
              {factor.direction === "above_average" ? "above" : "below"} average
            </p>
          </div>
          <span className="text-xs font-semibold text-slate-600" title="Relative influence among the top contributing factors">
            {formatDecimal(factor.influence)}%
          </span>
        </li>
      ))}
    </ul>
  );
}

export function FacilityDetail() {
  const { facilityId } = useParams<{ facilityId: string }>();
  const id = Number(facilityId);
  const { isAdmin, user } = useAuth();

  const detail = useFetch(() => getFacility(id), [id], { enabled: Number.isFinite(id) });
  const history = useFetch(() => getFacilityHistory(id), [id], { enabled: Number.isFinite(id) });
  const predictionHistory = useFetch(() => getPredictionHistory(id), [id], {
    enabled: Number.isFinite(id),
  });

  const [targetDate, setTargetDate] = useState(() => todayISO(1));
  const [running, setRunning] = useState<PredictionKind | null>(null);
  const [predictionError, setPredictionError] = useState<string | null>(null);
  const [results, setResults] = useState<PredictionResults>({
    availability: null,
    reliability: null,
    failure: null,
  });
  const [watchBusy, setWatchBusy] = useState(false);
  const [watchError, setWatchError] = useState<string | null>(null);
  const watch = useFetch(() => getFacilityWatch(id), [id], {
    enabled: Number.isFinite(id) && Boolean(user),
  });

  if (!Number.isFinite(id)) {
    return (
      <div className="container-page py-12">
        <ErrorState title="Invalid facility" message="The facility identifier in the URL is not valid." />
      </div>
    );
  }

  if (detail.loading) return <Spinner label="Loading facility…" />;
  if (detail.error) {
    return (
      <div className="space-y-4">
        <Link to="/facilities" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to explorer
        </Link>
        <ErrorState message={detail.error} onRetry={detail.refetch} />
      </div>
    );
  }
  if (!detail.data) return null;

  const facility = detail.data;
  const prediction = facility.latest_prediction;
  const sourceUrl = safeExternalUrl(facility.source_url);

  const runPrediction = async (kind: PredictionKind) => {
    setRunning(kind);
    setPredictionError(null);
    try {
      if (kind === "availability") {
        const response = await predictAvailability(id, targetDate);
        setResults((prev) => ({ ...prev, availability: response }));
      } else if (kind === "reliability") {
        const response = await predictReliability(id);
        setResults((prev) => ({ ...prev, reliability: response }));
      } else {
        const response = await predictFailureRisk(id);
        setResults((prev) => ({ ...prev, failure: response }));
      }
      detail.refetch();
      predictionHistory.refetch();
      history.refetch();
    } catch (error) {
      setPredictionError(extractErrorMessage(error));
    } finally {
      setRunning(null);
    }
  };

  const recentOps = history.data?.operational_records.slice(-90) ?? [];

  const toggleWatch = async () => {
    setWatchBusy(true);
    setWatchError(null);
    try {
      if (watch.data?.watching) await unwatchFacility(id);
      else await watchFacility(id);
      watch.refetch();
    } catch (error) {
      setWatchError(extractErrorMessage(error));
    } finally {
      setWatchBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/facilities" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to explorer
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadges origin={facility.data_origin} status={facility.verification_status} />
          {user ? (
            <button
              type="button"
              className="btn-secondary"
              onClick={toggleWatch}
              disabled={watchBusy || watch.loading}
              title="Get in-app alerts when this facility's details or verification status change"
            >
              {watch.data?.watching ? (
                <BellOff className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Bell className="h-4 w-4" aria-hidden="true" />
              )}
              {watch.data?.watching ? "Watching" : "Watch for updates"}
            </button>
          ) : null}
          {user ? (
            <Link to={`/complaints/new?facility=${facility.id}`} className="btn-secondary">
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
              Report an issue
            </Link>
          ) : null}
          {isAdmin ? (
            <Link to={`/admin?facility=${facility.id}`} className="btn-secondary">
              <Wrench className="h-4 w-4" aria-hidden="true" />
              Manage facility
            </Link>
          ) : null}
          {watchError ? (
            <p className="w-full text-right text-xs text-red-600" role="alert">
              {watchError}
            </p>
          ) : null}
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="bg-gradient-to-r from-brand-800 to-brand-950 px-6 py-6 text-white sm:px-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center rounded-full bg-white/15 px-3 py-0.5 text-xs font-semibold uppercase tracking-wide">
                {facility.facility_type}
              </span>
              <h1 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">{facility.facility_name}</h1>
              <p className="mt-2 flex items-start gap-1.5 text-sm text-brand-100">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                {facility.address ||
                  `${facility.locality ? `${facility.locality}, ` : ""}${facility.city}, ${facility.district}, ${facility.state}`}
              </p>
            </div>
            <div className="flex flex-col items-end gap-2">
              <RiskBadge risk={prediction?.risk_category} />
              {prediction ? (
                <span className="text-xs text-brand-100">
                  Prediction snapshot {formatDateTime(prediction.prediction_timestamp)}
                </span>
              ) : null}
            </div>
          </div>
          <div className="mt-5 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
              <p className="text-[11px] uppercase tracking-wide text-brand-200">Operating hours</p>
              <p className="mt-0.5 inline-flex items-center gap-1.5 font-semibold">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                {facility.operating_hours}
              </p>
            </div>
            <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
              <p className="text-[11px] uppercase tracking-wide text-brand-200">Total capacity</p>
              <p className="mt-0.5 font-semibold">{formatNumber(facility.total_capacity)}</p>
            </div>
            <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
              <p className="text-[11px] uppercase tracking-wide text-brand-200">Latest record</p>
              <p className="mt-0.5 font-semibold">{formatDate(facility.last_recorded_at)}</p>
            </div>
            <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
              <p className="text-[11px] uppercase tracking-wide text-brand-200">Coordinates</p>
              <p className="mt-0.5 font-semibold">
                {facility.latitude.toFixed(4)}, {facility.longitude.toFixed(4)}
              </p>
            </div>
            {facility.locality ? (
              <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
                <p className="text-[11px] uppercase tracking-wide text-brand-200">Locality</p>
                <p className="mt-0.5 font-semibold">{facility.locality}</p>
              </div>
            ) : null}
            {facility.postal_code ? (
              <div className="rounded-xl bg-white/10 px-3.5 py-2.5">
                <p className="text-[11px] uppercase tracking-wide text-brand-200">PIN code</p>
                <p className="mt-0.5 font-semibold">{facility.postal_code}</p>
              </div>
            ) : null}
          </div>
        </div>

        <div className="grid gap-6 px-6 py-6 lg:grid-cols-3 sm:px-8">
          <div className="flex flex-wrap items-center justify-around gap-4">
            <ScoreGauge
              value={prediction?.availability_probability ?? null}
              label="Availability"
              color="#1d4ed8"
            />
            <ScoreGauge
              value={prediction?.reliability_score ?? null}
              label="Reliability"
              color="#10b981"
            />
            <ScoreGauge
              value={prediction?.failure_probability ?? null}
              label="Failure risk"
              color="#ef4444"
            />
          </div>
          <div className="space-y-4 lg:col-span-2">
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Prediction confidence
                </p>
                <p className="mt-1 text-xl font-bold text-slate-900">
                  {formatPercent(prediction?.confidence_score)}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">Model agreement + data quality</p>
              </div>
              <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Data quality</p>
                <p className="mt-1 text-xl font-bold text-slate-900">
                  {formatPercent(prediction?.data_quality_score)}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">Completeness · freshness · volume</p>
              </div>
              <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Data records</p>
                <p className="mt-1 text-xl font-bold text-slate-900">{formatNumber(facility.operational_records)}</p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {formatNumber(facility.maintenance_records)} maintenance · {formatNumber(facility.complaints)}{" "}
                  complaints
                </p>
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <ProgressBar
                  label="Availability probability"
                  value={prediction?.availability_probability}
                  showValue
                  tone="brand"
                />
              </div>
              <div>
                <ProgressBar
                  label="Failure probability (7-day)"
                  value={prediction?.failure_probability}
                  showValue
                  tone="red"
                />
              </div>
            </div>
            {prediction?.availability_class ? (
              <p className="text-xs text-slate-500">
                Predicted class:{" "}
                <span className="font-semibold capitalize text-slate-800">{prediction.availability_class}</span> ·
                Model version <code className="rounded bg-slate-100 px-1">{prediction.model_version}</code>
              </p>
            ) : null}
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card-pad lg:col-span-2">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Data provenance
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Where this record came from and whether an administrator has reviewed it.
              </p>
            </div>
            <ProvenanceBadges origin={facility.data_origin} status={facility.verification_status} />
          </div>

          <dl className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Source</dt>
              <dd className="mt-1 text-sm text-slate-800">
                {facility.source_name ?? "Not recorded"}
                {sourceUrl ? (
                  <a
                    href={sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-2 inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"
                  >
                    Source link
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                ) : null}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Data origin</dt>
              <dd className="mt-1 text-sm text-slate-800">{ORIGIN_LABELS[facility.data_origin]}</dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Verification</dt>
              <dd className="mt-1 text-sm text-slate-800">
                {VERIFICATION_LABELS[facility.verification_status]}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Verified by</dt>
              <dd className="mt-1 text-sm text-slate-800">
                {facility.verifier_name ??
                  (facility.verified_by !== null ? `Administrator #${facility.verified_by}` : "—")}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Verified at</dt>
              <dd className="mt-1 text-sm text-slate-800">{formatDateTime(facility.verified_at)}</dd>
            </div>
            <div>
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Last review action
              </dt>
              <dd className="mt-1 text-sm text-slate-800">{formatDateTime(facility.last_verified_at)}</dd>
            </div>
          </dl>

          <div className="mt-4">
            {facility.data_origin === "synthetic_demo" ? (
              <InlineNotice tone="warning">
                Synthetic demonstration record generated for this project. It is not real government
                information and cannot be marked as verified.
              </InlineNotice>
            ) : facility.verification_status === "verified" ? (
              <InlineNotice tone="success">
                Reviewed and verified by an administrator. Verification confirms the record's provenance,
                not live facility availability.
              </InlineNotice>
            ) : facility.verification_status === "rejected" ? (
              <InlineNotice tone="warning">
                An administrator rejected this facility during review. See the review history for the
                recorded reason.
              </InlineNotice>
            ) : (
              <InlineNotice tone="warning">
                This facility has not been verified by an administrator. Treat its source and details as
                unconfirmed.
              </InlineNotice>
            )}
          </div>
        </div>

        <div className="card-pad">
          <h2 className="text-base font-semibold text-slate-900">Review history</h2>
          <p className="mt-1 text-xs text-slate-500">Most recent administrator decisions first.</p>
          {facility.verification_history.length === 0 ? (
            <p className="mt-4 rounded-xl bg-slate-50 px-3 py-4 text-sm text-slate-500">
              No verification decisions recorded yet.
            </p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {facility.verification_history.map((event) => (
                <li key={event.id} className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone={event.action === "verified" ? "green" : "red"}>{event.action}</Badge>
                    <span className="text-[11px] text-slate-500">{formatDateTime(event.created_at)}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    {event.admin_name ?? `Administrator #${event.admin_id}`} · previous status{" "}
                    {event.previous_status}
                  </p>
                  {event.note ? <p className="mt-1 text-xs text-slate-700">“{event.note}”</p> : null}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <FacilityImages facilityId={facility.id} />

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card-pad lg:col-span-3">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Operational history</h2>
              <p className="text-xs text-slate-500">Daily uptime, downtime and utilisation (last 90 records)</p>
            </div>
            <Badge tone="slate">{recentOps.length} records</Badge>
          </div>
          {history.loading ? (
            <Spinner label="Loading history…" />
          ) : history.error ? (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{history.error}</p>
          ) : recentOps.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500">No operational records in this window.</p>
          ) : (
            <OperationalChart records={recentOps} />
          )}
        </div>

        <div className="space-y-6 lg:col-span-2">
          <div className="card-pad">
            <div className="mb-3 flex items-center gap-2">
              <Wrench className="h-4 w-4 text-amber-600" aria-hidden="true" />
              <h2 className="text-base font-semibold text-slate-900">Maintenance</h2>
            </div>
            {(history.data?.maintenance_records.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-500">No maintenance records in the last 120 days.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {history.data?.maintenance_records.slice(0, 5).map((record, index) => (
                  <li key={`${record.maintenance_date}-${index}`} className="flex items-center justify-between gap-2 py-2">
                    <div>
                      <p className="font-medium text-slate-800">{record.maintenance_type}</p>
                      <p className="text-xs text-slate-500">{formatDate(record.maintenance_date)}</p>
                    </div>
                    <div className="text-right text-xs">
                      <p className="font-semibold text-slate-700">{formatDecimal(record.downtime_duration)} h downtime</p>
                      <p className="text-slate-500">{record.maintenance_status}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="card-pad">
            <div className="mb-3 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-red-500" aria-hidden="true" />
              <h2 className="text-base font-semibold text-slate-900">Recent complaints</h2>
            </div>
            {(history.data?.complaints.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-500">No complaints in the last 120 days.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {history.data?.complaints.slice(0, 5).map((complaint, index) => (
                  <li key={`${complaint.complaint_date}-${index}`} className="flex items-center justify-between gap-2 py-2">
                    <div>
                      <p className="font-medium text-slate-800">{complaint.complaint_category}</p>
                      <p className="text-xs text-slate-500">{formatDate(complaint.complaint_date)}</p>
                    </div>
                    <div className="text-right text-xs">
                      <p className="font-semibold text-slate-700">{complaint.resolution_status}</p>
                      <p className="text-slate-500">
                        {complaint.resolution_time === null
                          ? "No resolution time"
                          : `${formatDecimal(complaint.resolution_time)} h`}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      <div className="card-pad">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Run an on-demand prediction
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Calls the live model endpoints and stores a new prediction snapshot in the database.
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label htmlFor="target-date" className="label">
                Availability target date
              </label>
              <input
                id="target-date"
                type="date"
                className="input py-2"
                value={targetDate}
                min={todayISO(1)}
                onChange={(event) => setTargetDate(event.target.value)}
              />
            </div>
            <button
              type="button"
              className="btn-primary"
              disabled={running !== null}
              onClick={() => runPrediction("availability")}
            >
              {running === "availability" ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Gauge className="h-4 w-4" aria-hidden="true" />
              )}
              Availability
            </button>
            <button
              type="button"
              className="btn-secondary"
              disabled={running !== null}
              onClick={() => runPrediction("reliability")}
            >
              {running === "reliability" ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              )}
              Reliability
            </button>
            <button
              type="button"
              className="btn-secondary"
              disabled={running !== null}
              onClick={() => runPrediction("failure")}
            >
              {running === "failure" ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
              )}
              Failure risk
            </button>
          </div>
        </div>

        {predictionError ? (
          <div className="mt-4">
            <InlineNotice tone="warning">{predictionError}</InlineNotice>
          </div>
        ) : null}

        <div className="mt-5 grid gap-4 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Availability</h3>
              <CalendarDays className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </div>
            {results.availability ? (
              <div className="mt-2 space-y-2">
                <p className={`text-2xl font-bold ${availabilityTone(results.availability.availability_probability)}`}>
                  {formatPercent(results.availability.availability_probability)}
                </p>
                <p className="text-xs text-slate-500">
                  Target {formatDate(results.availability.target_date)} · confidence{" "}
                  {formatPercent(results.availability.confidence_score)} · data quality{" "}
                  {formatPercent(results.availability.data_quality_score)}
                </p>
                <p className="text-xs text-slate-500">
                  Freshness: {formatDecimal(results.availability.data_freshness_days)} day(s) since last record
                </p>
                <div className="space-y-1.5 border-t border-slate-100 pt-2">
                  {Object.entries(results.availability.model_probabilities).map(([model, value]) => (
                    <div key={model} className="flex items-center justify-between text-xs">
                      <span className="text-slate-600">{model}</span>
                      <span className="font-semibold text-slate-800">{formatPercent(value)}</span>
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-slate-400">
                  Predicted class: {results.availability.availability_class}
                </p>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">Run the model to estimate availability for the selected date.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Reliability</h3>
              <ShieldCheck className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </div>
            {results.reliability ? (
              <div className="mt-2 space-y-2">
                <p className={`text-2xl font-bold ${reliabilityTone(results.reliability.reliability_score)}`}>
                  {formatDecimal(results.reliability.reliability_score)}
                </p>
                <p className="text-xs text-slate-500">Data sufficiency: {results.reliability.data_sufficiency}</p>
                <div className="space-y-1.5 border-t border-slate-100 pt-2">
                  {Object.entries(results.reliability.components).map(([component, value]) => (
                    <div key={component} className="flex items-center justify-between text-xs">
                      <span className="capitalize text-slate-600">{component.replaceAll("_", " ")}</span>
                      <span className="font-semibold text-slate-800">{formatPercent(value)}</span>
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-slate-400">
                  Weights: {Object.entries(results.reliability.weights).map(([key, value]) => `${key} ${Math.round(value * 100)}%`).join(" · ")}
                </p>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">
                Compute the transparent weighted reliability score for the latest data.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Failure risk</h3>
              <AlertTriangle className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </div>
            {results.failure ? (
              <div className="mt-2 space-y-2">
                <p className={`text-2xl font-bold ${failureTone(results.failure.failure_probability)}`}>
                  {formatPercent(results.failure.failure_probability)}
                </p>
                <div className="flex items-center gap-2">
                  <RiskBadge risk={results.failure.risk_category} />
                  <span className="text-xs text-slate-500">{results.failure.horizon_days}-day horizon</span>
                </div>
                <p className="text-xs text-slate-500">
                  Confidence {formatPercent(results.failure.confidence_score)} · data quality{" "}
                  {formatPercent(results.failure.data_quality_score)}
                </p>
                <div className="border-t border-slate-100 pt-2">
                  <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Contributing factors
                  </p>
                  <FactorList factors={results.failure.contributing_factors} />
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">
                Estimate interruption risk and inspect the strongest contributing factors.
              </p>
            )}
          </div>
        </div>

        {results.availability?.notes.length || results.failure?.notes.length ? (
          <ul className="mt-4 space-y-1 text-xs text-slate-500">
            {[...(results.availability?.notes ?? []), ...(results.failure?.notes ?? [])].map((note, index) => (
              <li key={index}>• {note}</li>
            ))}
          </ul>
        ) : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card-pad lg:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Prediction snapshots</h2>
            <Badge tone="slate">{predictionHistory.data?.history.length ?? 0} stored</Badge>
          </div>
          {predictionHistory.loading ? (
            <Spinner label="Loading predictions…" />
          ) : (predictionHistory.data?.history.length ?? 0) === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">
              No predictions stored yet. Run one above to create a snapshot.
            </p>
          ) : (
            <div className="overflow-x-auto thin-scrollbar">
              <table className="min-w-full divide-y divide-slate-100 text-sm">
                <thead>
                  <tr className="table-head">
                    <th className="px-2 py-2">Timestamp</th>
                    <th className="px-2 py-2">Target</th>
                    <th className="px-2 py-2">Availability</th>
                    <th className="px-2 py-2">Reliability</th>
                    <th className="px-2 py-2">Failure</th>
                    <th className="px-2 py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {predictionHistory.data?.history.slice(0, 10).map((item) => (
                    <tr key={item.id}>
                      <td className="whitespace-nowrap px-2 py-2 text-xs text-slate-600">
                        {formatDateTime(item.prediction_timestamp)}
                      </td>
                      <td className="whitespace-nowrap px-2 py-2 text-xs text-slate-600">
                        {formatDate(item.target_date)}
                      </td>
                      <td className={`px-2 py-2 font-semibold ${availabilityTone(item.availability_probability)}`}>
                        {formatPercent(item.availability_probability)}
                      </td>
                      <td className={`px-2 py-2 font-semibold ${reliabilityTone(item.reliability_score)}`}>
                        {formatDecimal(item.reliability_score)}
                      </td>
                      <td className={`px-2 py-2 font-semibold ${failureTone(item.failure_probability)}`}>
                        {formatPercent(item.failure_probability)}
                      </td>
                      <td className="px-2 py-2">
                        <RiskBadge risk={item.risk_category} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card-pad lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Location</h2>
            <a
              href={`https://www.openstreetmap.org/?mlat=${facility.latitude}&mlon=${facility.longitude}#map=12/${facility.latitude}/${facility.longitude}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"
            >
              OpenStreetMap
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          </div>
          <IndiaMap facilities={[facility]} height="260px" showLegend={false} />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500">
        <Building2 className="h-4 w-4 text-slate-400" aria-hidden="true" />
        Facility ID #{facility.id} · Added {formatDate(facility.created_at)} · Last updated{" "}
        {formatDate(facility.updated_at)}
        <span className="ml-auto inline-flex items-center gap-1.5">
          Data quality status: <QualityBadge status={(prediction?.data_quality_score ?? 0) >= 85 ? "Excellent" : (prediction?.data_quality_score ?? 0) >= 70 ? "Good" : "Fair"} />
        </span>
      </div>
    </div>
  );
}
