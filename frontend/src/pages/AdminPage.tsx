import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  BadgeCheck,
  BarChart3,
  Building2,
  CheckCircle2,
  Database,
  FileWarning,
  Gauge,
  Loader2,
  Mail,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  RotateCw,
  Send,
  ShieldCheck,
  Trash2,
  Upload,
  Wrench,
  X,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import {
  addOperationalRecord,
  createFacility,
  deleteFacility,
  getFacility,
  getFacilityHistory,
  listFacilities,
  listOperationalRecords,
  updateFacility,
} from "@/services/facilityService";
import {
  getDashboardSummary,
  getRiskList,
  refreshAllPredictions,
} from "@/services/dashboardService";
import {
  getEmailOutboxStatus,
  getOperationsSummary,
  processEmailOutbox,
  retryFailedEmails,
} from "@/services/adminService";
import { getDataQuality, getDataStatistics } from "@/services/dataService";
import { extractErrorMessage } from "@/services/api";
import type { Facility, FacilityFormValues, RiskItem } from "@/types/api";
import { Badge, QualityBadge, RiskBadge } from "@/components/Badge";
import { ProvenanceBadge, ProvenanceBadges } from "@/components/Provenance";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { StatCard } from "@/components/StatCard";
import { Pagination } from "@/components/Pagination";
import { ProgressBar } from "@/components/ProgressBar";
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

const FACILITY_TYPES = [
  "Government Hospital",
  "Government Clinic",
  "Public Toilet",
  "Drinking Water Facility",
  "Government School",
  "Bus Station",
  "Railway Facility",
  "Public Parking",
  "Community Shelter",
  "Other Public Infrastructure",
  "Hospital",
  "Clinic",
  "Bus Stop",
  "Railway Station",
  "College",
  "University",
  "Community Centre",
  "Government Office",
  "Public Shelter",
  "School",
  "Police Station",
  "Fire Station",
  "Metro Station",
  "Bus Route",
  "Metro Route",
  "Train",
];

type Tab = "overview" | "facilities" | "records" | "quality";

interface Banner {
  tone: "success" | "warning";
  text: string;
}

const EMPTY_FORM: FacilityFormValues = {
  facility_name: "",
  facility_type: FACILITY_TYPES[0],
  state: "",
  district: "",
  city: "",
  address: "",
  latitude: 20.5937,
  longitude: 78.9629,
  operating_hours: "24x7",
  total_capacity: 100,
};

function FacilityForm({
  initial,
  submitting,
  error,
  onSubmit,
  onCancel,
}: {
  initial: Facility | null;
  submitting: boolean;
  error: string | null;
  onSubmit: (values: FacilityFormValues) => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState<FacilityFormValues>(() =>
    initial
      ? {
          facility_name: initial.facility_name,
          facility_type: initial.facility_type,
          state: initial.state,
          district: initial.district,
          city: initial.city,
          address: initial.address,
          latitude: initial.latitude,
          longitude: initial.longitude,
          operating_hours: initial.operating_hours,
          total_capacity: initial.total_capacity,
        }
      : EMPTY_FORM,
  );

  const set = <K extends keyof FacilityFormValues>(key: K, value: FacilityFormValues[K]) =>
    setValues((prev) => ({ ...prev, [key]: value }));

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit({
      ...values,
      facility_name: values.facility_name.trim(),
      state: values.state.trim(),
      district: values.district.trim(),
      city: values.city.trim(),
    });
  };

  return (
    <form onSubmit={handleSubmit} className="card-pad border-brand-200">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          {initial ? <Pencil className="h-4 w-4 text-brand-600" aria-hidden="true" /> : <Plus className="h-4 w-4 text-brand-600" aria-hidden="true" />}
          {initial ? `Edit facility #${initial.id}` : "Register a new facility"}
        </h3>
        <button type="button" className="btn-ghost px-2 py-1" onClick={onCancel} aria-label="Close form">
          <X className="h-4 w-4" />
        </button>
      </div>

      {error ? (
        <div className="mb-4">
          <InlineNotice tone="warning">{error}</InlineNotice>
        </div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="sm:col-span-2">
          <label htmlFor="facility-name" className="label">
            Facility name *
          </label>
          <input
            id="facility-name"
            className="input"
            required
            minLength={2}
            value={values.facility_name}
            onChange={(event) => set("facility_name", event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="facility-type" className="label">
            Category *
          </label>
          <select
            id="facility-type"
            className="input"
            value={values.facility_type}
            onChange={(event) => set("facility_type", event.target.value)}
          >
            {FACILITY_TYPES.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="facility-state" className="label">
            State *
          </label>
          <input id="facility-state" className="input" required value={values.state} onChange={(event) => set("state", event.target.value)} />
        </div>
        <div>
          <label htmlFor="facility-district" className="label">
            District *
          </label>
          <input id="facility-district" className="input" required value={values.district} onChange={(event) => set("district", event.target.value)} />
        </div>
        <div>
          <label htmlFor="facility-city" className="label">
            City *
          </label>
          <input id="facility-city" className="input" required value={values.city} onChange={(event) => set("city", event.target.value)} />
        </div>
        <div className="sm:col-span-2 lg:col-span-3">
          <label htmlFor="facility-address" className="label">
            Address
          </label>
          <input id="facility-address" className="input" value={values.address} onChange={(event) => set("address", event.target.value)} />
        </div>
        <div>
          <label htmlFor="facility-lat" className="label">
            Latitude *
          </label>
          <input
            id="facility-lat"
            className="input"
            type="number"
            step="0.0001"
            min={-90}
            max={90}
            required
            value={values.latitude}
            onChange={(event) => set("latitude", Number(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="facility-lon" className="label">
            Longitude *
          </label>
          <input
            id="facility-lon"
            className="input"
            type="number"
            step="0.0001"
            min={-180}
            max={180}
            required
            value={values.longitude}
            onChange={(event) => set("longitude", Number(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="facility-hours" className="label">
            Operating hours
          </label>
          <input id="facility-hours" className="input" value={values.operating_hours} onChange={(event) => set("operating_hours", event.target.value)} />
        </div>
        <div>
          <label htmlFor="facility-capacity" className="label">
            Total capacity
          </label>
          <input
            id="facility-capacity"
            className="input"
            type="number"
            min={0}
            value={values.total_capacity}
            onChange={(event) => set("total_capacity", Number(event.target.value))}
          />
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2">
        <button type="submit" className="btn-primary" disabled={submitting}>
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
          {initial ? "Save changes" : "Create facility"}
        </button>
        <button type="button" className="btn-secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </button>
        <span className="text-xs text-slate-500">
          New facilities need operational records before predictions can be generated.
        </span>
      </div>
    </form>
  );
}

function AdminRecordForm({ facilityId, onSaved }: { facilityId: number; onSaved: () => void }) {
  const [recordedAt, setRecordedAt] = useState(() => todayISO(0));
  const [status, setStatus] = useState("operational");
  const [uptime, setUptime] = useState(24);
  const [downtime, setDowntime] = useState(0);
  const [utilization, setUtilization] = useState(60);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<Banner | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setMessage(null);
    if (uptime + downtime > 24.5) {
      setMessage({ tone: "warning", text: "Uptime + downtime cannot exceed 24 hours." });
      return;
    }
    setSubmitting(true);
    try {
      const response = await addOperationalRecord(facilityId, {
        recorded_at: recordedAt,
        operational_status: status,
        uptime_hours: uptime,
        downtime_hours: downtime,
        utilization_rate: Math.min(1, Math.max(0, utilization / 100)),
        data_source: "manual-admin-entry",
      });
      setMessage({ tone: "success", text: response.message });
      setRecordedAt(todayISO(0));
      onSaved();
    } catch (error) {
      setMessage({ tone: "warning", text: extractErrorMessage(error) });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="card-pad">
      <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
        <Database className="h-4 w-4 text-brand-600" aria-hidden="true" />
        Add an operational record
      </h3>
      <p className="mt-1 text-xs text-slate-500">
        Saves an administrator-entered daily record, marked as non-synthetic and stored under this
        facility. Triggers a prediction refresh when enough history exists.
      </p>

      {message ? (
        <div className="mt-3">
          <InlineNotice tone={message.tone}>{message.text}</InlineNotice>
        </div>
      ) : null}

      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label htmlFor="record-date" className="label">
            Date *
          </label>
          <input
            id="record-date"
            type="date"
            className="input"
            required
            value={recordedAt}
            onChange={(event) => setRecordedAt(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="record-status" className="label">
            Status *
          </label>
          <select id="record-status" className="input" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="operational">Operational</option>
            <option value="partial">Partial</option>
            <option value="down">Down</option>
          </select>
        </div>
        <div>
          <label htmlFor="record-uptime" className="label">
            Uptime hours
          </label>
          <input
            id="record-uptime"
            type="number"
            className="input"
            min={0}
            max={24}
            step={0.1}
            value={uptime}
            onChange={(event) => setUptime(Number(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="record-downtime" className="label">
            Downtime hours
          </label>
          <input
            id="record-downtime"
            type="number"
            className="input"
            min={0}
            max={24}
            step={0.1}
            value={downtime}
            onChange={(event) => setDowntime(Number(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="record-util" className="label">
            Utilisation (%)
          </label>
          <input
            id="record-util"
            type="number"
            className="input"
            min={0}
            max={100}
            step={1}
            value={utilization}
            onChange={(event) => setUtilization(Number(event.target.value))}
          />
        </div>
      </div>

      <button type="submit" className="btn-primary mt-4" disabled={submitting}>
        {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Plus className="h-4 w-4" aria-hidden="true" />}
        Store record
      </button>
    </form>
  );
}

function RiskTable({ risks }: { risks: RiskItem[] }) {
  if (!risks.length) {
    return <EmptyState title="No high-risk facilities" description="No facilities match the selected risk filter." />;
  }
  return (
    <div className="overflow-x-auto thin-scrollbar">
      <table className="min-w-full divide-y divide-slate-100 text-sm">
        <thead>
          <tr className="table-head">
            <th className="px-4 py-3">Facility</th>
            <th className="px-3 py-3">Failure risk</th>
            <th className="px-3 py-3">Availability</th>
            <th className="px-3 py-3">Reliability</th>
            <th className="px-3 py-3">Confidence</th>
            <th className="px-3 py-3">Anomaly</th>
            <th className="px-3 py-3">Risk</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {risks.map((risk) => (
            <tr key={risk.facility_id} className="hover:bg-slate-50">
              <td className="max-w-[240px] px-4 py-3">
                <Link to={`/facilities/${risk.facility_id}`} className="block truncate font-medium text-slate-900 hover:text-brand-700">
                  {risk.facility_name}
                </Link>
                <span className="text-xs text-slate-500">
                  {risk.facility_type} · {risk.district}, {risk.state}
                </span>
              </td>
              <td className={`px-3 py-3 font-semibold ${failureTone(risk.failure_probability)}`}>
                {formatPercent(risk.failure_probability)}
              </td>
              <td className={`px-3 py-3 ${availabilityTone(risk.availability_probability)}`}>
                {formatPercent(risk.availability_probability)}
              </td>
              <td className={`px-3 py-3 ${reliabilityTone(risk.reliability_score)}`}>
                {formatDecimal(risk.reliability_score)}
              </td>
              <td className="px-3 py-3 text-slate-600">{formatPercent(risk.confidence_score)}</td>
              <td className="px-3 py-3">
                {risk.is_anomaly ? (
                  <Badge tone="amber">Unusual</Badge>
                ) : (
                  <span className="text-xs text-slate-400">Normal</span>
                )}
              </td>
              <td className="px-3 py-3">
                <RiskBadge risk={risk.risk_category} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AdminPage() {
  const [searchParams] = useSearchParams();
  const initialFacility = Number(searchParams.get("facility") ?? 0);
  const [tab, setTab] = useState<Tab>(initialFacility > 0 ? "records" : "overview");
  const [activeFacilityId, setActiveFacilityId] = useState<number | null>(
    initialFacility > 0 ? initialFacility : null,
  );
  const [banner, setBanner] = useState<Banner | null>(null);

  const summary = useFetch(() => getDashboardSummary(), []);
  const risks = useFetch(() => getRiskList({ limit: 200 }), []);
  const quality = useFetch(() => getDataQuality({ limit: 200 }), []);
  const statistics = useFetch(() => getDataStatistics(), []);
  const operations = useFetch(() => getOperationsSummary(), []);
  const emailStatus = useFetch(() => getEmailOutboxStatus(), []);
  const [emailBusy, setEmailBusy] = useState<"process" | "retry" | null>(null);

  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 350);
  const [page, setPage] = useState(1);
  const facilities = useFetch(
    () => listFacilities({ page, page_size: 10, search: debouncedSearch || undefined, sort: "name" }),
    [page, debouncedSearch],
  );

  const [riskFilter, setRiskFilter] = useState("");
  const [qualityFilter, setQualityFilter] = useState("");

  const [editing, setEditing] = useState<Facility | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [recordsRefresh, setRecordsRefresh] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  const activeDetail = useFetch(() => getFacility(activeFacilityId as number), [activeFacilityId], {
    enabled: activeFacilityId !== null,
  });
  const activeHistory = useFetch(
    () => getFacilityHistory(activeFacilityId as number, 120),
    [activeFacilityId, recordsRefresh],
    { enabled: activeFacilityId !== null },
  );
  const activeRecords = useFetch(
    () => listOperationalRecords(activeFacilityId as number, 14),
    [activeFacilityId, recordsRefresh],
    { enabled: activeFacilityId !== null },
  );

  useEffect(() => {
    if (initialFacility > 0) {
      setActiveFacilityId(initialFacility);
      setTab("records");
    }
  }, [initialFacility]);

  const filteredRisks = useMemo(() => {
    const items = risks.data ?? [];
    return riskFilter ? items.filter((item) => item.risk_category === riskFilter) : items;
  }, [risks.data, riskFilter]);

  const filteredQuality = useMemo(() => {
    const items = quality.data?.facilities ?? [];
    return qualityFilter ? items.filter((item) => item.data_status === qualityFilter) : items;
  }, [quality.data, qualityFilter]);

  const refreshEverything = async () => {
    setRefreshing(true);
    setBanner(null);
    try {
      const response = await refreshAllPredictions();
      setBanner({ tone: "success", text: response.message });
      summary.refetch();
      risks.refetch();
      facilities.refetch();
      quality.refetch();
      operations.refetch();
      if (activeFacilityId !== null) {
        activeDetail.refetch();
        activeHistory.refetch();
      }
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
    } finally {
      setRefreshing(false);
    }
  };

  const handleSaveFacility = async (values: FacilityFormValues) => {
    setFormSubmitting(true);
    setFormError(null);
    try {
      if (editing) {
        await updateFacility(editing.id, values);
        setBanner({ tone: "success", text: `Facility '${values.facility_name}' updated.` });
      } else {
        const created = await createFacility(values);
        setBanner({
          tone: "success",
          text: `Facility '${created.facility_name}' created. Add operational records to enable predictions.`,
        });
      }
      setEditing(null);
      setShowCreate(false);
      facilities.refetch();
      summary.refetch();
      if (activeFacilityId !== null) activeDetail.refetch();
    } catch (error) {
      setFormError(extractErrorMessage(error));
    } finally {
      setFormSubmitting(false);
    }
  };

  const handleDelete = async (facility: Facility) => {
    const confirmed = window.confirm(
      `Delete '${facility.facility_name}'? This permanently removes its operational records, maintenance, complaints and predictions.`,
    );
    if (!confirmed) return;
    try {
      const response = await deleteFacility(facility.id);
      setBanner({ tone: "success", text: response.message });
      if (activeFacilityId === facility.id) setActiveFacilityId(null);
      facilities.refetch();
      summary.refetch();
      risks.refetch();
      operations.refetch();
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
    }
  };

  const handleProcessEmail = async () => {
    setEmailBusy("process");
    setBanner(null);
    try {
      const result = await processEmailOutbox();
      setBanner({ tone: result.configured ? "success" : "warning", text: result.message });
      emailStatus.refetch();
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
    } finally {
      setEmailBusy(null);
    }
  };

  const handleRetryEmail = async () => {
    setEmailBusy("retry");
    setBanner(null);
    try {
      const result = await retryFailedEmails([], true);
      setBanner({ tone: result.configured ? "success" : "warning", text: result.message });
      emailStatus.refetch();
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
    } finally {
      setEmailBusy(null);
    }
  };

  const openRecords = (facilityId: number) => {
    setActiveFacilityId(facilityId);
    setTab("records");
    setBanner(null);
  };

  const tabs: { key: Tab; label: string; icon: typeof BarChart3 }[] = [
    { key: "overview", label: "Risk monitoring", icon: AlertTriangle },
    { key: "facilities", label: "Facilities", icon: Building2 },
    { key: "records", label: "Records & reviews", icon: Wrench },
    { key: "quality", label: "Data quality", icon: Gauge },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Administrator-only management and monitoring</p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <ShieldCheck className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Administrator Console
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge />
          <Link to="/admin/verify" className="btn-secondary">
            <BadgeCheck className="h-4 w-4" aria-hidden="true" />
            Verification queue
          </Link>
          <Link to="/admin/import" className="btn-secondary">
            <Upload className="h-4 w-4" aria-hidden="true" />
            Bulk import
          </Link>
          <button type="button" className="btn-primary" onClick={refreshEverything} disabled={refreshing}>
            {refreshing ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
            Refresh all predictions
          </button>
        </div>
      </div>

      {banner ? <InlineNotice tone={banner.tone}>{banner.text}</InlineNotice> : null}

      <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1.5">
        {tabs.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key)}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-semibold transition ${
              tab === item.key ? "bg-brand-700 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <item.icon className="h-4 w-4" aria-hidden="true" />
            {item.label}
          </button>
        ))}
      </div>

      {tab === "overview" ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Facilities"
              value={formatNumber(summary.data?.total_facilities ?? 0)}
              hint={`${formatNumber(summary.data?.facilities_with_predictions ?? 0)} with predictions`}
              icon={Building2}
              tone="brand"
            />
            <StatCard
              label="High / critical risk"
              value={formatNumber(summary.data?.high_risk_facilities ?? 0)}
              hint="From latest prediction snapshots"
              icon={AlertTriangle}
              tone="red"
            />
            <StatCard
              label="Average reliability"
              value={formatDecimal(summary.data?.average_reliability)}
              hint={`Availability ${formatPercent(summary.data?.average_availability)}`}
              icon={Gauge}
              tone="green"
            />
            <StatCard
              label="Data quality"
              value={formatPercent(quality.data?.average_quality)}
              hint={`${formatNumber(quality.data?.counts.Excellent ?? 0)} excellent · ${formatNumber(quality.data?.counts.Poor ?? 0)} poor`}
              icon={Database}
              tone="amber"
            />
          </div>

          <div className="space-y-4">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Operations overview</h3>
                <p className="text-xs text-slate-500">
                  Complaint load, maintenance activity, verification status, data freshness and prediction
                  staleness.
                </p>
              </div>
              <button
                type="button"
                className="btn-ghost px-2 py-1 text-xs"
                onClick={() => operations.refetch()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh
              </button>
            </div>
            {operations.loading ? (
              <Spinner label="Loading operations summary…" />
            ) : operations.error ? (
              <ErrorState message={operations.error} onRetry={operations.refetch} />
            ) : operations.data ? (
              <>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
                  <StatCard
                    label="Pending complaints"
                    value={formatNumber(operations.data.pending_complaints.active)}
                    hint={`${formatNumber(operations.data.pending_complaints.unassigned)} unassigned · ${formatNumber(
                      operations.data.pending_complaints.older_than_7_days,
                    )} older than 7 days`}
                    icon={MessageSquare}
                    tone="amber"
                  />
                  <StatCard
                    label="Maintenance (30 days)"
                    value={formatNumber(operations.data.maintenance.last_30_days)}
                    hint={`${formatNumber(
                      operations.data.maintenance.upcoming_scheduled,
                    )} scheduled upcoming · ${formatDecimal(
                      operations.data.maintenance.total_downtime_hours,
                    )} downtime hours`}
                    icon={Wrench}
                    tone="brand"
                  />
                  <StatCard
                    label="Verified facilities"
                    value={formatNumber(operations.data.verification.by_status.verified)}
                    hint={`${formatNumber(
                      operations.data.verification.by_status.unverified,
                    )} unverified · ${formatNumber(
                      operations.data.verification.by_status.rejected,
                    )} rejected · ${formatNumber(
                      operations.data.verification.verified_last_30_days,
                    )} verified in 30 days`}
                    icon={BadgeCheck}
                    tone="green"
                  />
                  <StatCard
                    label="Recent data (7 days)"
                    value={formatNumber(operations.data.freshness.within_7_days)}
                    hint={`${formatNumber(
                      operations.data.freshness.older_than_30_days,
                    )} older than 30 days · ${formatNumber(
                      operations.data.freshness.never,
                    )} without records`}
                    icon={Database}
                    tone="slate"
                  />
                  <StatCard
                    label="High / critical predictions"
                    value={formatNumber(operations.data.predictions.high_or_critical)}
                    hint={`${formatNumber(
                      operations.data.predictions.stale,
                    )} stale (older than ${
                      operations.data.predictions.staleness_days
                    } days)`}
                    icon={AlertTriangle}
                    tone="red"
                  />
                </div>
                <InlineNotice tone="info">{operations.data.disclaimer}</InlineNotice>
              </>
            ) : null}
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">High-risk monitoring</h3>
                <p className="text-xs text-slate-500">Sorted by predicted 7-day failure probability</p>
              </div>
              <select
                className="input w-auto py-2"
                value={riskFilter}
                onChange={(event) => setRiskFilter(event.target.value)}
                aria-label="Filter by risk category"
              >
                <option value="">All risk levels</option>
                {["Low", "Moderate", "High", "Critical"].map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </div>
            {risks.loading ? (
              <Spinner label="Loading risk monitor…" />
            ) : risks.error ? (
              <div className="p-5">
                <ErrorState message={risks.error} onRetry={risks.refetch} />
              </div>
            ) : (
              <RiskTable risks={filteredRisks.slice(0, 50)} />
            )}
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <Mail className="h-4 w-4 text-brand-600" aria-hidden="true" />
                  Email delivery
                </h3>
                <p className="text-xs text-slate-500">
                  Email is queued only when an SMTP provider is configured and the recipient opted in
                  with a verified address. Failed sends are retried with backoff.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleProcessEmail}
                  disabled={
                    emailBusy !== null ||
                    !emailStatus.data?.email.configured ||
                    (emailStatus.data?.counts.pending ?? 0) === 0
                  }
                >
                  {emailBusy === "process" ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Send className="h-4 w-4" aria-hidden="true" />
                  )}
                  Process queue
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleRetryEmail}
                  disabled={
                    emailBusy !== null ||
                    !emailStatus.data?.email.configured ||
                    (emailStatus.data?.counts.failed ?? 0) === 0
                  }
                >
                  {emailBusy === "retry" ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <RotateCw className="h-4 w-4" aria-hidden="true" />
                  )}
                  Retry failed
                </button>
              </div>
            </div>
            {emailStatus.loading ? (
              <Spinner label="Loading email delivery status…" />
            ) : emailStatus.error ? (
              <div className="p-5">
                <ErrorState message={emailStatus.error} onRetry={emailStatus.refetch} />
              </div>
            ) : emailStatus.data ? (
              <div className="space-y-4 px-5 py-4">
                <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
                  <Badge tone={emailStatus.data.email.configured ? "green" : "slate"}>
                    {emailStatus.data.email.configured ? "Provider configured" : "No provider"}
                  </Badge>
                  <span>
                    Provider: <span className="font-medium text-slate-800">{emailStatus.data.email.provider}</span>
                  </span>
                  {emailStatus.data.email.from_email ? (
                    <span>
                      From:{" "}
                      <span className="font-medium text-slate-800">{emailStatus.data.email.from_email}</span>
                    </span>
                  ) : null}
                  <span className="text-xs text-slate-500">{emailStatus.data.email.message}</span>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Badge tone="amber">{formatNumber(emailStatus.data.counts.pending)} pending</Badge>
                  <Badge tone="green">{formatNumber(emailStatus.data.counts.sent)} sent</Badge>
                  <Badge tone="red">{formatNumber(emailStatus.data.counts.failed)} failed</Badge>
                  <Badge tone="slate">{formatNumber(emailStatus.data.counts.total)} total</Badge>
                </div>

                {emailStatus.data.recent.length === 0 ? (
                  <p className="rounded-xl bg-slate-50 px-3 py-4 text-sm text-slate-500">
                    No email has been queued yet.
                  </p>
                ) : (
                  <div className="overflow-x-auto thin-scrollbar">
                    <table className="min-w-full divide-y divide-slate-100 text-xs">
                      <thead>
                        <tr className="table-head">
                          <th className="px-3 py-2">Recipient</th>
                          <th className="px-3 py-2">Subject</th>
                          <th className="px-3 py-2">Status</th>
                          <th className="px-3 py-2">Attempts</th>
                          <th className="px-3 py-2">Last activity</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {emailStatus.data.recent.map((item) => (
                          <tr key={item.id}>
                            <td className="px-3 py-2 text-slate-700">{item.recipient_email}</td>
                            <td className="max-w-[260px] truncate px-3 py-2 text-slate-700">{item.subject}</td>
                            <td className="px-3 py-2">
                              <Badge
                                tone={
                                  item.status === "sent"
                                    ? "green"
                                    : item.status === "failed"
                                      ? "red"
                                      : "amber"
                                }
                              >
                                {item.status}
                              </Badge>
                            </td>
                            <td className="px-3 py-2 text-slate-600">
                              {item.attempts} / {item.max_attempts}
                            </td>
                            <td className="px-3 py-2 text-slate-500">
                              {item.last_error ? (
                                <span className="text-red-600">{item.last_error}</span>
                              ) : item.sent_at ? (
                                formatDateTime(item.sent_at)
                              ) : (
                                formatDateTime(item.created_at)
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      ) : null}

      {tab === "facilities" ? (
        <div className="space-y-4">
          {showCreate || editing ? (
            <FacilityForm
              key={editing ? `edit-${editing.id}` : "create"}
              initial={editing}
              submitting={formSubmitting}
              error={formError}
              onSubmit={handleSaveFacility}
              onCancel={() => {
                setEditing(null);
                setShowCreate(false);
                setFormError(null);
              }}
            />
          ) : null}

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Facility registry</h3>
                <p className="text-xs text-slate-500">Create, edit and delete facility records</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="search"
                  className="input w-56 py-2"
                  placeholder="Search facilities…"
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setPage(1);
                  }}
                  aria-label="Search facilities"
                />
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => {
                    setEditing(null);
                    setShowCreate(true);
                    setFormError(null);
                  }}
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  New facility
                </button>
              </div>
            </div>

            {facilities.loading ? (
              <Spinner label="Loading facilities…" />
            ) : facilities.error ? (
              <div className="p-5">
                <ErrorState message={facilities.error} onRetry={facilities.refetch} />
              </div>
            ) : (
              <>
                <div className="overflow-x-auto thin-scrollbar">
                  <table className="min-w-full divide-y divide-slate-100 text-sm">
                    <thead>
                      <tr className="table-head">
                        <th className="px-5 py-3">Facility</th>
                        <th className="px-3 py-3">Location</th>
                        <th className="px-3 py-3">Trust</th>
                        <th className="px-3 py-3">Reliability</th>
                        <th className="px-3 py-3">Risk</th>
                        <th className="px-3 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(facilities.data?.items ?? []).map((facility) => (
                        <tr key={facility.id} className="hover:bg-slate-50">
                          <td className="px-5 py-3">
                            <Link to={`/facilities/${facility.id}`} className="font-medium text-slate-900 hover:text-brand-700">
                              {facility.facility_name}
                            </Link>
                            <p className="text-xs text-slate-500">
                              #{facility.id} · {facility.facility_type}
                            </p>
                          </td>
                          <td className="px-3 py-3 text-xs text-slate-600">
                            {facility.city}, {facility.district}
                            <br />
                            {facility.state}
                          </td>
                          <td className="px-3 py-3">
                            <ProvenanceBadges
                              origin={facility.data_origin}
                              status={facility.verification_status}
                            />
                          </td>
                          <td className={`px-3 py-3 font-semibold ${reliabilityTone(facility.latest_prediction?.reliability_score)}`}>
                            {formatDecimal(facility.latest_prediction?.reliability_score)}
                          </td>
                          <td className="px-3 py-3">
                            <RiskBadge risk={facility.latest_prediction?.risk_category} />
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex flex-wrap items-center justify-end gap-1">
                              <button
                                type="button"
                                className="btn-ghost px-2 py-1 text-xs"
                                onClick={() => openRecords(facility.id)}
                                title="Manage records"
                              >
                                <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
                                Records
                              </button>
                              <button
                                type="button"
                                className="btn-ghost px-2 py-1 text-xs"
                                onClick={() => {
                                  setEditing(facility);
                                  setShowCreate(false);
                                  setFormError(null);
                                }}
                              >
                                <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                                Edit
                              </button>
                              <button
                                type="button"
                                className="btn-ghost px-2 py-1 text-xs text-red-600 hover:bg-red-50"
                                onClick={() => handleDelete(facility)}
                              >
                                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                Delete
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="border-t border-slate-100 px-5 py-3">
                  <Pagination
                    page={facilities.data?.page ?? 1}
                    pages={facilities.data?.pages ?? 1}
                    total={facilities.data?.total}
                    onPageChange={setPage}
                  />
                </div>
              </>
            )}
          </div>
        </div>
      ) : null}

      {tab === "records" ? (
        <div className="space-y-4">
          <div className="card-pad">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Select a facility</h3>
                <p className="text-xs text-slate-500">
                  Use the Facilities tab or enter a facility ID to manage its records and review complaints/maintenance.
                </p>
              </div>
              <div className="flex items-end gap-2">
                <div>
                  <label htmlFor="active-facility" className="label">
                    Facility ID
                  </label>
                  <input
                    id="active-facility"
                    type="number"
                    min={1}
                    className="input w-28 py-2"
                    value={activeFacilityId ?? ""}
                    placeholder="e.g. 1"
                    onChange={(event) => {
                      const value = Number(event.target.value);
                      setActiveFacilityId(Number.isFinite(value) && value > 0 ? value : null);
                      setBanner(null);
                    }}
                  />
                </div>
                <Link to="/facilities" className="btn-secondary py-2.5">
                  Browse registry
                </Link>
              </div>
            </div>
          </div>

          {activeFacilityId === null ? (
            <div className="card-pad">
              <EmptyState
                title="No facility selected"
                description="Pick a facility from the registry to add operational records and review complaints and maintenance."
                action={
                  <button type="button" className="btn-primary" onClick={() => setTab("facilities")}>
                    Open facility registry
                  </button>
                }
              />
            </div>
          ) : activeDetail.loading ? (
            <Spinner label="Loading facility…" />
          ) : activeDetail.error ? (
            <ErrorState message={activeDetail.error} onRetry={activeDetail.refetch} />
          ) : activeDetail.data ? (
            <>
              <div className="card-pad flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">
                    {activeDetail.data.facility_type} · #{activeDetail.data.id}
                  </p>
                  <h3 className="text-lg font-bold text-slate-900">{activeDetail.data.facility_name}</h3>
                  <p className="text-xs text-slate-500">
                    {activeDetail.data.city}, {activeDetail.data.state} · last record{" "}
                    {formatDate(activeDetail.data.last_recorded_at)} ·{" "}
                    {formatNumber(activeDetail.data.operational_records)} operational records
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link to={`/facilities/${activeDetail.data.id}`} className="btn-secondary">
                    View public page
                  </Link>
                  <button
                    type="button"
                    className="btn-ghost"
                    onClick={() => {
                      setActiveFacilityId(null);
                      setBanner(null);
                    }}
                  >
                    Clear
                  </button>
                </div>
              </div>

              <AdminRecordForm
                facilityId={activeFacilityId}
                onSaved={() => {
                  setRecordsRefresh((value) => value + 1);
                  activeDetail.refetch();
                  summary.refetch();
                  risks.refetch();
                }}
              />

              <div className="grid gap-4 xl:grid-cols-3">
                <div className="card overflow-hidden xl:col-span-2">
                  <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
                    <h3 className="text-sm font-semibold text-slate-900">Recent operational records</h3>
                    <Badge tone="slate">{activeRecords.data?.length ?? 0} shown</Badge>
                  </div>
                  {activeRecords.loading ? (
                    <Spinner label="Loading records…" />
                  ) : (
                    <div className="max-h-[360px] overflow-y-auto thin-scrollbar">
                      <table className="min-w-full divide-y divide-slate-100 text-sm">
                        <thead className="sticky top-0 bg-white">
                          <tr className="table-head">
                            <th className="px-4 py-2">Date</th>
                            <th className="px-2 py-2">Status</th>
                            <th className="px-2 py-2">Uptime</th>
                            <th className="px-2 py-2">Downtime</th>
                            <th className="px-2 py-2">Utilisation</th>
                            <th className="px-2 py-2">Source</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {(activeRecords.data ?? []).map((record, index) => (
                            <tr key={`${record.recorded_at}-${index}`}>
                              <td className="whitespace-nowrap px-4 py-2 text-xs text-slate-700">
                                {formatDate(record.recorded_at)}
                              </td>
                              <td className="px-2 py-2">
                                <Badge
                                  tone={
                                    record.operational_status === "operational"
                                      ? "green"
                                      : record.operational_status === "partial"
                                        ? "amber"
                                        : "red"
                                  }
                                >
                                  {record.operational_status}
                                </Badge>
                              </td>
                              <td className="px-2 py-2 text-xs text-slate-600">{formatDecimal(record.uptime_hours)} h</td>
                              <td className="px-2 py-2 text-xs text-slate-600">{formatDecimal(record.downtime_hours)} h</td>
                              <td className="px-2 py-2 text-xs text-slate-600">
                                {formatPercent(record.utilization_rate * 100)}
                              </td>
                              <td className="px-2 py-2 text-xs text-slate-500">{record.data_source}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="space-y-4">
                  <div className="card-pad">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                      <Wrench className="h-4 w-4 text-amber-600" aria-hidden="true" />
                      Maintenance review
                    </h3>
                    {(activeHistory.data?.maintenance_records.length ?? 0) === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">No maintenance records in the last 120 days.</p>
                    ) : (
                      <ul className="mt-2 max-h-40 space-y-2 overflow-y-auto text-xs thin-scrollbar">
                        {activeHistory.data?.maintenance_records.slice(0, 8).map((record, index) => (
                          <li key={`${record.maintenance_date}-${index}`} className="rounded-lg bg-slate-50 px-3 py-2">
                            <div className="flex items-center justify-between">
                              <span className="font-medium text-slate-800">{record.maintenance_type}</span>
                              <Badge tone={record.maintenance_status === "overdue" ? "red" : "slate"}>
                                {record.maintenance_status}
                              </Badge>
                            </div>
                            <p className="mt-0.5 text-slate-500">
                              {formatDate(record.maintenance_date)} · {formatDecimal(record.downtime_duration)} h downtime
                            </p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="card-pad">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                      <FileWarning className="h-4 w-4 text-red-500" aria-hidden="true" />
                      Complaint review
                    </h3>
                    {(activeHistory.data?.complaints.length ?? 0) === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">No complaints in the last 120 days.</p>
                    ) : (
                      <ul className="mt-2 max-h-40 space-y-2 overflow-y-auto text-xs thin-scrollbar">
                        {activeHistory.data?.complaints.slice(0, 8).map((complaint, index) => (
                          <li key={`${complaint.complaint_date}-${index}`} className="rounded-lg bg-slate-50 px-3 py-2">
                            <div className="flex items-center justify-between">
                              <span className="font-medium text-slate-800">{complaint.complaint_category}</span>
                              <Badge
                                tone={
                                  complaint.resolution_status === "resolved"
                                    ? "green"
                                    : complaint.resolution_status === "in_progress"
                                      ? "amber"
                                      : "red"
                                }
                              >
                                {complaint.resolution_status}
                              </Badge>
                            </div>
                            <p className="mt-0.5 text-slate-500">
                              {formatDate(complaint.complaint_date)} ·{" "}
                              {complaint.resolution_time === null
                                ? "no resolution time"
                                : `${formatDecimal(complaint.resolution_time)} h to resolve`}
                            </p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </div>
            </>
          ) : null}
        </div>
      ) : null}

      {tab === "quality" ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Dataset records"
              value={formatNumber(statistics.data?.total_records ?? 0)}
              hint={`${formatNumber(statistics.data?.operational_records ?? 0)} operational · ${formatNumber(statistics.data?.maintenance_records ?? 0)} maintenance`}
              icon={Database}
              tone="brand"
            />
            <StatCard
              label="Synthetic share"
              value={formatPercent((statistics.data?.synthetic_ratio ?? 0) * 100)}
              hint="Share of dataset records explicitly marked synthetic"
              icon={FileWarning}
              tone="slate"
            />
            <StatCard
              label="Average data quality"
              value={formatPercent(quality.data?.average_quality)}
              hint="Completeness · freshness · volume"
              icon={Gauge}
              tone="green"
            />
            <StatCard
              label="Coverage"
              value={`${formatNumber(statistics.data?.states ?? 0)} states`}
              hint={`${formatNumber(statistics.data?.districts ?? 0)} districts · ${formatDate(statistics.data?.coverage_start)} → ${formatDate(statistics.data?.coverage_end)}`}
              icon={BarChart3}
              tone="amber"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="card-pad">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Verification status
              </h3>
              <ul className="mt-3 space-y-2">
                {(["verified", "unverified", "rejected"] as const).map((status) => (
                  <li key={status} className="flex items-center justify-between text-sm">
                    <ProvenanceBadges origin="other" status={status} />
                    <span className="font-semibold text-slate-800">
                      {formatNumber(statistics.data?.verification_counts[status] ?? 0)}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-slate-500">
                Only {formatNumber(statistics.data?.verified_facilities ?? 0)} facilities have been verified
                by an administrator. Verification is always an explicit review action.
              </p>
            </div>

            <div className="card-pad">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Database className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Data origin
              </h3>
              <ul className="mt-3 space-y-2">
                {(
                  ["official", "admin", "citizen_report", "synthetic_demo", "other"] as const
                ).map((origin) => (
                  <li key={origin} className="flex items-center justify-between text-sm">
                    <ProvenanceBadges origin={origin} status="unverified" className="[&>*:last-child]:hidden" />
                    <span className="font-semibold text-slate-800">
                      {formatNumber(statistics.data?.data_origin_counts[origin] ?? 0)}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-slate-500">
                {formatNumber(statistics.data?.synthetic_facilities ?? 0)} facilities are labelled as synthetic
                demonstration data.
              </p>
            </div>
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Facility data quality</h3>
                <p className="text-xs text-slate-500">Lowest scores first · completeness, freshness and record volume</p>
              </div>
              <div className="flex items-center gap-2">
                <select
                  className="input w-auto py-2"
                  value={qualityFilter}
                  onChange={(event) => setQualityFilter(event.target.value)}
                  aria-label="Filter by data status"
                >
                  <option value="">All statuses</option>
                  {["Excellent", "Good", "Fair", "Poor"].map((status) => (
                    <option key={status} value={status}>
                      {status}
                    </option>
                  ))}
                </select>
                <button type="button" className="btn-secondary" onClick={quality.refetch}>
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  Refresh
                </button>
              </div>
            </div>

            {quality.loading ? (
              <Spinner label="Loading data quality…" />
            ) : quality.error ? (
              <div className="p-5">
                <ErrorState message={quality.error} onRetry={quality.refetch} />
              </div>
            ) : (
              <div className="overflow-x-auto thin-scrollbar">
                <table className="min-w-full divide-y divide-slate-100 text-sm">
                  <thead>
                    <tr className="table-head">
                      <th className="px-5 py-3">Facility</th>
                      <th className="px-3 py-3">Provenance</th>
                      <th className="px-3 py-3">Quality score</th>
                      <th className="px-3 py-3">Completeness</th>
                      <th className="px-3 py-3">Freshness</th>
                      <th className="px-3 py-3">Volume</th>
                      <th className="px-3 py-3">Last record</th>
                      <th className="px-3 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredQuality.slice(0, 100).map((item) => (
                      <tr key={item.facility_id} className="hover:bg-slate-50">
                        <td className="max-w-[260px] px-5 py-3">
                          <Link
                            to={`/facilities/${item.facility_id}`}
                            className="block truncate font-medium text-slate-900 hover:text-brand-700"
                          >
                            {item.facility_name}
                          </Link>
                          <span className="text-xs text-slate-500">
                            {item.facility_type} · {item.state}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          <ProvenanceBadges
                            origin={item.data_origin}
                            status={item.verification_status}
                          />
                        </td>
                        <td className="px-3 py-3">
                          <div className="w-28">
                            <ProgressBar
                              value={item.data_quality_score}
                              tone={item.data_quality_score >= 85 ? "green" : item.data_quality_score >= 70 ? "brand" : "amber"}
                              showValue
                              size="sm"
                            />
                          </div>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-600">{formatPercent(item.completeness)}</td>
                        <td className="px-3 py-3 text-xs text-slate-600">{formatPercent(item.freshness)}</td>
                        <td className="px-3 py-3 text-xs text-slate-600">{formatPercent(item.volume)}</td>
                        <td className="whitespace-nowrap px-3 py-3 text-xs text-slate-600">
                          {formatDate(item.last_record_date)}
                          <span className="block text-slate-400">
                            {item.days_since_last_record === null ? "—" : `${item.days_since_last_record} day(s) ago`}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          <QualityBadge status={item.data_status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {quality.data ? (
              <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
                {["Excellent", "Good", "Fair", "Poor"].map((status) => (
                  <span key={status} className="inline-flex items-center gap-1.5">
                    <QualityBadge status={status} />
                    {formatNumber(quality.data?.counts[status] ?? 0)}
                  </span>
                ))}
                <span className="ml-auto text-slate-400">
                  Snapshot {formatDateTime(summary.data?.last_updated)}
                </span>
              </div>
            ) : null}
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500">
            <Badge tone="slate">Mixed provenance</Badge>
            <p className="ml-1">{statistics.data?.disclaimer ?? quality.data?.disclaimer}</p>
          </div>
        </div>
      ) : null}
    </div>
  );
}
