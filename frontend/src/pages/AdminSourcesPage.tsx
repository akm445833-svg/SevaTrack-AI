import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  BadgeCheck,
  Camera,
  CheckCircle2,
  Database,
  FileWarning,
  Globe,
  ImageOff,
  Loader2,
  Pencil,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
  X,
  XCircle,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import {
  commitOsmImport,
  createDataSource,
  deleteDataSource,
  getImportHistory,
  getMissingPhotoCount,
  listDataSources,
  listPhotoReviewQueue,
  previewOsmImport,
  reviewFacilityPhoto,
  updateDataSource,
} from "@/services/adminSourcesService";
import { facilityImageUrl } from "@/services/facilityService";
import { extractErrorMessage } from "@/services/api";
import type {
  DataSource,
  DataSourcePayload,
  DataSourceType,
  FacilityImage,
  ImportRun,
  OsmInclude,
  OsmImportPreview,
} from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { ProvenanceBadge } from "@/components/Provenance";
import { StatCard } from "@/components/StatCard";
import { formatDateTime, formatNumber } from "@/utils/format";
import { safeExternalUrl } from "@/utils/url";

type Tab = "registry" | "imports" | "photos";

const SOURCE_TYPES: DataSourceType[] = [
  "openstreetmap",
  "gtfs",
  "open_government",
  "authorized_api",
  "manual_entry",
  "citizen_reports",
];

const OSM_INCLUDES: { value: OsmInclude; label: string }[] = [
  { value: "hospital", label: "Hospitals" },
  { value: "clinic", label: "Clinics" },
  { value: "bus_stop", label: "Bus stops" },
  { value: "railway_station", label: "Railway stations" },
  { value: "school", label: "Schools" },
  { value: "college", label: "Colleges" },
  { value: "university", label: "Universities" },
  { value: "public_toilet", label: "Public toilets" },
  { value: "drinking_water", label: "Drinking water" },
  { value: "parking", label: "Parking" },
  { value: "shelter", label: "Shelters" },
  { value: "community_centre", label: "Community centres" },
  { value: "government_office", label: "Government offices" },
  { value: "police", label: "Police stations" },
  { value: "fire_station", label: "Fire stations" },
  { value: "metro_station", label: "Metro stations" },
  { value: "bus_route", label: "Bus route relations" },
  { value: "metro_route", label: "Metro route relations" },
];

const EMPTY_SOURCE: DataSourcePayload = {
  name: "",
  kind: "open_data",
  provider: "",
  source_type: null,
  homepage_url: null,
  api_endpoint: null,
  terms_url: null,
  terms_notes: null,
  license_name: null,
  license_url: null,
  attribution: null,
  is_authorized: false,
  authorization_notes: null,
};

function nullable(value: string): string | null {
  const cleaned = value.trim();
  return cleaned ? cleaned : null;
}

function payloadFromSource(source: DataSource): DataSourcePayload {
  return {
    name: source.name,
    kind: source.kind === "authorized_feed" ? "authorized_feed" : "open_data",
    provider: source.provider,
    source_type: (source.source_type as DataSourceType | null) ?? null,
    homepage_url: source.homepage_url,
    api_endpoint: source.api_endpoint,
    terms_url: source.terms_url,
    terms_notes: source.terms_notes,
    license_name: source.license_name,
    license_url: source.license_url,
    attribution: source.attribution,
    is_authorized: source.is_authorized,
    authorization_notes: source.authorization_notes,
  };
}

function SourceForm({
  initial,
  submitting,
  error,
  onSubmit,
  onCancel,
}: {
  initial: DataSource | null;
  submitting: boolean;
  error: string | null;
  onSubmit: (payload: DataSourcePayload) => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState<DataSourcePayload>(() =>
    initial ? payloadFromSource(initial) : EMPTY_SOURCE,
  );
  const set = <K extends keyof DataSourcePayload>(key: K, value: DataSourcePayload[K]) =>
    setValues((prev) => ({ ...prev, [key]: value }));

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit({ ...values, name: values.name.trim(), provider: values.provider.trim() });
  };

  return (
    <form onSubmit={submit} className="card-pad space-y-4 border-brand-200">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">
          {initial ? `Edit source #${initial.id}` : "Register a data source"}
        </h3>
        <button type="button" className="btn-ghost px-2 py-1" onClick={onCancel} aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      </div>

      {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label htmlFor="source-name" className="label">
            Source name *
          </label>
          <input
            id="source-name"
            className="input"
            required
            minLength={2}
            value={values.name}
            onChange={(event) => set("name", event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="source-provider" className="label">
            Provider
          </label>
          <input
            id="source-provider"
            className="input"
            value={values.provider}
            onChange={(event) => set("provider", event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="source-kind" className="label">
            Access basis
          </label>
          <select
            id="source-kind"
            className="input"
            value={values.kind}
            onChange={(event) =>
              set("kind", event.target.value === "authorized_feed" ? "authorized_feed" : "open_data")
            }
          >
            <option value="open_data">Open data (published licence)</option>
            <option value="authorized_feed">Authorised feed (recorded permission)</option>
          </select>
        </div>
        <div>
          <label htmlFor="source-type" className="label">
            Source type
          </label>
          <select
            id="source-type"
            className="input"
            value={values.source_type ?? ""}
            onChange={(event) =>
              set("source_type", (event.target.value || null) as DataSourceType | null)
            }
          >
            <option value="">Not specified</option>
            {SOURCE_TYPES.map((type) => (
              <option key={type} value={type}>
                {type.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="source-homepage" className="label">
            Homepage URL
          </label>
          <input
            id="source-homepage"
            className="input"
            type="url"
            value={values.homepage_url ?? ""}
            onChange={(event) => set("homepage_url", nullable(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="source-api" className="label">
            API endpoint
          </label>
          <input
            id="source-api"
            className="input"
            type="url"
            value={values.api_endpoint ?? ""}
            onChange={(event) => set("api_endpoint", nullable(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="source-license" className="label">
            Licence name
          </label>
          <input
            id="source-license"
            className="input"
            value={values.license_name ?? ""}
            onChange={(event) => set("license_name", nullable(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="source-license-url" className="label">
            Licence URL
          </label>
          <input
            id="source-license-url"
            className="input"
            type="url"
            value={values.license_url ?? ""}
            onChange={(event) => set("license_url", nullable(event.target.value))}
          />
        </div>
        <div>
          <label htmlFor="source-terms-url" className="label">
            Terms URL
          </label>
          <input
            id="source-terms-url"
            className="input"
            type="url"
            value={values.terms_url ?? ""}
            onChange={(event) => set("terms_url", nullable(event.target.value))}
          />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="source-attribution" className="label">
            Attribution text
          </label>
          <input
            id="source-attribution"
            className="input"
            value={values.attribution ?? ""}
            onChange={(event) => set("attribution", nullable(event.target.value))}
          />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="source-terms-notes" className="label">
            Terms notes
          </label>
          <input
            id="source-terms-notes"
            className="input"
            value={values.terms_notes ?? ""}
            onChange={(event) => set("terms_notes", nullable(event.target.value))}
          />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="source-auth-notes" className="label">
            Permission record
          </label>
          <input
            id="source-auth-notes"
            className="input"
            placeholder="Reference for written provider permission"
            value={values.authorization_notes ?? ""}
            onChange={(event) => set("authorization_notes", nullable(event.target.value))}
          />
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-slate-300"
            checked={values.is_authorized}
            onChange={(event) => set("is_authorized", event.target.checked)}
          />
          Provider permission documented
        </label>
      </div>

      <div className="flex items-center gap-2">
        <button type="submit" className="btn-primary" disabled={submitting}>
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
          {initial ? "Save source" : "Create source"}
        </button>
        <button type="button" className="btn-secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function OsmImportPanel({ source, onImported }: { source: DataSource; onImported: () => void }) {
  const [city, setCity] = useState("");
  const [district, setDistrict] = useState("");
  const [state, setState] = useState("");
  const [previewPage, setPreviewPage] = useState(1);
  const [south, setSouth] = useState("18.40");
  const [west, setWest] = useState("73.70");
  const [north, setNorth] = useState("18.65");
  const [east, setEast] = useState("73.98");
  const [include, setInclude] = useState<OsmInclude[]>([
    "hospital",
    "clinic",
    "bus_stop",
    "railway_station",
  ]);
  const [preview, setPreview] = useState<OsmImportPreview | null>(null);
  const [busy, setBusy] = useState<"preview" | "commit" | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const payload = () => ({
    bbox: {
      south: Number(south),
      west: Number(west),
      north: Number(north),
      east: Number(east),
    },
    include,
    city: city.trim() || null,
    district: district.trim() || null,
    state: state.trim() || null,
  });

  const runPreview = async () => {
    setBusy("preview");
    setError(null);
    setMessage(null);
    try {
      setPreview(await previewOsmImport(source.id, payload()));
      setPreviewPage(1);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const runCommit = async () => {
    setBusy("commit");
    setError(null);
    setMessage(null);
    try {
      const result = await commitOsmImport(source.id, payload());
      setMessage(
        `Imported ${result.summary.accepted} facilities, ${result.created_transport_records} transport records and ${result.created_hospital_profiles} hospital profiles from ${result.source_name}; ${result.summary.duplicates} duplicates and ${result.summary.rejected} rejected rows were skipped.`,
      );
      onImported();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="card-pad space-y-3">
      <div>
        <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <Globe className="h-4 w-4 text-brand-600" aria-hidden="true" />
          OpenStreetMap import · {source.name}
        </h3>
        <p className="text-xs text-slate-500">
          Fetches live Overpass results for the chosen bounding box. Imported facilities, hospitals,
          stops, stations and route relations keep source IDs, licence, attribution, city context and
          unverified status. Overpass retries transient failures automatically.
        </p>
      </div>

      {message ? <InlineNotice tone="success">{message}</InlineNotice> : null}
      {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}

      <div className="grid gap-2 sm:grid-cols-3">
        {[
          { label: "City context", value: city, set: setCity },
          { label: "District context", value: district, set: setDistrict },
          { label: "State context", value: state, set: setState },
        ].map((field) => (
          <div key={field.label}>
            <label className="label" htmlFor={`osm-${field.label.toLowerCase().replace(/ /g, "-")}`}>
              {field.label}
            </label>
            <input
              id={`osm-${field.label.toLowerCase().replace(/ /g, "-")}`}
              className="input"
              value={field.value}
              placeholder="Used only when OSM has no address tag"
              onChange={(event) => field.set(event.target.value)}
            />
          </div>
        ))}
      </div>

      <div className="grid gap-2 sm:grid-cols-4">
        {[
          { label: "South", value: south, set: setSouth },
          { label: "West", value: west, set: setWest },
          { label: "North", value: north, set: setNorth },
          { label: "East", value: east, set: setEast },
        ].map((field) => (
          <div key={field.label}>
            <label className="label" htmlFor={`osm-${field.label.toLowerCase()}`}>
              {field.label}
            </label>
            <input
              id={`osm-${field.label.toLowerCase()}`}
              type="number"
              step="0.0001"
              className="input"
              value={field.value}
              onChange={(event) => field.set(event.target.value)}
            />
          </div>
        ))}
      </div>

      <fieldset>
        <legend className="label">Include</legend>
        <div className="flex flex-wrap gap-2">
          {OSM_INCLUDES.map((item) => (
            <label
              key={item.value}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2 py-1 text-xs text-slate-700"
            >
              <input
                type="checkbox"
                className="h-3.5 w-3.5 rounded border-slate-300"
                checked={include.includes(item.value)}
                onChange={(event) =>
                  setInclude((current) =>
                    event.target.checked
                      ? [...current, item.value]
                      : current.filter((value) => value !== item.value),
                  )
                }
              />
              {item.label}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="btn-secondary"
          onClick={runPreview}
          disabled={busy !== null || include.length === 0}
        >
          {busy === "preview" ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
          Preview
        </button>
        <button
          type="button"
          className="btn-primary"
          onClick={runCommit}
          disabled={busy !== null || include.length === 0}
        >
          {busy === "commit" ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Upload className="h-4 w-4" aria-hidden="true" />}
          Commit import
        </button>
      </div>

      {preview ? (
        <div className="space-y-2 rounded-xl bg-slate-50 p-3">
          <div className="flex flex-wrap gap-2 text-xs text-slate-600">
            <Badge tone="brand">{preview.summary.accepted} accepted</Badge>
            <Badge tone="amber">{preview.summary.duplicates} duplicates</Badge>
            <Badge tone="red">{preview.summary.rejected} rejected</Badge>
            <span>{preview.license_name ?? "Licence not recorded"}</span>
          </div>
          <p className="text-[11px] text-slate-500">{preview.attribution}</p>
          <div className="max-h-56 overflow-y-auto thin-scrollbar">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead>
                <tr className="table-head">
                  <th className="px-2 py-1.5">OSM ID</th>
                  <th className="px-2 py-1.5">Name</th>
                  <th className="px-2 py-1.5">Status</th>
                  <th className="px-2 py-1.5">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview.rows.slice((previewPage - 1) * 25, previewPage * 25).map((row) => (
                  <tr key={row.external_id}>
                    <td className="px-2 py-1.5 font-mono text-slate-500">{row.external_id}</td>
                    <td className="px-2 py-1.5 text-slate-700">{row.values?.facility_name ?? "—"}</td>
                    <td className="px-2 py-1.5">
                      <Badge
                        tone={
                          row.status === "valid" ? "green" : row.status === "duplicate" ? "amber" : "red"
                        }
                      >
                        {row.status}
                      </Badge>
                    </td>
                    <td className="px-2 py-1.5 text-slate-500">
                      {row.status === "duplicate" && row.duplicate_of_name
                        ? `Matches ${row.duplicate_of_name}`
                        : row.errors.join("; ") || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {preview.rows.length > 25 ? (
            <div className="flex items-center justify-between text-xs text-slate-600">
              <button
                type="button"
                className="btn-secondary px-2 py-1"
                disabled={previewPage === 1}
                onClick={() => setPreviewPage((page) => Math.max(1, page - 1))}
              >
                Previous
              </button>
              <span>
                Page {previewPage} of {Math.max(1, Math.ceil(preview.rows.length / 25))}
              </span>
              <button
                type="button"
                className="btn-secondary px-2 py-1"
                disabled={previewPage >= Math.ceil(preview.rows.length / 25)}
                onClick={() => setPreviewPage((page) => page + 1)}
              >
                Next
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function ImportRunRow({ run }: { run: ImportRun }) {
  return (
    <tr className="align-top hover:bg-slate-50">
      <td className="px-3 py-2">
        <p className="text-xs font-semibold text-slate-800">{run.kind.replace(/_/g, " ")}</p>
        <p className="text-[11px] text-slate-500">{run.filename ?? "No file recorded"}</p>
      </td>
      <td className="px-3 py-2 text-xs text-slate-600">{run.source_name ?? "No source"}</td>
      <td className="px-3 py-2">
        <Badge tone={run.status === "succeeded" ? "green" : run.status === "partial" ? "amber" : "red"}>
          {run.status}
        </Badge>
      </td>
      <td className="px-3 py-2 text-xs text-slate-600">
        {run.accepted} / {run.total_rows}
        <span className="block text-[11px] text-slate-400">
          {run.duplicates} dup · {run.rejected} rejected
        </span>
      </td>
      <td className="px-3 py-2 text-xs text-slate-600">{run.created_by_name ?? "System"}</td>
      <td className="px-3 py-2 text-xs text-slate-500">{formatDateTime(run.created_at)}</td>
      <td className="max-w-[280px] px-3 py-2 text-xs text-slate-500">
        {run.message ? <p>{run.message}</p> : null}
        {run.issues.length > 0 ? (
          <details>
            <summary className="cursor-pointer text-[11px] font-semibold text-brand-700">
              {run.issues.length} issues
            </summary>
            <ul className="mt-1 space-y-0.5 text-[11px]">
              {run.issues.slice(0, 20).map((issue, index) => (
                <li key={index}>
                  Row {issue.row_number ?? "?"}: {(issue.errors ?? []).join("; ") || issue.status}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </td>
    </tr>
  );
}

function PhotoReviewCard({
  image,
  onReviewed,
}: {
  image: FacilityImage;
  onReviewed: () => void;
}) {
  const [verifiedMatch, setVerifiedMatch] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<"approved" | "rejected" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const decide = async (decision: "approved" | "rejected") => {
    setBusy(decision);
    setError(null);
    try {
      await reviewFacilityPhoto(image.id, {
        decision,
        verified_facility_match: verifiedMatch,
        note: note.trim() || null,
      });
      onReviewed();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <article className="card overflow-hidden">
      <div className="grid h-44 place-items-center bg-slate-100">
        <img
          src={facilityImageUrl(image.facility_id, image.id)}
          alt={image.caption ?? image.original_filename}
          className="h-full w-full object-cover"
          onError={(event) => {
            event.currentTarget.style.display = "none";
          }}
        />
        <span className="hidden">
          <ImageOff className="h-5 w-5" aria-hidden="true" />
        </span>
      </div>
      <div className="space-y-2 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">
              {image.facility_name ?? `Facility #${image.facility_id}`}
            </p>
            <p className="truncate text-[11px] text-slate-500">{image.original_filename}</p>
          </div>
          <Badge
            tone={
              image.approval_status === "approved"
                ? "green"
                : image.approval_status === "rejected"
                  ? "red"
                  : "amber"
            }
          >
            {image.approval_status ?? "pending"}
          </Badge>
        </div>

        <dl className="space-y-0.5 text-[11px] text-slate-600">
          <div>
            <dt className="inline font-semibold">Provenance: </dt>
            <dd className="inline">{image.provenance_type ?? "not recorded"}</dd>
          </div>
          <div>
            <dt className="inline font-semibold">Licence: </dt>
            <dd className="inline">{image.license_name ?? "not recorded"}</dd>
          </div>
          <div>
            <dt className="inline font-semibold">Attribution: </dt>
            <dd className="inline">{image.attribution ?? "not recorded"}</dd>
          </div>
          <div>
            <dt className="inline font-semibold">SHA-256: </dt>
            <dd className="inline break-all font-mono">{image.sha256 ?? "not recorded"}</dd>
          </div>
          <div>
            <dt className="inline font-semibold">Rights confirmed: </dt>
            <dd className="inline">
              {image.rights_confirmed_at
                ? `${formatDateTime(image.rights_confirmed_at)} by ${image.rights_confirmed_by_name ?? "unknown"}`
                : "not confirmed"}
            </dd>
          </div>
          {(() => {
            const url = safeExternalUrl(image.source_url);
            return url ? (
              <div>
                <dt className="inline font-semibold">Source: </dt>
                <dd className="inline">
                  <a href={url} target="_blank" rel="noreferrer noopener" className="text-brand-700 hover:underline">
                    open
                  </a>
                </dd>
              </div>
            ) : null;
          })()}
        </dl>

        {error ? <p className="text-[11px] text-red-600">{error}</p> : null}

        {image.approval_status === "pending" ? (
          <div className="space-y-2 border-t border-slate-100 pt-2">
            <label className="flex items-start gap-2 text-[11px] text-slate-600">
              <input
                type="checkbox"
                className="mt-0.5 h-3.5 w-3.5 rounded border-slate-300"
                checked={verifiedMatch}
                onChange={(event) => setVerifiedMatch(event.target.checked)}
              />
              I have verified this photo shows this exact facility.
            </label>
            <input
              className="input py-1.5 text-xs"
              placeholder="Review note (optional)"
              maxLength={500}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
            <div className="flex gap-2">
              <button
                type="button"
                className="btn-primary flex-1 py-1.5 text-xs"
                onClick={() => decide("approved")}
                disabled={busy !== null || !verifiedMatch}
              >
                {busy === "approved" ? <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" /> : <BadgeCheck className="h-3 w-3" aria-hidden="true" />}
                Approve
              </button>
              <button
                type="button"
                className="btn-secondary flex-1 py-1.5 text-xs text-red-600"
                onClick={() => decide("rejected")}
                disabled={busy !== null}
              >
                {busy === "rejected" ? <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" /> : <XCircle className="h-3 w-3" aria-hidden="true" />}
                Reject
              </button>
            </div>
          </div>
        ) : (
          <p className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">
            {image.reviewed_by_name ? `Reviewed by ${image.reviewed_by_name} · ` : ""}
            {image.reviewed_at ? formatDateTime(image.reviewed_at) : "Decision not timestamped"}
            {image.review_note ? ` · ${image.review_note}` : ""}
          </p>
        )}
      </div>
    </article>
  );
}

export function AdminSourcesPage() {
  const [tab, setTab] = useState<Tab>("registry");
  const sources = useFetch(() => listDataSources(), []);
  const imports = useFetch(() => getImportHistory({ limit: 50 }), []);
  const missingPhotos = useFetch(() => getMissingPhotoCount(), []);
  const [photoStatus, setPhotoStatus] = useState<"pending" | "approved" | "rejected" | "all">(
    "pending",
  );
  const photos = useFetch(() => listPhotoReviewQueue(photoStatus), [photoStatus]);

  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<DataSource | null>(null);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [osmSourceId, setOsmSourceId] = useState<number | null>(null);

  const osmSource = (sources.data ?? []).find((source) => source.id === osmSourceId) ?? null;
  const authorizedSources = (sources.data ?? []).filter(
    (source) => source.is_authorized || source.source_type === "openstreetmap",
  );

  const saveSource = async (payload: DataSourcePayload) => {
    setFormSubmitting(true);
    setFormError(null);
    try {
      if (editing) {
        await updateDataSource(editing.id, payload);
        setBanner(`Data source '${payload.name}' updated.`);
      } else {
        await createDataSource(payload);
        setBanner(`Data source '${payload.name}' created.`);
      }
      setEditing(null);
      setShowForm(false);
      sources.refetch();
    } catch (err) {
      setFormError(extractErrorMessage(err));
    } finally {
      setFormSubmitting(false);
    }
  };

  const removeSource = async (source: DataSource) => {
    if (!window.confirm(`Delete data source '${source.name}'? Facilities linked to it are detached, never deleted.`)) {
      return;
    }
    try {
      const result = await deleteDataSource(source.id, true);
      setBanner(result.message);
      sources.refetch();
    } catch (err) {
      setBanner(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Registry, import ledger and photo provenance review for every non-synthetic source.
          </p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <Database className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Data sources &amp; provenance
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge />
          <Link to="/admin/import" className="btn-secondary">
            <Upload className="h-4 w-4" aria-hidden="true" />
            Facility CSV import
          </Link>
        </div>
      </div>

      {banner ? <InlineNotice tone="info">{banner}</InlineNotice> : null}

      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard
          label="Registered sources"
          value={formatNumber(sources.data?.length ?? 0)}
          hint={`${formatNumber(
            (sources.data ?? []).filter((source) => source.is_authorized).length,
          )} with recorded permission`}
          icon={ShieldCheck}
          tone="brand"
        />
        <StatCard
          label="Import runs"
          value={formatNumber(imports.data?.summary.total ?? 0)}
          hint={`${formatNumber(imports.data?.summary.failures ?? 0)} failed · ${formatNumber(
            imports.data?.summary.partial ?? 0,
          )} partial`}
          icon={FileWarning}
          tone="amber"
        />
        <StatCard
          label="Facilities without a verified photo"
          value={formatNumber(missingPhotos.data?.facilities_without_photo ?? 0)}
          hint="Neutral placeholder shown instead"
          icon={Camera}
          tone="slate"
        />
      </div>

      <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1.5">
        {[
          { key: "registry" as const, label: "Registry", icon: Database },
          { key: "imports" as const, label: "Import history", icon: FileWarning },
          { key: "photos" as const, label: "Photo review", icon: Camera },
        ].map((item) => (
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

      {tab === "registry" ? (
        <div className="space-y-4">
          {showForm || editing ? (
            <SourceForm
              key={editing ? `edit-${editing.id}` : "create"}
              initial={editing}
              submitting={formSubmitting}
              error={formError}
              onSubmit={saveSource}
              onCancel={() => {
                setEditing(null);
                setShowForm(false);
                setFormError(null);
              }}
            />
          ) : null}

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Source registry</h3>
                <p className="text-xs text-slate-500">
                  Authorised feeds require documented permission before import is allowed.
                </p>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={() => {
                  setEditing(null);
                  setShowForm(true);
                  setFormError(null);
                }}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                New source
              </button>
            </div>

            {sources.loading ? (
              <Spinner label="Loading sources…" />
            ) : sources.error ? (
              <div className="p-5">
                <ErrorState message={sources.error} onRetry={sources.refetch} />
              </div>
            ) : (sources.data ?? []).length === 0 ? (
              <EmptyState
                title="No data sources registered"
                description="Register an open-data or authorised source before importing facilities, doctors, GTFS or railway data."
              />
            ) : (
              <div className="overflow-x-auto thin-scrollbar">
                <table className="min-w-full divide-y divide-slate-100 text-sm">
                  <thead>
                    <tr className="table-head">
                      <th className="px-5 py-3">Source</th>
                      <th className="px-3 py-3">Access</th>
                      <th className="px-3 py-3">Licence</th>
                      <th className="px-3 py-3">Records / city coverage</th>
                      <th className="px-3 py-3">Last sync</th>
                      <th className="px-3 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(sources.data ?? []).map((source) => (
                      <tr key={source.id} className="hover:bg-slate-50">
                        <td className="max-w-[260px] px-5 py-3">
                          <p className="truncate font-medium text-slate-900">{source.name}</p>
                          <p className="truncate text-xs text-slate-500">
                            {source.provider || "Provider not recorded"} ·{" "}
                            {source.source_type?.replace(/_/g, " ") ?? "type unknown"}
                          </p>
                        </td>
                        <td className="px-3 py-3">
                          <Badge tone={source.kind === "authorized_feed" ? "sky" : "green"}>
                            {source.kind.replace(/_/g, " ")}
                          </Badge>
                          {source.is_authorized ? (
                            <span className="mt-1 block text-[11px] text-emerald-700">
                              Permission recorded
                            </span>
                          ) : null}
                        </td>
                        <td className="max-w-[200px] px-3 py-3 text-xs text-slate-600">
                          {source.license_name ?? "Not recorded"}
                        </td>
                        <td className="max-w-[260px] px-3 py-3 text-xs text-slate-600">
                          <p className="font-semibold text-slate-800">
                            {formatNumber(source.record_count)} linked records
                          </p>
                          <p>
                            {formatNumber(source.facility_count)} facilities ·{" "}
                            {formatNumber(source.transport_count)} transport
                          </p>
                          <p title={Object.entries(source.category_counts).map(([name, count]) => `${name}: ${count}`).join(", ")}>
                            {source.verified_count} verified · {source.unverified_count} unverified
                          </p>
                          <p className="text-[11px] text-slate-500">
                            {source.city_coverage.length > 0
                              ? source.city_coverage.join(", ")
                              : "No city coverage yet"}
                          </p>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-500">
                          {source.last_sync_at ? formatDateTime(source.last_sync_at) : "Never"}
                          {source.last_sync_status ? (
                            <span className="block text-[11px]">{source.last_sync_status}</span>
                          ) : null}
                        </td>
                        <td className="px-3 py-3">
                          <div className="flex flex-wrap items-center justify-end gap-1">
                            {source.source_type === "openstreetmap" ||
                            source.is_authorized ? (
                              <button
                                type="button"
                                className="btn-ghost px-2 py-1 text-xs"
                                onClick={() => setOsmSourceId(source.id)}
                              >
                                <Globe className="h-3.5 w-3.5" aria-hidden="true" />
                                OSM
                              </button>
                            ) : null}
                            <button
                              type="button"
                              className="btn-ghost px-2 py-1 text-xs"
                              onClick={() => {
                                setEditing(source);
                                setShowForm(false);
                                setFormError(null);
                              }}
                            >
                              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                              Edit
                            </button>
                            <button
                              type="button"
                              className="btn-ghost px-2 py-1 text-xs text-red-600 hover:bg-red-50"
                              onClick={() => removeSource(source)}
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
            )}
          </div>

          {osmSource ? (
            <div className="space-y-2">
              <div className="flex justify-end">
                <button type="button" className="btn-ghost px-2 py-1 text-xs" onClick={() => setOsmSourceId(null)}>
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                  Close OSM import
                </button>
              </div>
              <OsmImportPanel source={osmSource} onImported={() => sources.refetch()} />
            </div>
          ) : (
            authorizedSources.length > 0 ? (
              <p className="text-xs text-slate-500">
                Choose “OSM” on an OpenStreetMap source to preview and commit an Overpass import.
              </p>
            ) : null
          )}
        </div>
      ) : tab === "imports" ? (
        <div className="space-y-4">
          {imports.loading ? (
            <Spinner label="Loading import history…" />
          ) : imports.error ? (
            <ErrorState message={imports.error} onRetry={imports.refetch} />
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Total runs"
                  value={formatNumber(imports.data?.summary.total ?? 0)}
                  icon={Upload}
                  tone="brand"
                />
                <StatCard
                  label="Succeeded"
                  value={formatNumber(imports.data?.summary.by_status.succeeded ?? 0)}
                  icon={CheckCircle2}
                  tone="green"
                />
                <StatCard
                  label="Partial"
                  value={formatNumber(imports.data?.summary.partial ?? 0)}
                  icon={FileWarning}
                  tone="amber"
                />
                <StatCard
                  label="Failed"
                  value={formatNumber(imports.data?.summary.failures ?? 0)}
                  hint={
                    imports.data?.summary.last_run_at
                      ? `Last run ${formatDateTime(imports.data.summary.last_run_at)}`
                      : "No runs yet"
                  }
                  icon={XCircle}
                  tone="red"
                />
              </div>

              <div className="card overflow-hidden">
                <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
                  <h3 className="text-sm font-semibold text-slate-900">Recent runs</h3>
                  <button type="button" className="btn-ghost px-2 py-1 text-xs" onClick={imports.refetch}>
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Refresh
                  </button>
                </div>
                {(imports.data?.items.length ?? 0) === 0 ? (
                  <EmptyState title="No imports have run yet" />
                ) : (
                  <div className="overflow-x-auto thin-scrollbar">
                    <table className="min-w-full divide-y divide-slate-100 text-sm">
                      <thead>
                        <tr className="table-head">
                          <th className="px-3 py-2">Kind / file</th>
                          <th className="px-3 py-2">Source</th>
                          <th className="px-3 py-2">Status</th>
                          <th className="px-3 py-2">Rows</th>
                          <th className="px-3 py-2">Actor</th>
                          <th className="px-3 py-2">Started</th>
                          <th className="px-3 py-2">Message / issues</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {(imports.data?.items ?? []).map((run) => (
                          <ImportRunRow key={run.id} run={run} />
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="card-pad flex flex-wrap items-end justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900">Photo provenance review</h3>
              <p className="text-xs text-slate-500">
                Approval requires a verified exact-facility match. Photos without a licence,
                attribution or rights confirmation stay out of the public gallery.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {(["pending", "approved", "rejected", "all"] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  className={photoStatus === status ? "btn-primary px-3 py-1.5 text-xs" : "btn-secondary px-3 py-1.5 text-xs"}
                  onClick={() => setPhotoStatus(status)}
                >
                  {status}
                </button>
              ))}
            </div>
          </div>

          {photos.loading ? (
            <Spinner label="Loading photo queue…" />
          ) : photos.error ? (
            <ErrorState message={photos.error} onRetry={photos.refetch} />
          ) : (photos.data ?? []).length === 0 ? (
            <div className="card-pad">
              <EmptyState
                title={`No ${photoStatus === "all" ? "" : `${photoStatus} `}photos in this queue`}
                description={
                  missingPhotos.data?.message ??
                  "Facilities without a verified photo show a neutral placeholder."
                }
              />
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {(photos.data ?? []).map((image) => (
                <PhotoReviewCard key={image.id} image={image} onReviewed={photos.refetch} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
