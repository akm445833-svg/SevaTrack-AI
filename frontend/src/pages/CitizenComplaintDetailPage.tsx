import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  CalendarClock,
  MapPin,
  MessageSquare,
  Paperclip,
  ShieldAlert,
  UserRound,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { getMyComplaint } from "@/services/complaintService";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { ComplaintPriorityBadge, ComplaintStatusBadge } from "@/components/ComplaintStatusBadge";
import { ComplaintTimeline } from "@/components/ComplaintTimeline";
import { AttachmentGallery } from "@/components/AttachmentGallery";
import { categoryLabel, priorityLabel, statusLabel } from "@/utils/complaints";
import { formatDateTime } from "@/utils/format";

export function CitizenComplaintDetailPage() {
  const { complaintId } = useParams<{ complaintId: string }>();
  const id = Number(complaintId);

  const complaint = useFetch(() => getMyComplaint(id), [id], {
    enabled: Number.isFinite(id) && id > 0,
  });

  if (!Number.isFinite(id) || id <= 0) {
    return (
      <div className="container-page py-12">
        <ErrorState
          title="Invalid report"
          message="The complaint identifier in the URL is not valid."
        />
      </div>
    );
  }

  if (complaint.loading) return <Spinner label="Loading your report…" />;
  if (complaint.error) {
    return (
      <div className="space-y-4">
        <Link
          to="/complaints"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          My reports
        </Link>
        <ErrorState message={complaint.error} onRetry={complaint.refetch} />
      </div>
    );
  }
  if (!complaint.data) return null;

  const data = complaint.data;
  const hasAdminResponse = Boolean(
    data.admin_response || data.decision_reason || data.resolution_details,
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/complaints"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          My reports
        </Link>
        <Link to="/complaints/new" className="btn-secondary">
          Report another issue
        </Link>
      </div>

      <div className="card-pad">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">
              Complaint reference
            </p>
            <h1 className="mt-1 flex flex-wrap items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
              <code className="rounded-lg bg-slate-100 px-2.5 py-1 text-xl tracking-wide">
                {data.reference_id}
              </code>
              <ComplaintStatusBadge status={data.status} />
              <ComplaintPriorityBadge priority={data.priority} />
            </h1>
            <p className="mt-2 text-sm text-slate-600">
              {categoryLabel(data.category)} · submitted {formatDateTime(data.created_at)}
            </p>
          </div>
          <div className="rounded-xl bg-slate-50 px-3.5 py-2.5 text-right">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Last status change
            </p>
            <p className="mt-0.5 text-sm font-semibold text-slate-800">
              {formatDateTime(data.last_status_at)}
            </p>
          </div>
        </div>
      </div>

      <InlineNotice tone="info" icon={ShieldAlert}>
        Only SevaTrack administrators can review, assign or resolve this report. You will see every
        decision, note and response in the timeline below as it happens.
      </InlineNotice>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <div className="card-pad">
            <h2 className="text-base font-semibold text-slate-900">Issue description</h2>
            <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-700">
              {data.description}
            </p>
            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-slate-50 px-3 py-2.5">
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Category
                </dt>
                <dd className="mt-0.5 text-sm font-medium text-slate-800">
                  {categoryLabel(data.category)}
                </dd>
              </div>
              <div className="rounded-xl bg-slate-50 px-3 py-2.5">
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Location details
                </dt>
                <dd className="mt-0.5 text-sm font-medium text-slate-800">
                  {data.location_details || "Not provided"}
                </dd>
              </div>
            </dl>
          </div>

          {hasAdminResponse ? (
            <div className="card-pad">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <MessageSquare className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Administrator response
              </h2>
              {data.admin_response ? (
                <p className="mt-3 whitespace-pre-line rounded-xl bg-brand-50 px-4 py-3 text-sm leading-relaxed text-brand-900">
                  {data.admin_response}
                </p>
              ) : null}
              <dl className="mt-3 space-y-3">
                {data.decision_reason ? (
                  <div>
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      Decision reason
                    </dt>
                    <dd className="mt-0.5 text-sm text-slate-800">{data.decision_reason}</dd>
                  </div>
                ) : null}
                {data.resolution_details ? (
                  <div>
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      Resolution details
                    </dt>
                    <dd className="mt-0.5 whitespace-pre-line text-sm text-slate-800">
                      {data.resolution_details}
                    </dd>
                  </div>
                ) : null}
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
                  {data.assigned_admin_name
                    ? `Responsible administrator: ${data.assigned_admin_name}`
                    : "No administrator is currently assigned."}
                </div>
              </dl>
            </div>
          ) : null}

          <div className="card-pad">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Paperclip className="h-4 w-4 text-slate-500" aria-hidden="true" />
              Photos
            </h2>
            <div className="mt-3">
              <AttachmentGallery
                complaintId={data.id}
                attachments={data.attachments}
                scope="citizen"
              />
            </div>
          </div>

          <div className="card-pad">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <CalendarClock className="h-4 w-4 text-slate-500" aria-hidden="true" />
              Status timeline
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Every administrator action is recorded below, newest last.
            </p>
            <div className="mt-4">
              <ComplaintTimeline events={data.status_history} />
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="card-pad">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Building2 className="h-4 w-4 text-brand-600" aria-hidden="true" />
              Facility
            </h2>
            <p className="mt-3 text-sm font-semibold text-slate-900">
              {data.facility.facility_name}
            </p>
            <p className="mt-0.5 flex items-start gap-1.5 text-xs text-slate-500">
              <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {data.facility.facility_type} · {data.facility.city}, {data.facility.district},{" "}
              {data.facility.state}
            </p>
            <Link
              to={`/facilities/${data.facility.id}`}
              className="btn-secondary mt-3 w-full justify-center"
            >
              View facility record
            </Link>
          </div>

          <div className="card-pad">
            <h2 className="text-base font-semibold text-slate-900">Report details</h2>
            <dl className="mt-3 space-y-3 text-sm">
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Reference</dt>
                <dd className="font-semibold text-slate-800">{data.reference_id}</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Status</dt>
                <dd className="font-semibold text-slate-800">{statusLabel(data.status)}</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Priority</dt>
                <dd className="font-semibold text-slate-800">{priorityLabel(data.priority)}</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Submitted</dt>
                <dd className="text-right font-semibold text-slate-800">
                  {formatDateTime(data.created_at)}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Last updated</dt>
                <dd className="text-right font-semibold text-slate-800">
                  {formatDateTime(data.updated_at)}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Assigned to</dt>
                <dd className="text-right font-semibold text-slate-800">
                  {data.assigned_admin_name ?? "Not assigned"}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-slate-500">Reported by</dt>
                <dd className="text-right font-semibold text-slate-800">
                  {data.citizen_name}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  );
}
