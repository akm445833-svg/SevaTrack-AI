import { useState } from "react";
import { BusFront, FileCheck2, TrainFront, Upload } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { extractErrorMessage } from "@/services/api";
import { listDataSources } from "@/services/adminSourcesService";
import { commitGTFS, commitRailway, getTransportMeta, previewGTFS, previewRailway } from "@/services/transportService";
import type { GTFSImportPreview, RailwayImportPreview } from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";

export function AdminTransportPage() {
  const [tab, setTab] = useState<"gtfs" | "railway">("gtfs");
  const [sourceId, setSourceId] = useState<number | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<GTFSImportPreview | RailwayImportPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "warning"; text: string } | null>(null);
  const sources = useFetch(listDataSources, []);
  const meta = useFetch(getTransportMeta, []);

  const run = async (action: () => Promise<unknown>, success: string) => {
    setBusy(true); setNotice(null);
    try { await action(); setNotice({ tone: "success", text: success }); meta.refetch(); sources.refetch(); }
    catch (error) { setNotice({ tone: "warning", text: extractErrorMessage(error) }); }
    finally { setBusy(false); }
  };
  const handlePreview = async () => {
    if (!file || !sourceId) return;
    await run(async () => { setPreview(tab === "gtfs" ? await previewGTFS(sourceId, file) : await previewRailway(sourceId, file)); }, "Preview complete. Check every issue before committing.");
  };
  const handleCommit = async () => {
    if (!file || !sourceId) return;
    await run(async () => {
      const result = tab === "gtfs" ? await commitGTFS(sourceId, file) : await commitRailway(sourceId, file);
      const counts = Object.entries(result.summary).filter(([key]) => key.startsWith("created_")).map(([key, value]) => `${key.replace("created_", "").replaceAll("_", " ")}: ${value}`).join(" · ");
      setNotice({ tone: "success", text: counts || "Import committed." }); setPreview(null); setFile(null);
    }, "Import committed.");
  };

  return (
    <div className="container-page py-8">
      <div className="flex flex-wrap items-start justify-between gap-4"><div><p className="eyebrow">Administrator workspace</p><h1 className="page-title mt-1">Transport data administration</h1><p className="mt-2 max-w-2xl text-sm text-slate-600">Import authorized GTFS schedules or railway CSV files. Route identity and stop order come from the source; no timetables or live positions are invented.</p></div><button className="btn-secondary" onClick={() => { sources.refetch(); meta.refetch(); }}>Refresh</button></div>
      {meta.data ? <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[
        ["Bus routes", meta.data.bus_routes, BusFront], ["Bus stops", meta.data.bus_stops, BusFront], ["Metro stations", meta.data.metro_stations, TrainFront], ["Railway stations", meta.data.railway_stations, TrainFront],
      ].map(([label, value, Icon]) => { const Component = Icon as typeof BusFront; return <div className="stat-card" key={String(label)}><Component className="h-5 w-5 text-brand-600" /><p className="mt-3 text-sm text-slate-600">{label as string}</p><p className="mt-1 text-2xl font-bold">{value as number}</p></div>; })}</div> : null}
      <div className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><strong>Live status:</strong> {meta.data?.live.message ?? "Checking authorized feed configuration…"}</div>
      <div className="mt-6 flex gap-2" role="tablist"><button role="tab" aria-selected={tab === "gtfs"} className={tab === "gtfs" ? "btn-primary" : "btn-secondary"} onClick={() => { setTab("gtfs"); setPreview(null); setFile(null); }}><BusFront className="h-4 w-4" />GTFS schedules</button><button role="tab" aria-selected={tab === "railway"} className={tab === "railway" ? "btn-primary" : "btn-secondary"} onClick={() => { setTab("railway"); setPreview(null); setFile(null); }}><TrainFront className="h-4 w-4" />Railway CSV</button></div>
      {notice ? <div className="mt-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div> : null}
      <div className="mt-5 grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <section className="card-pad"><h2 className="section-title">{tab === "gtfs" ? "Upload GTFS ZIP" : "Upload railway CSV"}</h2><p className="mt-2 text-sm text-slate-600">Select the registered source that grants permission to use this dataset.</p>
          {sources.loading ? <Spinner /> : sources.error ? <ErrorState message={sources.error} onRetry={sources.refetch} /> : sources.data?.length ? <><label className="field-label mt-5">Authorized data source<select className="field" value={sourceId ?? ""} onChange={(e) => { setSourceId(e.target.value ? Number(e.target.value) : null); setPreview(null); }}><option value="">Select source</option>{sources.data.map((source) => <option key={source.id} value={source.id}>{source.name} · {source.provider}</option>)}</select></label><label className="field-label mt-4">File<input className="block w-full text-sm" type="file" accept={tab === "gtfs" ? ".zip,application/zip" : ".csv,text/csv"} onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); }} /></label><button disabled={!file || !sourceId || busy} className="btn-secondary mt-4" onClick={() => void handlePreview()}><Upload className="h-4 w-4" />Preview import</button></> : <EmptyState title="No data sources registered" description="Create an authorized source in Data Sources before importing schedules." />}
        </section>
        <section className="card-pad"><div className="flex items-center justify-between"><h2 className="section-title">Import preview</h2>{preview ? <Badge tone={preview.issues.length ? "amber" : "green"}>{preview.issues.length} issues</Badge> : null}</div>
          {busy ? <Spinner label="Validating source file…" /> : !preview ? <EmptyState title="No preview yet" description="Validation results and source-file details will appear here." /> : <div className="mt-4"><InlineNotice tone={preview.issues.length ? "warning" : "success"}>{Object.entries(preview.summary).map(([key, value]) => `${key}: ${value}`).join(" · ")}</InlineNotice>{"files" in preview ? <p className="mt-3 text-xs text-slate-500">Files: {preview.files.join(", ")}</p> : null}{preview.issues.length ? <div className="mt-4 max-h-72 overflow-auto rounded-lg border"><table className="w-full text-left text-xs"><thead className="bg-slate-50"><tr><th className="p-3">Row</th><th className="p-3">Status</th><th className="p-3">Issues</th></tr></thead><tbody>{preview.issues.map((issue, index) => <tr key={index} className="border-t"><td className="p-3">{issue.row_number ?? "—"}</td><td className="p-3">{issue.status ?? "error"}</td><td className="p-3">{issue.errors.join("; ")}</td></tr>)}</tbody></table></div> : null}<button disabled={busy} className="btn-primary mt-5" onClick={() => void handleCommit()}><FileCheck2 className="h-4 w-4" />Commit reviewed import</button></div>}
        </section>
      </div>
    </div>
  );
}
