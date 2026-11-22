import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  Camera,
  CheckCircle2,
  ImagePlus,
  Loader2,
  MapPin,
  Search,
  Send,
  ShieldAlert,
  X,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import { getComplaintMeta, submitComplaint } from "@/services/complaintService";
import { getFacility, listFacilities } from "@/services/facilityService";
import { extractErrorMessage } from "@/services/api";
import type { CitizenComplaintDetail, ComplaintCategory } from "@/types/api";
import { ComplaintStatusBadge } from "@/components/ComplaintStatusBadge";
import { ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { COMPLAINT_CATEGORY_LABELS, categoryLabel, formatBytes } from "@/utils/complaints";
import { formatDateTime } from "@/utils/format";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MIN_DESCRIPTION = 10;
const MAX_DESCRIPTION = 2000;
const MAX_LOCATION = 300;

export function ComplaintSubmitPage() {
  const [params] = useSearchParams();
  const initialFacility = Number(params.get("facility"));
  const [facilityId, setFacilityId] = useState<number | null>(
    Number.isFinite(initialFacility) && initialFacility > 0 ? initialFacility : null,
  );
  const [pickerOpen, setPickerOpen] = useState(facilityId === null);
  const [pickerSearch, setPickerSearch] = useState("");
  const debouncedPickerSearch = useDebounce(pickerSearch, 300);

  const [category, setCategory] = useState<ComplaintCategory | "">("");
  const [description, setDescription] = useState("");
  const [locationDetails, setLocationDetails] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CitizenComplaintDetail | null>(null);

  const meta = useFetch(() => getComplaintMeta(), []);
  const facilityOptions = useFetch(
    () =>
      listFacilities({
        search: debouncedPickerSearch || undefined,
        page_size: 8,
        sort: "name",
      }),
    [debouncedPickerSearch],
    { enabled: pickerOpen && created === null },
  );
  const selectedFacility = useFetch(() => getFacility(facilityId as number), [facilityId], {
    enabled: facilityId !== null,
  });

  const categories =
    meta.data?.categories ?? (Object.keys(COMPLAINT_CATEGORY_LABELS) as ComplaintCategory[]);
  const maxAttachments = meta.data?.max_attachments ?? 3;
  const maxBytes = meta.data?.max_attachment_bytes ?? 5 * 1024 * 1024;

  const clearFacility = () => {
    setFacilityId(null);
    setPickerOpen(true);
    setPickerSearch("");
  };

  const handleFiles = (incoming: FileList | null) => {
    if (!incoming) return;
    let message: string | null = null;
    const additions: File[] = [];
    for (const file of Array.from(incoming)) {
      if (!ACCEPTED_TYPES.includes(file.type)) {
        message ??= `'${file.name}' is not a JPEG, PNG or WebP image.`;
        continue;
      }
      if (file.size > maxBytes) {
        message ??= `'${file.name}' is larger than ${formatBytes(maxBytes)}.`;
        continue;
      }
      if (
        files.some(
          (existing) =>
            existing.name === file.name &&
            existing.size === file.size &&
            existing.lastModified === file.lastModified,
        )
      ) {
        continue;
      }
      additions.push(file);
    }
    if (files.length + additions.length > maxAttachments) {
      message ??= `Attach up to ${maxAttachments} photos per report.`;
    }
    setFiles([...files, ...additions].slice(0, maxAttachments));
    setFileError(message);
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (facilityId === null) {
      setError("Select the facility you are reporting on.");
      setPickerOpen(true);
      return;
    }
    if (!category) {
      setError("Choose the category that best matches the issue.");
      return;
    }
    const trimmedDescription = description.trim();
    if (trimmedDescription.length < MIN_DESCRIPTION) {
      setError(`Describe the issue in at least ${MIN_DESCRIPTION} characters.`);
      return;
    }
    if (locationDetails.trim().length > MAX_LOCATION) {
      setError(`Location details must be ${MAX_LOCATION} characters or fewer.`);
      return;
    }
    setSubmitting(true);
    try {
      const response = await submitComplaint(
        {
          facility_id: facilityId,
          category,
          description: trimmedDescription,
          location_details: locationDetails.trim() || undefined,
        },
        files,
      );
      setCreated(response);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (submitError) {
      setError(extractErrorMessage(submitError));
    } finally {
      setSubmitting(false);
    }
  };

  const startAnother = () => {
    setCreated(null);
    setCategory("");
    setDescription("");
    setLocationDetails("");
    setFiles([]);
    setFileError(null);
    setError(null);
    setPickerOpen(true);
  };

  if (created) {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        <Link
          to="/complaints"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          My reports
        </Link>
        <div className="card-pad text-center">
          <span className="mx-auto mb-3 inline-flex rounded-full bg-emerald-50 p-3 text-emerald-600">
            <CheckCircle2 className="h-7 w-7" aria-hidden="true" />
          </span>
          <h1 className="text-xl font-bold text-slate-900">Report submitted</h1>
          <p className="mt-1 text-sm text-slate-600">
            Keep this reference number to track progress and administrator responses.
          </p>
          <p className="mt-4 text-[11px] font-semibold uppercase tracking-widest text-slate-500">
            Complaint reference
          </p>
          <p className="mt-1">
            <code className="rounded-lg bg-slate-100 px-3 py-1.5 text-lg font-bold tracking-wide text-slate-900">
              {created.reference_id}
            </code>
          </p>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            <ComplaintStatusBadge status={created.status} />
            <span className="text-xs text-slate-500">{formatDateTime(created.created_at)}</span>
          </div>
          <p className="mt-4 text-sm text-slate-600">
            {categoryLabel(created.category)} · {created.facility.facility_name}
          </p>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
            <Link to={`/complaints/${created.id}`} className="btn-primary">
              Track this report
            </Link>
            <button type="button" className="btn-secondary" onClick={startAnother}>
              Report another issue
            </button>
          </div>
        </div>
        <InlineNotice tone="info" icon={ShieldAlert}>
          Only SevaTrack administrators can change a report's status. Every review decision and
          response appears in the tracking timeline, and you will be notified on this page when the
          status changes.
        </InlineNotice>
      </div>
    );
  }

  return (
    <form className="space-y-6" onSubmit={handleSubmit} noValidate>
      <div>
        <Link
          to="/complaints"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          My reports
        </Link>
        <h2 className="mt-2 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
          <Camera className="h-6 w-6 text-brand-700" aria-hidden="true" />
          Report a facility issue
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Tell SevaTrack about a problem at an existing facility. Reports are reviewed by
          administrators before any action is taken.
        </p>
      </div>

      <InlineNotice tone="info" icon={ShieldAlert}>
        You can submit up to {meta.data?.rate_limit_per_hour ?? 5} reports per hour and{" "}
        {meta.data?.rate_limit_per_day ?? 10} per day. Photos are stored privately and are only
        visible to you and SevaTrack administrators.
      </InlineNotice>

      {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}

      <div className="card-pad space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Building2 className="h-4 w-4 text-brand-600" aria-hidden="true" />
            1. Which facility?
          </h3>
          {facilityId !== null && !pickerOpen ? (
            <button
              type="button"
              className="btn-ghost text-xs font-semibold text-brand-700"
              onClick={() => {
                setPickerOpen(true);
                setPickerSearch("");
              }}
            >
              Change
            </button>
          ) : null}
        </div>

        {selectedFacility.error ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-900">
            <p>We could not load the selected facility.</p>
            <button type="button" className="btn-secondary mt-2" onClick={clearFacility}>
              Choose another facility
            </button>
          </div>
        ) : facilityId !== null && !pickerOpen ? (
          selectedFacility.loading ? (
            <Spinner label="Loading facility…" />
          ) : selectedFacility.data ? (
            <div className="flex items-start justify-between gap-3 rounded-xl border border-brand-200 bg-brand-50 px-3.5 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">
                  {selectedFacility.data.facility_name}
                </p>
                <p className="mt-0.5 flex items-center gap-1 truncate text-xs text-slate-600">
                  <MapPin className="h-3 w-3 shrink-0" aria-hidden="true" />
                  {selectedFacility.data.facility_type} · {selectedFacility.data.city},{" "}
                  {selectedFacility.data.state}
                </p>
              </div>
              <button
                type="button"
                className="btn-ghost shrink-0 text-xs font-semibold text-brand-700"
                onClick={clearFacility}
              >
                Clear
              </button>
            </div>
          ) : null
        ) : (
          <div className="space-y-3">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                className="input pl-9"
                placeholder="Search facilities by name, city or district…"
                value={pickerSearch}
                onChange={(event) => setPickerSearch(event.target.value)}
                aria-label="Search facilities"
              />
            </div>
            {facilityOptions.loading ? (
              <Spinner label="Searching facilities…" />
            ) : facilityOptions.error ? (
              <ErrorState message={facilityOptions.error} onRetry={facilityOptions.refetch} />
            ) : (facilityOptions.data?.items.length ?? 0) === 0 ? (
              <p className="rounded-xl bg-slate-50 px-3 py-3 text-sm text-slate-500">
                No facilities match “{pickerSearch}”. Try a different search term.
              </p>
            ) : (
              <>
                <p className="text-xs text-slate-500">
                  {debouncedPickerSearch
                    ? `${facilityOptions.data?.total ?? 0} matching facilities`
                    : "Showing the first facilities alphabetically — search to narrow down."}
                </p>
                <ul className="grid gap-2 sm:grid-cols-2">
                  {facilityOptions.data?.items.map((facility) => (
                    <li key={facility.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setFacilityId(facility.id);
                          setPickerOpen(false);
                        }}
                        className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-left transition hover:border-brand-300 hover:bg-brand-50/50"
                      >
                        <p className="truncate text-sm font-semibold text-slate-900">
                          {facility.facility_name}
                        </p>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          {facility.facility_type} · {facility.city}, {facility.state}
                        </p>
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
      </div>

      <div className="card-pad space-y-4">
        <h3 className="text-base font-semibold text-slate-900">2. What is the issue?</h3>
        <div>
          <label htmlFor="complaint-category" className="label">
            Category
          </label>
          <select
            id="complaint-category"
            className="input"
            value={category}
            onChange={(event) => setCategory(event.target.value as ComplaintCategory | "")}
            required
          >
            <option value="">Select a category…</option>
            {categories.map((value) => (
              <option key={value} value={value}>
                {COMPLAINT_CATEGORY_LABELS[value]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <div className="flex items-end justify-between gap-2">
            <label htmlFor="complaint-description" className="label">
              Description
            </label>
            <span className="text-[11px] text-slate-500">
              {description.length}/{MAX_DESCRIPTION}
            </span>
          </div>
          <textarea
            id="complaint-description"
            className="input min-h-32"
            maxLength={MAX_DESCRIPTION}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="What did you observe? Include details that would help an administrator verify the issue."
            required
          />
          <p className="mt-1 text-xs text-slate-500">
            At least {MIN_DESCRIPTION} characters. Do not include personal or sensitive information.
          </p>
        </div>
        <div>
          <div className="flex items-end justify-between gap-2">
            <label htmlFor="complaint-location" className="label">
              Location details <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <span className="text-[11px] text-slate-500">
              {locationDetails.length}/{MAX_LOCATION}
            </span>
          </div>
          <input
            id="complaint-location"
            type="text"
            className="input"
            maxLength={MAX_LOCATION}
            value={locationDetails}
            onChange={(event) => setLocationDetails(event.target.value)}
            placeholder="Ward, building, entrance or landmark within the facility"
          />
        </div>
      </div>

      <div className="card-pad space-y-3">
        <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <ImagePlus className="h-4 w-4 text-brand-600" aria-hidden="true" />
          3. Photos <span className="font-normal text-slate-400">(optional, up to {maxAttachments})</span>
        </h3>
        <p className="text-xs text-slate-500">
          JPEG, PNG or WebP images up to {formatBytes(maxBytes)} each. Files are validated on the
          server and stored privately.
        </p>
        <input
          type="file"
          className="input cursor-pointer file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-1.5 file:text-sm file:font-semibold file:text-brand-700"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          multiple
          disabled={files.length >= maxAttachments}
          onChange={(event) => {
            handleFiles(event.target.files);
            event.target.value = "";
          }}
          aria-label="Attach photos"
        />
        {fileError ? (
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{fileError}</p>
        ) : null}
        {files.length > 0 ? (
          <ul className="space-y-2">
            {files.map((file) => (
              <li
                key={`${file.name}-${file.size}-${file.lastModified}`}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2"
              >
                <span className="flex min-w-0 items-center gap-2 text-sm text-slate-800">
                  <Camera className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                  <span className="truncate">{file.name}</span>
                  <span className="shrink-0 text-xs text-slate-500">{formatBytes(file.size)}</span>
                </span>
                <button
                  type="button"
                  className="btn-ghost px-1.5 py-1"
                  aria-label={`Remove ${file.name}`}
                  onClick={() =>
                    setFiles((current) =>
                      current.filter(
                        (candidate) =>
                          !(
                            candidate.name === file.name &&
                            candidate.size === file.size &&
                            candidate.lastModified === file.lastModified
                          ),
                      ),
                    )
                  }
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2">
        <Link to="/complaints" className="btn-secondary">
          Cancel
        </Link>
        <button type="submit" className="btn-primary" disabled={submitting}>
          {submitting ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Send className="h-4 w-4" aria-hidden="true" />
          )}
          Submit report
        </button>
      </div>
    </form>
  );
}
