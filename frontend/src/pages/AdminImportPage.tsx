import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  BadgeCheck,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  RotateCcw,
  Upload,
  XCircle,
} from "lucide-react";
import {
  commitFacilityImport,
  MAX_IMPORT_BYTES,
  previewFacilityImport,
} from "@/services/adminService";
import { extractErrorMessage } from "@/services/api";
import type {
  DataOrigin,
  FacilityImportIssue,
  FacilityImportPreview,
  FacilityImportResult,
  FacilityImportRow,
} from "@/types/api";
import { Badge } from "@/components/Badge";
import { InlineNotice } from "@/components/Feedback";
import { OriginBadge } from "@/components/Provenance";
import { StatCard } from "@/components/StatCard";
import { formatNumber } from "@/utils/format";

const IMPORT_ORIGINS: { value: DataOrigin; label: string }[] = [
  { value: "official", label: "Official source" },
  { value: "admin", label: "Admin entered" },
  { value: "citizen_report", label: "Citizen reported" },
  { value: "other", label: "Other / unspecified" },
];

const DUPLICATE_REASONS: Record<string, string> = {
  existing_facility: "Same name and location as an existing facility",
  source_url: "Same source URL as an existing facility",
  within_file: "Repeated earlier in this file",
  within_file_source_url: "Same source URL earlier in this file",
};

const MAX_PREVIEW_TABLE_ROWS = 200;

function statusBadge(status: FacilityImportRow["status"]) {
  if (status === "valid") return <Badge tone="green">Accepted</Badge>;
  if (status === "duplicate") return <Badge tone="amber">Duplicate</Badge>;
  return <Badge tone="red">Rejected</Badge>;
}

function issueBadge(status: FacilityImportIssue["status"]) {
  return status === "duplicate" ? <Badge tone="amber">Duplicate</Badge> : <Badge tone="red">Rejected</Badge>;
}

function csvCell(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? "" : String(value);
  return `"${text.replaceAll('"', '""')}"`;
}

function downloadIssuesReport(filename: string, issues: FacilityImportIssue[]) {
  const header = [
    "row_number",
    "status",
    "facility_name",
    "duplicate_of",
    "duplicate_of_name",
    "duplicate_reason",
    "errors",
  ];
  const lines = [header.join(",")];
  for (const issue of issues) {
    lines.push(
      [
        issue.row_number,
        issue.status,
        issue.facility_name,
        issue.duplicate_of,
        issue.duplicate_of_name,
        issue.duplicate_reason,
        issue.errors.join(" | "),
      ]
        .map(csvCell)
        .join(","),
    );
  }
  const blob = new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function AdminImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [dataOrigin, setDataOrigin] = useState<DataOrigin>("official");
  const [sourceName, setSourceName] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [preview, setPreview] = useState<FacilityImportPreview | null>(null);
  const [result, setResult] = useState<FacilityImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"preview" | "commit" | null>(null);

  const invalidateOutcome = () => {
    setPreview(null);
    setResult(null);
    setError(null);
  };

  const handleFile = (selected: File | null) => {
    invalidateOutcome();
    if (!selected) {
      setFile(null);
      return;
    }
    const lower = selected.name.toLowerCase();
    if (!lower.endsWith(".csv") && !lower.endsWith(".json")) {
      setFile(null);
      setError("Choose a .csv or .json file. Other formats are not accepted.");
      return;
    }
    if (selected.size > MAX_IMPORT_BYTES) {
      setFile(null);
      setError(
        `That file is ${(selected.size / (1024 * 1024)).toFixed(1)} MB. The import limit is 5 MB.`,
      );
      return;
    }
    setFile(selected);
  };

  const handlePreview = async () => {
    if (!file || busy) return;
    if (!sourceName.trim()) {
      setError("Provide a source name so every imported facility keeps its provenance.");
      return;
    }
    setBusy("preview");
    setError(null);
    setResult(null);
    try {
      const response = await previewFacilityImport(file, {
        data_origin: dataOrigin,
        source_name: sourceName,
        source_url: sourceUrl,
      });
      setPreview(response);
    } catch (err) {
      setPreview(null);
      setError(extractErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const handleCommit = async () => {
    if (!file || !preview || busy) return;
    setBusy("commit");
    setError(null);
    try {
      const response = await commitFacilityImport(file, {
        data_origin: dataOrigin,
        source_name: sourceName,
        source_url: sourceUrl,
      });
      setResult(response);
      setPreview(null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const handleReset = () => {
    setFile(null);
    setDataOrigin("official");
    setSourceName("");
    setSourceUrl("");
    invalidateOutcome();
  };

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
            <Upload className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Bulk facility import
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Validate a CSV or JSON file, preview every row, then commit the accepted facilities.
          </p>
        </div>
        <Link to="/admin/verify" className="btn-secondary">
          <BadgeCheck className="h-4 w-4" aria-hidden="true" />
          Verification queue
        </Link>
      </div>

      <InlineNotice tone="info" icon={AlertTriangle}>
        Imported facilities are always stored as <strong>unverified</strong>. Importing never overwrites
        existing or verified facilities, and no row is marked verified automatically. Review accepted
        records in the verification queue.
      </InlineNotice>

      <div className="card-pad">
        <h3 className="text-base font-semibold text-slate-900">1. Choose a file and record its source</h3>
        <p className="mt-1 text-xs text-slate-500">
          CSV files need the columns: facility_name, facility_type, state, district, city, latitude,
          longitude. Optional columns: address, operating_hours, total_capacity, source_name, source_url.
          JSON may be a list of facility objects or an object with a <code className="rounded bg-slate-100 px-1">facilities</code> list.
          Limits: 5 MB and 5,000 rows.
        </p>

        <div className="mt-4 grid gap-3 lg:grid-cols-2">
          <div>
            <label htmlFor="import-file" className="label">
              Data file (.csv or .json) *
            </label>
            <input
              id="import-file"
              type="file"
              accept=".csv,.json,text/csv,application/json"
              className="input py-2 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-1.5 file:text-sm file:font-semibold file:text-brand-700"
              onChange={(event) => handleFile(event.target.files?.[0] ?? null)}
            />
            {file ? (
              <p className="mt-1 text-xs text-slate-500">
                {file.name} · {(file.size / 1024).toFixed(1)} KB
              </p>
            ) : null}
          </div>
          <div>
            <label htmlFor="import-origin" className="label">
              Data origin *
            </label>
            <select
              id="import-origin"
              className="input"
              value={dataOrigin}
              onChange={(event) => {
                setDataOrigin(event.target.value as DataOrigin);
                invalidateOutcome();
              }}
            >
              {IMPORT_ORIGINS.map((origin) => (
                <option key={origin.value} value={origin.value}>
                  {origin.label}
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-slate-500">
              Records are labelled with this origin. Synthetic demonstration data is not importable here.
            </p>
          </div>
          <div>
            <label htmlFor="import-source-name" className="label">
              Source name *
            </label>
            <input
              id="import-source-name"
              className="input"
              maxLength={200}
              placeholder="e.g. State Health Department open data portal"
              value={sourceName}
              onChange={(event) => {
                setSourceName(event.target.value);
                invalidateOutcome();
              }}
            />
          </div>
          <div>
            <label htmlFor="import-source-url" className="label">
              Source URL
            </label>
            <input
              id="import-source-url"
              className="input"
              type="url"
              maxLength={500}
              placeholder="https://…"
              value={sourceUrl}
              onChange={(event) => {
                setSourceUrl(event.target.value);
                invalidateOutcome();
              }}
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn-primary"
            onClick={handlePreview}
            disabled={!file || !sourceName.trim() || busy !== null}
          >
            {busy === "preview" ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
            )}
            Preview file
          </button>
          <button type="button" className="btn-secondary" onClick={handleReset} disabled={busy !== null}>
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            Clear
          </button>
          <span className="text-xs text-slate-500">Preview runs the same validation as the final import.</span>
        </div>

        {error ? (
          <div className="mt-4">
            <InlineNotice tone="warning">{error}</InlineNotice>
          </div>
        ) : null}
      </div>

      {preview ? (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Rows in file"
              value={formatNumber(preview.summary.total)}
              hint={`${preview.filename} · ${preview.format.toUpperCase()}`}
              icon={FileSpreadsheet}
              tone="brand"
            />
            <StatCard
              label="Ready to import"
              value={formatNumber(preview.summary.accepted)}
              hint="Passed validation"
              icon={CheckCircle2}
              tone="green"
            />
            <StatCard
              label="Rejected rows"
              value={formatNumber(preview.summary.rejected)}
              hint="Fix the listed errors and re-upload"
              icon={XCircle}
              tone="red"
            />
            <StatCard
              label="Duplicates"
              value={formatNumber(preview.summary.duplicates)}
              hint="Skipped to protect existing records"
              icon={AlertTriangle}
              tone="amber"
            />
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Preview · nothing saved yet</h3>
                <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <OriginBadge origin={preview.data_origin} />
                  <span>Source: {preview.source_name ?? "—"}</span>
                  <Badge tone="amber">Will import as unverified</Badge>
                </p>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={handleCommit}
                disabled={preview.summary.accepted === 0 || busy !== null}
              >
                {busy === "commit" ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Upload className="h-4 w-4" aria-hidden="true" />
                )}
                Import {formatNumber(preview.summary.accepted)} accepted row(s)
              </button>
            </div>

            {preview.rows.length === 0 ? (
              <p className="px-5 py-10 text-center text-sm text-slate-500">The file contains no data rows.</p>
            ) : (
              <div className="overflow-x-auto thin-scrollbar">
                <table className="min-w-full divide-y divide-slate-100 text-sm">
                  <thead>
                    <tr className="table-head">
                      <th className="px-4 py-3">Row</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Facility</th>
                      <th className="px-3 py-3">Category</th>
                      <th className="px-3 py-3">Location</th>
                      <th className="px-3 py-3">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 align-top">
                    {preview.rows.slice(0, MAX_PREVIEW_TABLE_ROWS).map((row) => (
                      <tr key={row.row_number} className={row.status === "valid" ? "" : "bg-slate-50/60"}>
                        <td className="px-4 py-3 text-xs font-semibold text-slate-500">#{row.row_number}</td>
                        <td className="px-3 py-3">{statusBadge(row.status)}</td>
                        <td className="max-w-[220px] px-3 py-3">
                          <p className="truncate font-medium text-slate-800">
                            {row.values?.facility_name ?? "—"}
                          </p>
                          <p className="text-xs text-slate-500">Capacity {formatNumber(row.values?.total_capacity)}</p>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-600">{row.values?.facility_type ?? "—"}</td>
                        <td className="px-3 py-3 text-xs text-slate-600">
                          {row.values ? `${row.values.city}, ${row.values.district}` : "—"}
                          <span className="block text-slate-400">{row.values?.state}</span>
                        </td>
                        <td className="max-w-[320px] px-3 py-3 text-xs">
                          {row.status === "error" ? (
                            <ul className="list-disc space-y-0.5 pl-4 text-red-700">
                              {row.errors.map((message) => (
                                <li key={message}>{message}</li>
                              ))}
                            </ul>
                          ) : row.status === "duplicate" ? (
                            <p className="text-amber-800">
                              {DUPLICATE_REASONS[row.duplicate_reason ?? ""] ?? "Duplicate facility"}
                              {row.duplicate_of !== null ? (
                                <>
                                  {" · "}
                                  <Link
                                    to={`/facilities/${row.duplicate_of}`}
                                    className="font-semibold underline"
                                    target="_blank"
                                    rel="noreferrer"
                                  >
                                    existing #{row.duplicate_of}
                                  </Link>
                                </>
                              ) : row.duplicate_of_name ? (
                                <> · {row.duplicate_of_name}</>
                              ) : null}
                            </p>
                          ) : (
                            <span className="text-emerald-700">Ready to import as unverified</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {preview.rows.length > MAX_PREVIEW_TABLE_ROWS ? (
              <p className="border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
                Showing the first {MAX_PREVIEW_TABLE_ROWS} of {formatNumber(preview.rows.length)} rows. The
                import still applies to the whole file.
              </p>
            ) : null}
          </div>
        </div>
      ) : null}

      {result ? (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Rows in file"
              value={formatNumber(result.summary.total)}
              hint={`${result.filename} · ${result.format.toUpperCase()}`}
              icon={FileSpreadsheet}
              tone="brand"
            />
            <StatCard
              label="Facilities created"
              value={formatNumber(result.created_ids.length)}
              hint="Stored as unverified"
              icon={CheckCircle2}
              tone="green"
            />
            <StatCard
              label="Rejected rows"
              value={formatNumber(result.summary.rejected)}
              hint="See the report below"
              icon={XCircle}
              tone="red"
            />
            <StatCard
              label="Duplicates skipped"
              value={formatNumber(result.summary.duplicates)}
              hint="Existing data left unchanged"
              icon={AlertTriangle}
              tone="amber"
            />
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Import result</h3>
                <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <OriginBadge origin={result.data_origin} />
                  <Badge tone="amber">Unverified</Badge>
                  <span>Source: {result.source_name ?? "—"}</span>
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {result.issues.length > 0 ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => downloadIssuesReport(`${result.filename}-import-issues.csv`, result.issues)}
                  >
                    <Download className="h-4 w-4" aria-hidden="true" />
                    Download issue report
                  </button>
                ) : null}
                <Link to="/admin/verify" className="btn-primary">
                  <BadgeCheck className="h-4 w-4" aria-hidden="true" />
                  Review imported facilities
                </Link>
              </div>
            </div>

            {result.issues.length === 0 ? (
              <div className="px-5 py-10 text-center">
                <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-600" aria-hidden="true" />
                <p className="mt-2 text-sm font-semibold text-slate-900">
                  All {formatNumber(result.summary.total)} row(s) were imported.
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  They remain unverified until an administrator reviews them.
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto thin-scrollbar">
                <table className="min-w-full divide-y divide-slate-100 text-sm">
                  <thead>
                    <tr className="table-head">
                      <th className="px-4 py-3">Row</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Facility</th>
                      <th className="px-3 py-3">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 align-top">
                    {result.issues.map((issue) => (
                      <tr key={`${issue.status}-${issue.row_number}`}>
                        <td className="px-4 py-3 text-xs font-semibold text-slate-500">#{issue.row_number}</td>
                        <td className="px-3 py-3">{issueBadge(issue.status)}</td>
                        <td className="max-w-[220px] px-3 py-3 text-sm text-slate-800">
                          {issue.facility_name ?? "—"}
                        </td>
                        <td className="max-w-[420px] px-3 py-3 text-xs">
                          {issue.status === "duplicate" ? (
                            <p className="text-amber-800">
                              {DUPLICATE_REASONS[issue.duplicate_reason ?? ""] ?? "Duplicate facility"}
                              {issue.duplicate_of !== null ? (
                                <>
                                  {" · "}
                                  <Link
                                    to={`/facilities/${issue.duplicate_of}`}
                                    className="font-semibold underline"
                                    target="_blank"
                                    rel="noreferrer"
                                  >
                                    existing #{issue.duplicate_of}
                                  </Link>
                                </>
                              ) : issue.duplicate_of_name ? (
                                <> · {issue.duplicate_of_name}</>
                              ) : null}
                            </p>
                          ) : (
                            <ul className="list-disc space-y-0.5 pl-4 text-red-700">
                              {issue.errors.map((message) => (
                                <li key={message}>{message}</li>
                              ))}
                            </ul>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="border-t border-slate-100 px-5 py-3">
              <button type="button" className="btn-secondary" onClick={handleReset}>
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Import another file
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
