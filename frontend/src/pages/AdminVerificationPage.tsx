import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  BadgeCheck,
  CheckCircle2,
  ExternalLink,
  History,
  Inbox,
  Loader2,
  ShieldCheck,
  Upload,
  XCircle,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import {
  decideFacilityVerification,
  getReviewQueue,
} from "@/services/adminService";
import { getFacility } from "@/services/facilityService";
import { extractErrorMessage } from "@/services/api";
import type { DataOrigin, VerificationStatus } from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import {
  ORIGIN_LABELS,
  ProvenanceBadges,
  VERIFICATION_LABELS,
} from "@/components/Provenance";
import { formatDateTime, formatNumber } from "@/utils/format";
import { safeExternalUrl } from "@/utils/url";

const REVIEW_ORIGINS: { value: DataOrigin; label: string }[] = [
  { value: "official", label: ORIGIN_LABELS.official },
  { value: "admin", label: ORIGIN_LABELS.admin },
  { value: "citizen_report", label: ORIGIN_LABELS.citizen_report },
  { value: "other", label: ORIGIN_LABELS.other },
];

interface Banner {
  tone: "success" | "warning";
  text: string;
}

export function AdminVerificationPage() {
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 350);
  const [verificationStatus, setVerificationStatus] = useState<VerificationStatus>("unverified");
  const [dataOrigin, setDataOrigin] = useState<DataOrigin | "">("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<"verify" | "reject" | null>(null);
  const [banner, setBanner] = useState<Banner | null>(null);

  const queue = useFetch(
    () =>
      getReviewQueue({
        page,
        page_size: 10,
        search: debouncedSearch || undefined,
        verification_status: verificationStatus,
        data_origin: dataOrigin || undefined,
        sort: "name",
      }),
    [page, debouncedSearch, verificationStatus, dataOrigin],
  );

  const detail = useFetch(() => getFacility(selectedId as number), [selectedId], {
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

  const invalidateFilters = () => {
    setPage(1);
    setSelectedId(null);
    setBanner(null);
    setNote("");
  };

  const handleDecision = async (action: "verify" | "reject") => {
    if (!detail.data || busy) return;
    const trimmedNote = note.trim();
    if (action === "reject" && !trimmedNote) {
      setBanner({
        tone: "warning",
        text: "Add a short note explaining why this facility is being rejected.",
      });
      return;
    }
    setBusy(action);
    setBanner(null);
    try {
      const response = await decideFacilityVerification(detail.data.id, action, trimmedNote);
      setBanner({
        tone: "success",
        text: `'${response.facility_name}' is now marked ${VERIFICATION_LABELS[response.verification_status].toLowerCase()} by ${response.verifier_name ?? "an administrator"}.`,
      });
      setNote("");
      queue.refetch();
      detail.refetch();
    } catch (error) {
      setBanner({ tone: "warning", text: extractErrorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const items = queue.data?.items ?? [];
  const selected = detail.data;
  const selectedSourceUrl = safeExternalUrl(selected?.source_url);
  const isSynthetic = selected?.data_origin === "synthetic_demo";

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
            <BadgeCheck className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Facility verification queue
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Review provenance, then verify or reject each facility. Every decision records the
            reviewing administrator and a timestamp.
          </p>
        </div>
        <Link to="/admin/import" className="btn-secondary">
          <Upload className="h-4 w-4" aria-hidden="true" />
          Bulk import
        </Link>
      </div>

      <InlineNotice tone="info" icon={ShieldCheck}>
        Verification confirms that an administrator reviewed a facility's source and details. It does
        not confirm live availability. Synthetic demonstration facilities are excluded from this queue
        and can never be marked verified.
      </InlineNotice>

      {banner ? <InlineNotice tone={banner.tone}>{banner.text}</InlineNotice> : null}

      <div className="card-pad">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <label htmlFor="review-search" className="label">
              Search
            </label>
            <input
              id="review-search"
              type="search"
              className="input"
              placeholder="Facility, city or district…"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                invalidateFilters();
              }}
            />
          </div>
          <div>
            <label htmlFor="review-status" className="label">
              Verification status
            </label>
            <select
              id="review-status"
              className="input"
              value={verificationStatus}
              onChange={(event) => {
                setVerificationStatus(event.target.value as VerificationStatus);
                invalidateFilters();
              }}
            >
              <option value="unverified">Unverified</option>
              <option value="verified">Verified</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
          <div>
            <label htmlFor="review-origin" className="label">
              Data origin
            </label>
            <select
              id="review-origin"
              className="input"
              value={dataOrigin}
              onChange={(event) => {
                setDataOrigin(event.target.value as DataOrigin | "");
                invalidateFilters();
              }}
            >
              <option value="">All origins</option>
              {REVIEW_ORIGINS.map((origin) => (
                <option key={origin.value} value={origin.value}>
                  {origin.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {queue.loading ? (
        <Spinner label="Loading review queue…" />
      ) : queue.error ? (
        <ErrorState message={queue.error} onRetry={queue.refetch} />
      ) : items.length === 0 ? (
        <div className="card-pad">
          <EmptyState
            title="Nothing waiting in this queue"
            description={
              verificationStatus === "unverified"
                ? "No facilities match this filter. Imported and administrator-created facilities appear here until they are reviewed."
                : "No facilities match this filter."
            }
            action={
              verificationStatus === "unverified" ? (
                <Link to="/admin/import" className="btn-primary">
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  Import facilities
                </Link>
              ) : (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    setVerificationStatus("unverified");
                    invalidateFilters();
                  }}
                >
                  Back to unverified
                </button>
              )
            }
          />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card overflow-hidden lg:col-span-2">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Queue</h3>
              <Badge tone="slate">{formatNumber(queue.data?.total ?? 0)} facilities</Badge>
            </div>
            <ul className="max-h-[620px] divide-y divide-slate-100 overflow-y-auto thin-scrollbar">
              {items.map((facility) => {
                const active = facility.id === selectedId;
                return (
                  <li key={facility.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedId(facility.id);
                        setNote("");
                        setBanner(null);
                      }}
                      className={`w-full px-4 py-3 text-left transition ${
                        active ? "bg-brand-50" : "hover:bg-slate-50"
                      }`}
                      aria-current={active ? "true" : undefined}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-slate-900">
                            {facility.facility_name}
                          </p>
                          <p className="mt-0.5 truncate text-xs text-slate-500">
                            #{facility.id} · {facility.facility_type}
                          </p>
                          <p className="truncate text-xs text-slate-500">
                            {facility.city}, {facility.district}, {facility.state}
                          </p>
                        </div>
                        {active ? (
                          <CheckCircle2 className="h-4 w-4 shrink-0 text-brand-700" aria-hidden="true" />
                        ) : null}
                      </div>
                      <ProvenanceBadges
                        origin={facility.data_origin}
                        status={facility.verification_status}
                        className="mt-2"
                      />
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
              <Spinner label="Loading facility provenance…" />
            ) : detail.error ? (
              <ErrorState message={detail.error} onRetry={detail.refetch} />
            ) : selected ? (
              <div className="space-y-4">
                <div className="card-pad">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">
                        {selected.facility_type} · #{selected.id}
                      </p>
                      <h3 className="text-lg font-bold text-slate-900">{selected.facility_name}</h3>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {selected.address || `${selected.city}, ${selected.district}, ${selected.state}`}
                      </p>
                    </div>
                    <ProvenanceBadges
                      origin={selected.data_origin}
                      status={selected.verification_status}
                    />
                  </div>

                  <dl className="mt-4 grid gap-3 sm:grid-cols-2">
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Source name
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {selected.source_name ?? "Not recorded"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Source URL
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {selectedSourceUrl ? (
                          <a
                            href={selectedSourceUrl}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 break-all font-semibold text-brand-700 hover:underline"
                          >
                            {selected.source_url}
                            <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                          </a>
                        ) : (
                          "Not recorded"
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Verified by
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {selected.verifier_name ??
                          (selected.verified_by !== null
                            ? `Administrator #${selected.verified_by}`
                            : "—")}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Verified at
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {formatDateTime(selected.verified_at)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Last review action
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {formatDateTime(selected.last_verified_at)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Coordinates
                      </dt>
                      <dd className="mt-0.5 text-sm text-slate-800">
                        {selected.latitude.toFixed(4)}, {selected.longitude.toFixed(4)}
                      </dd>
                    </div>
                  </dl>

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <Link to={`/facilities/${selected.id}`} className="btn-secondary">
                      View public record
                    </Link>
                    <Link to={`/admin?facility=${selected.id}`} className="btn-secondary">
                      Manage records
                    </Link>
                  </div>
                </div>

                <div className="card-pad">
                  <h4 className="text-sm font-semibold text-slate-900">Record a decision</h4>
                  {isSynthetic ? (
                    <div className="mt-3">
                      <InlineNotice tone="warning">
                        This is synthetic demonstration data. It cannot be verified or rejected and
                        remains permanently labelled as synthetic demo data.
                      </InlineNotice>
                    </div>
                  ) : (
                    <>
                      <label htmlFor="review-note" className="label mt-3">
                        Review note
                      </label>
                      <textarea
                        id="review-note"
                        className="input min-h-24"
                        maxLength={1000}
                        placeholder="What did you check? Note required when rejecting."
                        value={note}
                        onChange={(event) => setNote(event.target.value)}
                        disabled={busy !== null}
                      />
                      <p className="mt-1 text-xs text-slate-500">
                        A note is optional when verifying and required when rejecting.
                      </p>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={() => handleDecision("verify")}
                          disabled={busy !== null || selected.verification_status === "verified"}
                        >
                          {busy === "verify" ? (
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                          ) : (
                            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                          )}
                          Verify facility
                        </button>
                        <button
                          type="button"
                          className="btn-secondary text-red-700 hover:bg-red-50"
                          onClick={() => handleDecision("reject")}
                          disabled={busy !== null || selected.verification_status === "rejected"}
                        >
                          {busy === "reject" ? (
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                          ) : (
                            <XCircle className="h-4 w-4" aria-hidden="true" />
                          )}
                          Reject facility
                        </button>
                      </div>
                    </>
                  )}
                </div>

                <div className="card-pad">
                  <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
                    Verification history
                  </h4>
                  {selected.verification_history.length === 0 ? (
                    <div className="mt-3 flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-3 text-xs text-slate-500">
                      <Inbox className="h-4 w-4" aria-hidden="true" />
                      No verification decisions recorded yet.
                    </div>
                  ) : (
                    <ul className="mt-3 space-y-2">
                      {selected.verification_history.map((event) => (
                        <li
                          key={event.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2.5"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Badge tone={event.action === "verified" ? "green" : "red"}>
                              {event.action}
                            </Badge>
                            <span className="text-[11px] text-slate-500">
                              {formatDateTime(event.created_at)}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-600">
                            {event.admin_name ?? `Administrator #${event.admin_id}`} · previous status{" "}
                            {event.previous_status}
                          </p>
                          {event.note ? (
                            <p className="mt-1 text-xs text-slate-700">“{event.note}”</p>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ) : (
              <div className="card-pad">
                <EmptyState
                  title="Select a facility"
                  description="Choose a facility from the queue to review its provenance and record a decision."
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
