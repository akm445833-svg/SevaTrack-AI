import { useState, type FormEvent } from "react";
import { CheckCircle2, Loader2, ShieldCheck, Upload, XCircle } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { extractErrorMessage } from "@/services/api";
import {
  commitDoctorImport,
  createDoctor,
  createHospitalProfile,
  createOPDSchedule,
  createSpecialization,
  getHealthcareMeta,
  listDoctors,
  listHospitals,
  previewDoctorImport,
  verifyDoctor,
  verifyHospital,
} from "@/services/healthcareService";
import type { DoctorPayload, HospitalProfilePayload } from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";

const EMPTY_DOCTOR: DoctorPayload = { full_name: "", specialization_id: null, registration_number: "", registration_council: "", qualifications: "", experience_years: null, source_url: null, data_source_id: null };
const EMPTY_HOSPITAL: HospitalProfilePayload = { facility_id: 0, hospital_type: "", beds_total: null, beds_available: null, emergency_services: false, blood_bank: false, source_url: null, data_source_id: null };
const EMPTY_OPD = { doctor_id: 0, hospital_id: 0, day_of_week: 0, start_time: "09:00", end_time: "13:00", room: "", source_url: null };

export function AdminHealthcarePage() {
  const [tab, setTab] = useState<"review" | "create" | "import">("review");
  const [notice, setNotice] = useState<{ tone: "success" | "warning"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [doctor, setDoctor] = useState(EMPTY_DOCTOR);
  const [hospital, setHospital] = useState(EMPTY_HOSPITAL);
  const [opd, setOpd] = useState(EMPTY_OPD);
  const [specialization, setSpecialization] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Awaited<ReturnType<typeof previewDoctorImport>> | null>(null);
  const meta = useFetch(getHealthcareMeta, []);
  const hospitals = useFetch(() => listHospitals({ page_size: 20, verification_status: "unverified" }), []);
  const doctors = useFetch(() => listDoctors({ page_size: 20, verification_status: "unverified" }), []);

  const refresh = () => { hospitals.refetch(); doctors.refetch(); meta.refetch(); };
  const run = async (action: () => Promise<unknown>, success: string) => {
    setBusy(true); setNotice(null);
    try { await action(); setNotice({ tone: "success", text: success }); refresh(); }
    catch (error) { setNotice({ tone: "warning", text: extractErrorMessage(error) }); }
    finally { setBusy(false); }
  };
  const submitDoctor = (event: FormEvent) => {
    event.preventDefault();
    void run(() => createDoctor({ ...doctor, full_name: doctor.full_name.trim() }), "Doctor record created as unverified.");
  };
  const submitHospital = (event: FormEvent) => {
    event.preventDefault();
    void run(() => createHospitalProfile({ ...hospital, facility_id: Number(hospital.facility_id) }), "Hospital profile created as unverified.");
  };
  const submitOPD = (event: FormEvent) => {
    event.preventDefault();
    void run(() => createOPDSchedule({ ...opd, day_of_week: Number(opd.day_of_week), doctor_id: Number(opd.doctor_id), hospital_id: Number(opd.hospital_id), start_time: `${opd.start_time}:00`, end_time: `${opd.end_time}:00` }), "OPD schedule saved.");
  };
  const handlePreview = async () => {
    if (!file) return;
    await run(async () => { const result = await previewDoctorImport(file); setPreview(result); }, "Import preview is ready. Review issues before committing.");
  };
  const handleCommit = async () => {
    if (!file) return;
    await run(async () => { await commitDoctorImport(file); setPreview(null); setFile(null); }, "Doctor CSV committed with duplicate checks.");
  };

  return (
    <div className="container-page py-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div><p className="eyebrow">Administrator workspace</p><h1 className="page-title mt-1">Healthcare administration</h1><p className="mt-2 max-w-2xl text-sm text-slate-600">Create profiles, review imported records, and manage doctor schedules. OpenStreetMap profiles remain unverified until evidence is reviewed.</p></div>
        <button className="btn-secondary" onClick={refresh}><ShieldCheck className="h-4 w-4" />Refresh</button>
      </div>
      <div className="mt-6 flex gap-2 overflow-x-auto" role="tablist">
        {([["review", "Verification queue"], ["create", "Create records"], ["import", "CSV import"]] as const).map(([value, label]) => <button key={value} role="tab" aria-selected={tab === value} className={tab === value ? "btn-primary" : "btn-secondary"} onClick={() => setTab(value)}>{label}</button>)}
      </div>
      {notice ? <div className="mt-5"><InlineNotice tone={notice.tone}>{notice.text}</InlineNotice></div> : null}
      {tab === "review" ? <div className="mt-6 grid gap-6 lg:grid-cols-2">
        {[{ title: "Hospitals", data: hospitals.data?.items ?? [], loading: hospitals.loading, error: hospitals.error, verify: verifyHospital, name: "facility_name", path: "hospitals" as const }, { title: "Doctors", data: doctors.data?.items ?? [], loading: doctors.loading, error: doctors.error, verify: verifyDoctor, name: "full_name", path: "doctors" as const }].map((section) => <section className="card-pad" key={section.title}>
          <div className="flex items-center justify-between"><h2 className="section-title">{section.title}</h2><Badge tone="amber">{section.data.length} shown</Badge></div>
          {section.loading ? <Spinner /> : section.error ? <ErrorState message={section.error} onRetry={section.path === "hospitals" ? hospitals.refetch : doctors.refetch} /> : section.data.length === 0 ? <EmptyState title="No unverified records" description="Imported and manually created profiles appear here." /> : <div className="mt-4 divide-y">{section.data.map((item) => <div className="flex flex-wrap items-center justify-between gap-3 py-3" key={item.id}>
            <div><p className="font-medium text-slate-900">{item[section.name as keyof typeof item] as string}</p><p className="text-xs text-slate-500">ID {item.id} · {item.data_origin}</p></div>
            <div className="flex gap-2"><button disabled={busy} className="btn-secondary text-emerald-700" onClick={() => void run(() => section.verify(item.id, "verify", ""), "Record verified.")}><CheckCircle2 className="h-4 w-4" />Verify</button><button disabled={busy} className="btn-secondary text-red-700" onClick={() => { const note = window.prompt("Reason for rejection"); if (note) void run(() => section.verify(item.id, "reject", note), "Record rejected."); }}><XCircle className="h-4 w-4" />Reject</button></div>
          </div>)}</div>}
        </section>)}
      </div> : tab === "create" ? <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <form className="card-pad space-y-4" onSubmit={submitDoctor}><h2 className="section-title">Doctor profile</h2>
          <label className="field-label">Full name<input required className="field" value={doctor.full_name} onChange={(e) => setDoctor({ ...doctor, full_name: e.target.value })} /></label>
          <label className="field-label">Specialization<select className="field" value={doctor.specialization_id ?? ""} onChange={(e) => setDoctor({ ...doctor, specialization_id: e.target.value ? Number(e.target.value) : null })}><option value="">Not specified</option>{meta.data?.specializations.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label className="field-label">Registration number<input className="field" value={doctor.registration_number ?? ""} onChange={(e) => setDoctor({ ...doctor, registration_number: e.target.value })} /></label>
          <label className="field-label">Qualifications<input className="field" value={doctor.qualifications ?? ""} onChange={(e) => setDoctor({ ...doctor, qualifications: e.target.value })} /></label>
          <label className="field-label">Experience (years)<input type="number" min="0" className="field" value={doctor.experience_years ?? ""} onChange={(e) => setDoctor({ ...doctor, experience_years: e.target.value ? Number(e.target.value) : null })} /></label>
          <label className="field-label">Evidence URL<input type="url" className="field" value={doctor.source_url ?? ""} onChange={(e) => setDoctor({ ...doctor, source_url: e.target.value || null })} /></label>
          <button disabled={busy} className="btn-primary">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}Create doctor</button>
        </form>
        <div className="space-y-6"><form className="card-pad space-y-4" onSubmit={submitHospital}><h2 className="section-title">Hospital profile</h2>
          <label className="field-label">Facility ID<input required type="number" min="1" className="field" value={hospital.facility_id || ""} onChange={(e) => setHospital({ ...hospital, facility_id: Number(e.target.value) })} /></label>
          <label className="field-label">Hospital type<input className="field" value={hospital.hospital_type ?? ""} onChange={(e) => setHospital({ ...hospital, hospital_type: e.target.value })} /></label>
          <div className="grid grid-cols-2 gap-3"><label className="field-label">Total beds<input type="number" min="0" className="field" value={hospital.beds_total ?? ""} onChange={(e) => setHospital({ ...hospital, beds_total: e.target.value ? Number(e.target.value) : null })} /></label><label className="field-label">Available beds<input type="number" min="0" className="field" value={hospital.beds_available ?? ""} onChange={(e) => setHospital({ ...hospital, beds_available: e.target.value ? Number(e.target.value) : null })} /></label></div>
          <label className="flex gap-2 text-sm"><input type="checkbox" checked={hospital.emergency_services ?? false} onChange={(e) => setHospital({ ...hospital, emergency_services: e.target.checked })} />Emergency services</label>
          <button disabled={busy} className="btn-primary">Create hospital profile</button>
        </form>
        <form className="card-pad space-y-4" onSubmit={submitOPD}><h2 className="section-title">OPD schedule</h2><div className="grid grid-cols-2 gap-3"><label className="field-label">Doctor ID<input required type="number" min="1" className="field" value={opd.doctor_id || ""} onChange={(e) => setOpd({ ...opd, doctor_id: Number(e.target.value) })} /></label><label className="field-label">Hospital ID<input required type="number" min="1" className="field" value={opd.hospital_id || ""} onChange={(e) => setOpd({ ...opd, hospital_id: Number(e.target.value) })} /></label></div><label className="field-label">Day (0=Monday, 6=Sunday)<input required type="number" min="0" max="6" className="field" value={opd.day_of_week} onChange={(e) => setOpd({ ...opd, day_of_week: Number(e.target.value) })} /></label><div className="grid grid-cols-2 gap-3"><label className="field-label">Start<input required type="time" className="field" value={opd.start_time} onChange={(e) => setOpd({ ...opd, start_time: e.target.value })} /></label><label className="field-label">End<input required type="time" className="field" value={opd.end_time} onChange={(e) => setOpd({ ...opd, end_time: e.target.value })} /></label></div><button disabled={busy} className="btn-primary">Save schedule</button></form>
        <form className="card-pad space-y-3" onSubmit={(e) => { e.preventDefault(); void run(() => createSpecialization({ name: specialization.trim() }), "Specialization created."); }}><h2 className="section-title">Specialization</h2><input required className="field" value={specialization} onChange={(e) => setSpecialization(e.target.value)} placeholder="e.g. Cardiology" /><button disabled={busy} className="btn-secondary">Add specialization</button></form></div>
      </div> : <div className="card-pad mt-6 max-w-3xl"><h2 className="section-title">Doctor CSV import</h2><p className="mt-2 text-sm text-slate-600">Preview checks malformed rows and duplicates before any record is stored. Imported doctors are unverified.</p><input className="mt-5 block w-full text-sm" type="file" accept=".csv,text/csv" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); }} /><button disabled={!file || busy} className="btn-secondary mt-4" onClick={() => void handlePreview()}><Upload className="h-4 w-4" />Preview CSV</button>{preview ? <div className="mt-5"><InlineNotice>{Object.entries(preview.summary).map(([key, value]) => `${key}: ${value}`).join(" · ")}</InlineNotice>{preview.issues?.length ? <ul className="mt-3 text-sm text-amber-800">{preview.issues.map((issue, i) => <li key={i}>Row {issue.row_number}: {issue.errors.join("; ")}</li>)}</ul> : null}<button disabled={busy} className="btn-primary mt-4" onClick={() => void handleCommit()}>Commit reviewed CSV</button></div> : null}</div>}
    </div>
  );
}
