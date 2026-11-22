import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CalendarClock,
  ClipboardList,
  MessageSquare,
  Paperclip,
  Plus,
  RefreshCw,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { listMyComplaints } from "@/services/complaintService";
import type { ComplaintStatus } from "@/types/api";
import { ComplaintPriorityBadge, ComplaintStatusBadge } from "@/components/ComplaintStatusBadge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import {
  COMPLAINT_STATUS_LABELS,
  categoryLabel,
  statusLabel,
} from "@/utils/complaints";
import { formatDateTime, formatNumber } from "@/utils/format";

const STATUS_OPTIONS = Object.keys(COMPLAINT_STATUS_LABELS) as ComplaintStatus[];

export function CitizenComplaintsPage() {
  const [status, setStatus] = useState<ComplaintStatus | "">("");
  const [sort, setSort] = useState<"updated" | "created">("updated");
  const [page, setPage] = useState(1);

  const complaints = useFetch(
    () =>
      listMyComplaints({
        page,
        page_size: 10,
        status: status || undefined,
        sort,
      }),
    [page, status, sort],
  );

  const items = complaints.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <ClipboardList className="h-6 w-6 text-brand-700" aria-hidden="true" />
            My reports
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Track the facility issues you reported, including administrator responses and every
            status change.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" className="btn-secondary" onClick={() => complaints.refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </button>
          <Link to="/complaints/new" className="btn-primary">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Report an issue
          </Link>
        </div>
      </div>

      <InlineNotice tone="info">
        Status changes are controlled by SevaTrack administrators. You can follow progress here and
        in each report's timeline; you cannot change a report's status yourself.
      </InlineNotice>

      <div className="card-pad">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label htmlFor="my-status" className="label">
              Filter by status
            </label>
            <select
              id="my-status"
              className="input"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as ComplaintStatus | "");
                setPage(1);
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
            <label htmlFor="my-sort" className="label">
              Sort by
            </label>
            <select
              id="my-sort"
              className="input"
              value={sort}
              onChange={(event) => {
                setSort(event.target.value as "updated" | "created");
                setPage(1);
              }}
            >
              <option value="updated">Last status update</option>
              <option value="created">Date submitted</option>
            </select>
          </div>
        </div>
      </div>

      {complaints.loading ? (
        <Spinner label="Loading your reports…" />
      ) : complaints.error ? (
        <ErrorState message={complaints.error} onRetry={complaints.refetch} />
      ) : items.length === 0 ? (
        <div className="card-pad">
          <EmptyState
            title={status ? "No reports with this status" : "You have not reported an issue yet"}
            description={
              status
                ? "Try a different status filter, or view all of your reports."
                : "If a facility is unavailable, damaged or unsafe, submit a report with details and optional photos."
            }
            action={
              status ? (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    setStatus("");
                    setPage(1);
                  }}
                >
                  Clear status filter
                </button>
              ) : (
                <Link to="/complaints/new" className="btn-primary">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Report an issue
                </Link>
              )
            }
          />
        </div>
      ) : (
        <>
          <ul className="space-y-3">
            {items.map((complaint) => (
              <li key={complaint.id}>
                <Link
                  to={`/complaints/${complaint.id}`}
                  className="card block p-4 transition hover:border-brand-200 hover:shadow-sm sm:p-5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-2">
                        <code className="rounded bg-slate-100 px-2 py-0.5 text-xs font-bold tracking-wide text-slate-800">
                          {complaint.reference_id}
                        </code>
                        <ComplaintStatusBadge status={complaint.status} />
                        <ComplaintPriorityBadge priority={complaint.priority} />
                      </p>
                      <h3 className="mt-1.5 truncate text-base font-semibold text-slate-900">
                        {categoryLabel(complaint.category)} · {complaint.facility_name}
                      </h3>
                    </div>
                    <ArrowRight
                      className="h-4 w-4 shrink-0 text-slate-400"
                      aria-hidden="true"
                    />
                  </div>

                  {complaint.admin_response ? (
                    <p className="mt-3 flex items-start gap-2 rounded-xl bg-brand-50 px-3 py-2 text-sm text-brand-900">
                      <MessageSquare className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                      <span className="line-clamp-2">{complaint.admin_response}</span>
                    </p>
                  ) : null}

                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                      Submitted {formatDateTime(complaint.created_at)}
                    </span>
                    <span>
                      Last update {formatDateTime(complaint.last_status_at)}
                    </span>
                    {complaint.attachment_count > 0 ? (
                      <span className="inline-flex items-center gap-1">
                        <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
                        {formatNumber(complaint.attachment_count)}{" "}
                        {complaint.attachment_count === 1 ? "photo" : "photos"}
                      </span>
                    ) : null}
                    {complaint.assigned_admin_name ? (
                      <span>Handled by {complaint.assigned_admin_name}</span>
                    ) : null}
                  </div>
                </Link>
              </li>
            ))}
          </ul>

          <div className="card-pad">
            <Pagination
              page={complaints.data?.page ?? 1}
              pages={complaints.data?.pages ?? 1}
              total={complaints.data?.total}
              onPageChange={setPage}
            />
          </div>
        </>
      )}

      {status ? (
        <p className="text-xs text-slate-500">
          Filtered to {statusLabel(status).toLowerCase()} reports.
        </p>
      ) : null}
    </div>
  );
}
