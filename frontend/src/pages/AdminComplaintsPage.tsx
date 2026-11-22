import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ClipboardList,
  History,
  Loader2,
  Mail,
  MapPin,
  Paperclip,
  RefreshCw,
  Save,
  Search,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import {
  getAdminComplaint,
  getAdminComplaintMeta,
  listAdminComplaints,
  updateAdminComplaint,
} from "@/services/complaintService";
import { extractErrorMessage } from "@/services/api";
import type {
  ComplaintPriority,
  ComplaintStatus,
  ComplaintUpdatePayload,
} from "@/types/api";
import { Badge } from "@/components/Badge";
import { ComplaintPriorityBadge, ComplaintStatusBadge } from "@/components/ComplaintStatusBadge";
import { ComplaintTimeline } from "@/components/ComplaintTimeline";
import { AttachmentGallery } from "@/components/AttachmentGallery";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import {
  COMPLAINT_CATEGORY_LABELS,
  COMPLAINT_PRIORITY_LABELS,
  COMPLAINT_STATUS_LABELS,
  categoryLabel,
  statusLabel,
} from "@/utils/complaints";
import { formatDateTime, formatNumber } from "@/utils/format";

const STATUS_OPTIONS = Object.keys(COMPLAINT_STATUS_LABELS) as ComplaintStatus[];
const PRIORITY_OPTIONS = Object.keys(COMPLAINT_PRIORITY_LABELS) as ComplaintPriority[];

interface Banner {
  tone: "success" | "warning";
  text: string;
}

export function AdminComplaintsPage() {
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 350);
  const [status, setStatus] = useState<ComplaintStatus | "">("");
  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const [targetStatus, setTargetStatus] = useState<ComplaintStatus | "">("");
  const [selectedPriority, setSelectedPriority] = useState<ComplaintPriority | "">("");
  const [assignee, setAssignee] = useState("");
  const [decisionReason, setDecisionReason] = useState("");
  const [resolutionDetails, setResolutionDetails] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<Banner | null>(null);

  const meta = useFetch(() => getAdminComplaintMeta(), []);
  const queue = useFetch(
    () =>
      listAdminComplaints({
        page,
        page_size: 20,
        status: status || undefined,
        category: category || undefined,
        priority: priority || undefined,
        search: debouncedSearch || undefined,
      }),
    [page, debouncedSearch, status, category, priority],
  );
  const detail = useFetch(() => getAdminComplaint(selectedId as number), [selectedId], {
    enabled: selectedId !== null,
  });

  useEffect(() => {
    const items = queue.data?.items ?? [];
    if (items.length === 0) {
      setSelectedId(null);
      return;
    }
    if (selectedId === null || !items.some((item) => item.id === selectedId)) {
      setSelectedId(items[0].id);
    }
  }, [queue.data, selectedId]);

  useEffect(() => {
    const current = detail.data;
    if (!current) return;
    setTargetStatus("");
    setSelectedPriority(current.priority ?? "");
    setAssignee(current.assigned_admin_id ? String(current.assigned_admin_id) : "");
    setDecisionReason(current.decision_reason ?? "");
    setResolutionDetails(current.resolution_details ?? "");
    setNote("");
    // Reset the form only when the server-side workflow state changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    detail.data?.id,
    detail.data?.status,
    detail.data?.priority,
    detail.data?.assigned_admin_id,
  ]);

  const invalidateFilters = () => {
    setPage(1);
    setSelectedId(null);
    setBanner(null);
  };

  const clearFilters = () => {
    setSearch("");
    setStatus("");
    setCategory("");
    setPriority("");
    setPage(1);
    setSelectedId(null);
    setBanner(null);
  };

  const handleSelect = (complaintId: number) => {
    setSelectedId(complaintId);
    setBanner(null);
  };

  const handleUpdate = async () => {
    const current = detail.data;
    if (!current || busy) return;

    const payload: ComplaintUpdatePayload = {};
    if (targetStatus && targetStatus !== current.status) payload.status = targetStatus;
    if (selectedPriority && selectedPriority !== current.priority) {
      payload.priority = selectedPriority;
    }
    if (assignee && Number(assignee) !== current.assigned_admin_id) {
      payload.assigned_admin_id = Number(assignee);
    }
    if (decisionReason.trim()) payload.decision_reason = decisionReason.trim();
    if (resolutionDetails.trim()) payload.resolution_details = resolutionDetails.trim();
    if (note.trim()) payload.note = note.trim();

    if (payload.status === "rejected" && !payload.decision_reason && !current.decision_reason) {
      setBanner({
        tone: "warning",
        text: "A decision reason is required when rejecting a complaint.",
      });
      return;
    }
    if (
      payload.status === "resolved" &&
      !payload.resolution_details &&
      !current.resolution_details
    ) {
      setBanner({
        tone: "warning",
        text: "Add resolution details before marking this complaint resolved.",
      });
      return;
    }
    if (
      payload.status === "assigned" &&
      !payload.assigned_admin_id &&
      !current.assigned_admin_id
    ) {
      setBanner({
        tone: "warning",
        text: "Assign a responsible administrator before moving this complaint to assigned.",
      });
      return;
    }
    if (Object.keys(payload).length === 0) {
      setBanner({ tone: "warning", text: "Change at least one workflow field before saving." });
      return;
    }

    setBusy(true);
    try {
      const response = await updateAdminComplaint(current.id, payload);
      setBanner({
        tone: "success",
        text: `${response.reference_id} updated — now ${statusLabel(response.status).toLowerCase()}.`,
      });
      detail.refetch();
      queue.refetch();
      meta.refetch();
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
      detail.refetch();
    } finally {
      setBusy(false);
    }
  };

  const items = queue.data?.items ?? [];
  const selected = detail.data;
  const counts = meta.data?.counts ?? {};
  const administrators = meta.data?.administrators ?? [];
  const isTerminal =
    selected?.status === "rejected" || selected?.status === "closed";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <Link
            to="/admin"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to administrator console
          </Link>
          <h2 className="mt-2 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <ClipboardList className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Citizen complaint desk
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Review citizen reports, set priority and ownership, record decisions and track every
            status change.
          </p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => {
            queue.refetch();
            detail.refetch();
            meta.refetch();
          }}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh
        </button>
      </div>

      <InlineNotice tone="info" icon={ShieldCheck}>
        Workflow changes are applied transactionally and appended to the complaint's history. Only
        the allowed next statuses are offered, and rejected or closed complaints become read-only.
      </InlineNotice>

      {banner ? <InlineNotice tone={banner.tone}>{banner.text}</InlineNotice> : null}

      <div className="card-pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Queue by status</h3>
          <span className="text-xs text-slate-500">
            {formatNumber(meta.data?.total ?? 0)} total reports
          </span>
        </div>
        {meta.error ? (
          <p className="mt-2 text-xs text-amber-700">{meta.error}</p>
        ) : null}
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setStatus("");
              invalidateFilters();
            }}
            className={`rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset transition ${
              status === ""
                ? "bg-brand-700 text-white ring-brand-700"
                : "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50"
            }`}
          >
            All · {formatNumber(meta.data?.total ?? 0)}
          </button>
          {STATUS_OPTIONS.map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => {
                setStatus(value);
                invalidateFilters();
              }}
              className={`rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset transition ${
                status === value
                  ? "bg-brand-700 text-white ring-brand-700"
                  : "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50"
              }`}
            >
              {COMPLAINT_STATUS_LABELS[value]} · {formatNumber(counts[value] ?? 0)}
            </button>
          ))}
        </div>
      </div>

      <div className="card-pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Filters</h3>
          <button
            type="button"
            className="btn-ghost text-xs font-semibold text-brand-700"
            onClick={clearFilters}
          >
            Clear filters
          </button>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <label htmlFor="admin-complaint-search" className="label">
              Search
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="admin-complaint-search"
                type="search"
                className="input pl-9"
                placeholder="Reference, description, facility or citizen…"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  invalidateFilters();
                }}
              />
            </div>
          </div>
          <div>
            <label htmlFor="admin-complaint-status" className="label">
              Status
            </label>
            <select
              id="admin-complaint-status"
              className="input"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as ComplaintStatus | "");
                invalidateFilters();
              }}
            >
              <option value="">All statuses</option>
              {STATUS_OPTIONS.map((value) => (
                <option key={value} value={value}>
                  {COMPLAINT_STATUS_LABELS[value]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="admin-complaint-category" className="label">
              Category
            </label>
            <select
              id="admin-complaint-category"
              className="input"
              value={category}
              onChange={(event) => {
                setCategory(event.target.value);
                invalidateFilters();
              }}
            >
              <option value="">All categories</option>
              {(Object.keys(COMPLAINT_CATEGORY_LABELS) as (keyof typeof COMPLAINT_CATEGORY_LABELS)[]).map(
                (value) => (
                  <option key={value} value={value}>
                    {COMPLAINT_CATEGORY_LABELS[value]}
                  </option>
                ),
              )}
            </select>
          </div>
          <div>
            <label htmlFor="admin-complaint-priority" className="label">
              Priority
            </label>
            <select
              id="admin-complaint-priority"
              className="input"
              value={priority}
              onChange={(event) => {
                setPriority(event.target.value);
                invalidateFilters();
              }}
            >
              <option value="">All priorities</option>
              {PRIORITY_OPTIONS.map((value) => (
                <option key={value} value={value}>
                  {COMPLAINT_PRIORITY_LABELS[value]}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {queue.loading ? (
        <Spinner label="Loading complaint queue…" />
      ) : queue.error ? (
        <ErrorState message={queue.error} onRetry={queue.refetch} />
      ) : items.length === 0 ? (
        <div className="card-pad">
          <EmptyState
            title="No complaints match this view"
            description="Citizen reports submitted from the citizen portal appear here. Adjust the filters or clear them to see everything."
            action={
              <button type="button" className="btn-secondary" onClick={clearFilters}>
                Clear filters
              </button>
            }
          />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card overflow-hidden lg:col-span-2">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Complaint queue</h3>
              <Badge tone="slate">{formatNumber(queue.data?.total ?? 0)} reports</Badge>
            </div>
            <ul className="max-h-[720px] divide-y divide-slate-100 overflow-y-auto thin-scrollbar">
              {items.map((complaint) => {
                const active = complaint.id === selectedId;
                return (
                  <li key={complaint.id}>
                    <button
                      type="button"
                      onClick={() => handleSelect(complaint.id)}
                      className={`w-full px-4 py-3 text-left transition ${
                        active ? "bg-brand-50" : "hover:bg-slate-50"
                      }`}
                      aria-current={active ? "true" : undefined}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <code className="rounded bg-white px-1.5 py-0.5 text-[11px] font-bold tracking-wide text-slate-700 ring-1 ring-inset ring-slate-200">
                          {complaint.reference_id}
                        </code>
                        <ComplaintStatusBadge status={complaint.status} />
                      </div>
                      <p className="mt-1.5 truncate text-sm font-semibold text-slate-900">
                        {categoryLabel(complaint.category)}
                      </p>
                      <p className="truncate text-xs text-slate-500">{complaint.facility_name}</p>
                      <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                        <span className="truncate text-xs text-slate-500">
                          {complaint.citizen_name} · {formatDateTime(complaint.last_status_at)}
                        </span>
                        {complaint.priority ? (
                          <ComplaintPriorityBadge priority={complaint.priority} />
                        ) : null}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
            <div className="border-t border-slate-100 px-4 py-3">
              <Pagination
                page={queue.data?.page ?? 1}
                pages={queue.data?.pages ?? 1}
                total={queue.data?.total}
                onPageChange={(next) => {
                  setPage(next);
                  setSelectedId(null);
                  setBanner(null);
                }}
              />
            </div>
          </div>

          <div className="lg:col-span-3">
            {detail.loading ? (
              <Spinner label="Loading complaint…" />
            ) : detail.error ? (
              <ErrorState message={detail.error} onRetry={detail.refetch} />
            ) : selected ? (
              <div className="space-y-4">
                <div className="card-pad">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">
                        Complaint reference
                      </p>
                      <h3 className="mt-1 flex flex-wrap items-center gap-2 text-lg font-bold text-slate-900">
                        <code className="rounded bg-slate-100 px-2 py-0.5 tracking-wide">
                          {selected.reference_id}
                        </code>
                        <ComplaintStatusBadge status={selected.status} />
                        <ComplaintPriorityBadge priority={selected.priority} />
                      </h3>
                      <p className="mt-1 text-sm text-slate-600">
                        {categoryLabel(selected.category)} · submitted{" "}
                        {formatDateTime(selected.created_at)}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 px-3 py-2 text-right">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Last status update
                      </p>
                      <p className="mt-0.5 text-sm font-semibold text-slate-800">
                        {formatDateTime(selected.last_status_at)}
                      </p>
                    </div>
                  </div>

                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2.5">
                      <p className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        <UserRound className="h-3 w-3" aria-hidden="true" />
                        Reported by
                      </p>
                      <p className="mt-1 truncate text-sm font-semibold text-slate-900">
                        {selected.citizen_name}{" "}
                        <span className="font-normal text-slate-500">#{selected.citizen_id}</span>
                      </p>
                      <p className="mt-0.5 flex items-center gap-1 truncate text-xs text-slate-500">
                        <Mail className="h-3 w-3 shrink-0" aria-hidden="true" />
                        {selected.citizen_email}
                      </p>
                    </div>
                    <div className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2.5">
                      <p className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        <MapPin className="h-3 w-3" aria-hidden="true" />
                        Facility
                      </p>
                      <Link
                        to={`/facilities/${selected.facility.id}`}
                        className="mt-1 block truncate text-sm font-semibold text-brand-700 hover:underline"
                      >
                        {selected.facility.facility_name}
                      </Link>
                      <p className="mt-0.5 truncate text-xs text-slate-500">
                        {selected.facility.facility_type} · {selected.facility.city},{" "}
                        {selected.facility.state}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="card-pad space-y-4">
                  <div>
                    <h4 className="text-sm font-semibold text-slate-900">Issue description</h4>
                    <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                      {selected.description}
                    </p>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-xl bg-slate-50 px-3 py-2.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Location details
                      </p>
                      <p className="mt-0.5 text-sm text-slate-800">
                        {selected.location_details || "Not provided"}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 px-3 py-2.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Responsible administrator
                      </p>
                      <p className="mt-0.5 text-sm text-slate-800">
                        {selected.assigned_admin_name ?? "Not assigned"}
                      </p>
                    </div>
                  </div>
                  <div>
                    <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                      <Paperclip className="h-4 w-4 text-slate-500" aria-hidden="true" />
                      Attachments
                    </h4>
                    <div className="mt-2">
                      <AttachmentGallery
                        complaintId={selected.id}
                        attachments={selected.attachments}
                        scope="admin"
                      />
                    </div>
                  </div>
                  {selected.decision_reason || selected.resolution_details ? (
                    <div className="space-y-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-3">
                      {selected.decision_reason ? (
                        <div>
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            Decision reason
                          </p>
                          <p className="mt-0.5 text-sm text-slate-800">
                            {selected.decision_reason}
                          </p>
                        </div>
                      ) : null}
                      {selected.resolution_details ? (
                        <div>
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            Resolution details
                          </p>
                          <p className="mt-0.5 whitespace-pre-line text-sm text-slate-800">
                            {selected.resolution_details}
                          </p>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>

                <div className="card-pad">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-sm font-semibold text-slate-900">Workflow</h4>
                    <Badge tone="slate">Current: {statusLabel(selected.status)}</Badge>
                  </div>
                  {isTerminal ? (
                    <div className="mt-3">
                      <InlineNotice tone="warning">
                        This complaint is {statusLabel(selected.status).toLowerCase()} and is
                        read-only. No further workflow changes can be recorded.
                      </InlineNotice>
                    </div>
                  ) : (
                    <div className="mt-3 space-y-4">
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <label htmlFor="workflow-status" className="label">
                            Move to status
                          </label>
                          <select
                            id="workflow-status"
                            className="input"
                            value={targetStatus}
                            onChange={(event) =>
                              setTargetStatus(event.target.value as ComplaintStatus | "")
                            }
                          >
                            <option value="">Keep current status</option>
                            {selected.available_transitions.map((value) => (
                              <option key={value} value={value}>
                                {COMPLAINT_STATUS_LABELS[value]}
                              </option>
                            ))}
                          </select>
                          <p className="mt-1 text-[11px] text-slate-500">
                            Only allowed next statuses are listed.
                          </p>
                        </div>
                        <div>
                          <label htmlFor="workflow-priority" className="label">
                            Priority
                          </label>
                          <select
                            id="workflow-priority"
                            className="input"
                            value={selectedPriority}
                            onChange={(event) =>
                              setSelectedPriority(event.target.value as ComplaintPriority | "")
                            }
                          >
                            <option value="">No change</option>
                            {PRIORITY_OPTIONS.map((value) => (
                              <option key={value} value={value}>
                                {COMPLAINT_PRIORITY_LABELS[value]}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="sm:col-span-2">
                          <label htmlFor="workflow-assignee" className="label">
                            Responsible administrator
                          </label>
                          <select
                            id="workflow-assignee"
                            className="input"
                            value={assignee}
                            onChange={(event) => setAssignee(event.target.value)}
                          >
                            <option value="">No change</option>
                            {administrators.map((admin) => (
                              <option key={admin.id} value={admin.id}>
                                {admin.name} ({admin.email})
                              </option>
                            ))}
                          </select>
                          <p className="mt-1 text-[11px] text-slate-500">
                            Required before a complaint can move to assigned.
                          </p>
                        </div>
                      </div>

                      <div>
                        <label htmlFor="workflow-reason" className="label">
                          Decision reason{" "}
                          <span className="font-normal text-slate-400">(required to reject)</span>
                        </label>
                        <textarea
                          id="workflow-reason"
                          className="input min-h-20"
                          maxLength={1000}
                          value={decisionReason}
                          onChange={(event) => setDecisionReason(event.target.value)}
                          placeholder="Why is this report being approved or rejected?"
                          disabled={busy}
                        />
                      </div>

                      <div>
                        <label htmlFor="workflow-resolution" className="label">
                          Resolution details{" "}
                          <span className="font-normal text-slate-400">(required to resolve)</span>
                        </label>
                        <textarea
                          id="workflow-resolution"
                          className="input min-h-24"
                          maxLength={4000}
                          value={resolutionDetails}
                          onChange={(event) => setResolutionDetails(event.target.value)}
                          placeholder="What was done, when, and by whom? This is shown to the citizen."
                          disabled={busy}
                        />
                      </div>

                      <div>
                        <label htmlFor="workflow-note" className="label">
                          History note{" "}
                          <span className="font-normal text-slate-400">(optional)</span>
                        </label>
                        <input
                          id="workflow-note"
                          type="text"
                          className="input"
                          maxLength={1000}
                          value={note}
                          onChange={(event) => setNote(event.target.value)}
                          placeholder="Short note appended to this status change"
                          disabled={busy}
                        />
                        <p className="mt-1 text-[11px] text-slate-500">
                          Notes are visible to the reporting citizen in the status timeline.
                        </p>
                      </div>

                      <div className="flex justify-end">
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={handleUpdate}
                          disabled={busy}
                        >
                          {busy ? (
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                          ) : (
                            <Save className="h-4 w-4" aria-hidden="true" />
                          )}
                          Save workflow update
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                <div className="card-pad">
                  <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
                    Status history
                  </h4>
                  <p className="mt-1 text-xs text-slate-500">
                    Append-only record of every administrator action.
                  </p>
                  <div className="mt-4">
                    <ComplaintTimeline events={selected.status_history} />
                  </div>
                </div>
              </div>
            ) : (
              <div className="card-pad">
                <EmptyState
                  title="Select a complaint"
                  description="Choose a report from the queue to review details, attachments and workflow history."
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
