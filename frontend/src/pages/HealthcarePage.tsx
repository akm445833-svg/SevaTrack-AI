import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BadgeCheck,
  BedDouble,
  Building2,
  CalendarDays,
  ChevronRight,
  Droplets,
  Globe,
  HeartPulse,
  Mail,
  MapPin,
  Phone,
  RefreshCw,
  Search,
  Siren,
  Stethoscope,
  X,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import {
  getDoctor,
  getHospital,
  getHealthcareMeta,
  listDoctors,
  listHospitals,
} from "@/services/healthcareService";
import type { Doctor, Hospital, OPDSchedule } from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { ProvenanceBadges } from "@/components/Provenance";
import { Pagination } from "@/components/Pagination";
import { formatDate, formatDateTime, formatNumber, titleCase } from "@/utils/format";
import { safeExternalUrl } from "@/utils/url";

const PAGE_SIZE = 10;

const DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function sortSchedules(schedules: OPDSchedule[]): OPDSchedule[] {
  return [...schedules].sort(
    (a, b) =>
      DAY_ORDER.indexOf(a.day_name) - DAY_ORDER.indexOf(b.day_name) ||
      a.start_time.localeCompare(b.start_time),
  );
}

function OPDScheduleList({ schedules }: { schedules: OPDSchedule[] }) {
  if (schedules.length === 0) {
    return (
      <p className="text-xs text-slate-500">
        No published OPD timetable has been recorded for this doctor.
      </p>
    );
  }
  return (
    <ul className="space-y-1">
      {sortSchedules(schedules).map((schedule) => (
        <li key={schedule.id} className="flex flex-wrap items-center gap-x-2 text-xs text-slate-600">
          <span className="font-semibold text-slate-800">{schedule.day_name}</span>
          <span>
            {schedule.start_time}–{schedule.end_time}
          </span>
          {schedule.room ? <span className="text-slate-500">· {schedule.room}</span> : null}
          {schedule.last_verified_at ? (
            <span className="text-slate-400">· verified {formatDate(schedule.last_verified_at)}</span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function HospitalCard({ hospital }: { hospital: Hospital }) {
  const sourceUrl = safeExternalUrl(hospital.source_url);
  return (
    <article className="card-pad space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-base font-bold text-slate-900">{hospital.facility_name}</h3>
          <p className="text-xs text-slate-500">
            {titleCase(hospital.hospital_type)} hospital · {hospital.city}, {hospital.district},{" "}
            {hospital.state}
          </p>
        </div>
        <ProvenanceBadges origin={hospital.data_origin} status={hospital.verification_status} />
      </div>

      {hospital.description ? (
        <p className="text-sm text-slate-600">{hospital.description}</p>
      ) : null}

      <div className="flex flex-wrap gap-1.5">
        {hospital.emergency_services ? (
          <Badge tone="red">
            <Siren className="h-3 w-3" aria-hidden="true" /> Emergency services
          </Badge>
        ) : null}
        {hospital.blood_bank ? (
          <Badge tone="amber">
            <Droplets className="h-3 w-3" aria-hidden="true" /> Blood bank
          </Badge>
        ) : null}
        {hospital.accreditation ? <Badge tone="sky">{hospital.accreditation}</Badge> : null}
        {hospital.distance_km !== null ? (
          <Badge tone="slate">{hospital.distance_km.toFixed(1)} km away</Badge>
        ) : null}
      </div>

      <dl className="grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
        <div>
          <dt className="font-semibold text-slate-800">Beds</dt>
          <dd>
            {hospital.beds_total === null && hospital.beds_available === null
              ? "No bed count has been published. Live bed availability is not configured."
              : `${formatNumber(hospital.beds_total)} total${
                  hospital.beds_available !== null
                    ? ` · ${formatNumber(hospital.beds_available)} available`
                    : ""
                }${hospital.beds_reported_at ? ` · reported ${formatDateTime(hospital.beds_reported_at)}` : ""}`}
          </dd>
        </div>
        <div>
          <dt className="font-semibold text-slate-800">Doctors on record</dt>
          <dd>{formatNumber(hospital.doctor_count)}</dd>
        </div>
      </dl>

      {hospital.departments.length > 0 ? (
        <div>
          <p className="text-xs font-semibold text-slate-800">Departments</p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {hospital.departments.map((department) => (
              <Badge key={department.id} tone="slate">
                {department.name}
              </Badge>
            ))}
          </div>
        </div>
      ) : null}

      {hospital.doctors.length > 0 ? (
        <div>
          <p className="text-xs font-semibold text-slate-800">Doctors at this hospital</p>
          <ul className="mt-1 space-y-1">
            {hospital.doctors.map((doctor) => (
              <li key={doctor.id} className="text-xs text-slate-600">
                <span className="font-medium text-slate-800">{doctor.doctor_name}</span>
                {doctor.role ? ` · ${doctor.role}` : ""}
                {doctor.department_name ? ` · ${doctor.department_name}` : ""}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {hospital.opd_schedules.length > 0 ? (
        <div>
          <p className="flex items-center gap-1 text-xs font-semibold text-slate-800">
            <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
            Published OPD timetable
          </p>
          <div className="mt-1">
            <OPDScheduleList schedules={hospital.opd_schedules} />
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2">
        <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
          {sourceUrl ? (
            <a
              href={sourceUrl}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1 hover:text-brand-700"
            >
              <Globe className="h-3 w-3" aria-hidden="true" />
              Source record
            </a>
          ) : null}
          {hospital.data_source_name ? <span>Source: {hospital.data_source_name}</span> : null}
        </div>
        <a
          href={`/facilities/${hospital.facility_id}`}
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"
        >
          Operator profile
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </a>
      </div>

      {hospital.contact_phone || hospital.contact_email || hospital.contact_website ? (
        <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
          {hospital.contact_phone ? (
            <span className="inline-flex items-center gap-1">
              <Phone className="h-3 w-3" aria-hidden="true" />
              {hospital.contact_phone}
            </span>
          ) : null}
          {hospital.contact_email ? (
            <span className="inline-flex items-center gap-1">
              <Mail className="h-3 w-3" aria-hidden="true" />
              {hospital.contact_email}
            </span>
          ) : null}
          {hospital.contact_website ? (
            <a
              href={hospital.contact_website}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1 hover:text-brand-700"
            >
              <Globe className="h-3 w-3" aria-hidden="true" />
              Website
            </a>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

function DoctorCard({ doctor }: { doctor: Doctor }) {
  return (
    <article className="card-pad space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="flex items-center gap-1.5 text-base font-bold text-slate-900">
            <Stethoscope className="h-4 w-4 text-brand-600" aria-hidden="true" />
            {doctor.full_name}
          </h3>
          <p className="text-xs text-slate-500">
            {doctor.specialization ?? "Specialisation not recorded"}
            {doctor.qualifications ? ` · ${doctor.qualifications}` : ""}
          </p>
        </div>
        <ProvenanceBadges origin={doctor.data_origin} status={doctor.verification_status} />
      </div>

      <dl className="grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
        <div>
          <dt className="font-semibold text-slate-800">Registration number</dt>
          <dd>{doctor.registration_number ?? "Not published"}</dd>
        </div>
        <div>
          <dt className="font-semibold text-slate-800">Council</dt>
          <dd>{doctor.registration_council ?? "Not published"}</dd>
        </div>
        <div>
          <dt className="font-semibold text-slate-800">Experience</dt>
          <dd>{doctor.experience_years !== null ? `${doctor.experience_years} years` : "Not published"}</dd>
        </div>
        <div>
          <dt className="font-semibold text-slate-800">Last verified</dt>
          <dd>{doctor.last_verified_at ? formatDateTime(doctor.last_verified_at) : "Not verified"}</dd>
        </div>
      </dl>

      {doctor.affiliations.length > 0 ? (
        <div>
          <p className="text-xs font-semibold text-slate-800">Affiliations</p>
          <ul className="mt-1 space-y-1">
            {doctor.affiliations.map((affiliation) => (
              <li key={affiliation.id} className="flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
                <Building2 className="h-3 w-3 shrink-0" aria-hidden="true" />
                <span className="font-medium text-slate-800">
                  {affiliation.hospital_name ?? `Hospital #${affiliation.hospital_id}`}
                </span>
                {affiliation.role ? <span>· {affiliation.role}</span> : null}
                {affiliation.is_primary ? <Badge tone="brand">Primary</Badge> : null}
                {affiliation.verified ? (
                  <Badge tone="green">
                    <BadgeCheck className="h-3 w-3" aria-hidden="true" /> Affiliation verified
                  </Badge>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {doctor.opd_schedules.length > 0 ? (
        <div>
          <p className="flex items-center gap-1 text-xs font-semibold text-slate-800">
            <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
            Published OPD timetable
          </p>
          <div className="mt-1">
            <OPDScheduleList schedules={doctor.opd_schedules} />
          </div>
        </div>
      ) : null}
    </article>
  );
}

function HospitalDetailPanel({ hospitalId, onClose }: { hospitalId: number; onClose: () => void }) {
  const hospital = useFetch(() => getHospital(hospitalId), [hospitalId]);
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <HeartPulse className="h-4 w-4 text-brand-600" aria-hidden="true" />
          Hospital profile #{hospitalId}
        </h2>
        <button type="button" className="btn-ghost px-2 py-1" onClick={onClose} aria-label="Close hospital">
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      {hospital.loading ? (
        <Spinner label="Loading hospital profile…" />
      ) : hospital.error ? (
        <ErrorState message={hospital.error} onRetry={hospital.refetch} />
      ) : hospital.data ? (
        <HospitalCard hospital={hospital.data} />
      ) : null}
    </div>
  );
}

function DoctorDetailPanel({ doctorId, onClose }: { doctorId: number; onClose: () => void }) {
  const doctor = useFetch(() => getDoctor(doctorId), [doctorId]);
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Stethoscope className="h-4 w-4 text-brand-600" aria-hidden="true" />
          Doctor profile #{doctorId}
        </h2>
        <button type="button" className="btn-ghost px-2 py-1" onClick={onClose} aria-label="Close doctor">
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      {doctor.loading ? (
        <Spinner label="Loading doctor profile…" />
      ) : doctor.error ? (
        <ErrorState message={doctor.error} onRetry={doctor.refetch} />
      ) : doctor.data ? (
        <DoctorCard doctor={doctor.data} />
      ) : null}
    </div>
  );
}

export function HealthcarePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get("tab") === "doctors" ? "doctors" : "hospitals";
  const hospitalId = Number(searchParams.get("hospital") ?? 0);
  const doctorId = Number(searchParams.get("doctor") ?? 0);

  const meta = useFetch(() => getHealthcareMeta(), []);
  const [search, setSearch] = useSearchInput(searchParams, setSearchParams);
  const debounced = useDebounce(search, 350);
  const page = Math.max(1, Number(searchParams.get("page") ?? 1));
  const state = searchParams.get("state") ?? "";
  const specializationId = Number(searchParams.get("specialization") ?? 0);

  const hospitals = useFetch(
    () =>
      listHospitals({
        page,
        page_size: PAGE_SIZE,
        search: debounced || undefined,
        state: state || undefined,
      }),
    [page, debounced, state, tab],
    { enabled: tab === "hospitals" },
  );
  const doctors = useFetch(
    () =>
      listDoctors({
        page,
        page_size: PAGE_SIZE,
        search: debounced || undefined,
        specialization_id: specializationId || undefined,
      }),
    [page, debounced, specializationId, tab],
    { enabled: tab === "doctors" },
  );

  const setTab = (next: "hospitals" | "doctors") => {
    const params = new URLSearchParams(searchParams);
    params.set("tab", next);
    params.delete("page");
    params.delete("hospital");
    params.delete("doctor");
    params.delete("specialization");
    setSearchParams(params, { replace: true });
  };

  const setPage = (next: number) => {
    const params = new URLSearchParams(searchParams);
    params.set("page", String(next));
    setSearchParams(params, { replace: true });
  };

  const states = useMemo(() => {
    const values = new Set<string>();
    (hospitals.data?.items ?? []).forEach((item) => values.add(item.state));
    return Array.from(values).sort();
  }, [hospitals.data]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Hospitals, doctors and published OPD timetables with explicit provenance labels.
          </p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <HeartPulse className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Healthcare directory
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
          <Badge tone="brand">{formatNumber(meta.data?.total_hospitals ?? 0)} hospitals</Badge>
          <Badge tone="sky">{formatNumber(meta.data?.total_doctors ?? 0)} doctors</Badge>
          <Badge tone="green">
            {formatNumber(meta.data?.verified_doctors ?? 0)} doctors verified
          </Badge>
        </div>
      </div>

      {meta.data ? (
        <div className="space-y-2">
          <InlineNotice tone="info">{meta.data.opd_disclaimer}</InlineNotice>
          <InlineNotice tone="warning">{meta.data.live_availability_message}</InlineNotice>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1.5">
        {[
          { key: "hospitals" as const, label: "Hospitals", icon: Building2 },
          { key: "doctors" as const, label: "Doctors", icon: Stethoscope },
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

      <div className="card-pad flex flex-wrap items-end gap-3">
        <div className="min-w-[220px] flex-1">
          <label htmlFor="healthcare-search" className="label">
            Search
          </label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="healthcare-search"
              type="search"
              className="input pl-9"
              placeholder={
                tab === "hospitals" ? "Hospital, city or district…" : "Doctor, specialisation or registration…"
              }
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>
        {tab === "hospitals" && states.length > 0 ? (
          <div>
            <label htmlFor="healthcare-state" className="label">
              State
            </label>
            <select
              id="healthcare-state"
              className="input w-52"
              value={state}
              onChange={(event) => {
                const params = new URLSearchParams(searchParams);
                if (event.target.value) params.set("state", event.target.value);
                else params.delete("state");
                params.delete("page");
                setSearchParams(params, { replace: true });
              }}
            >
              <option value="">All states</option>
              {states.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
        ) : null}
        {tab === "doctors" ? (
          <div>
            <label htmlFor="healthcare-specialization" className="label">
              Specialisation
            </label>
            <select
              id="healthcare-specialization"
              className="input w-56"
              value={specializationId || ""}
              onChange={(event) => {
                const params = new URLSearchParams(searchParams);
                if (event.target.value) params.set("specialization", event.target.value);
                else params.delete("specialization");
                params.delete("page");
                setSearchParams(params, { replace: true });
              }}
            >
              <option value="">All specialisations</option>
              {(meta.data?.specializations ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} ({item.doctor_count})
                </option>
              ))}
            </select>
          </div>
        ) : null}
        <button
          type="button"
          className="btn-secondary"
          onClick={() => (tab === "hospitals" ? hospitals.refetch() : doctors.refetch())}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh
        </button>
      </div>

      {hospitalId > 0 ? (
        <HospitalDetailPanel
          hospitalId={hospitalId}
          onClose={() => {
            const params = new URLSearchParams(searchParams);
            params.delete("hospital");
            setSearchParams(params, { replace: true });
          }}
        />
      ) : null}

      {doctorId > 0 ? (
        <DoctorDetailPanel
          doctorId={doctorId}
          onClose={() => {
            const params = new URLSearchParams(searchParams);
            params.delete("doctor");
            setSearchParams(params, { replace: true });
          }}
        />
      ) : null}

      {tab === "hospitals" ? (
        hospitals.loading ? (
          <Spinner label="Loading hospitals…" />
        ) : hospitals.error ? (
          <ErrorState message={hospitals.error} onRetry={hospitals.refetch} />
        ) : (hospitals.data?.items.length ?? 0) === 0 ? (
          <div className="card-pad">
            <EmptyState
              title="No hospital profiles yet"
              description="Hospital profiles appear after an administrator links a facility and publishes its details. Imported facilities keep their source and verification labels."
            />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-2">
              {hospitals.data?.items.map((hospital) => (
                <HospitalCard key={hospital.id} hospital={hospital} />
              ))}
            </div>
            <Pagination
              page={hospitals.data?.page ?? 1}
              pages={hospitals.data?.pages ?? 1}
              total={hospitals.data?.total}
              onPageChange={setPage}
            />
          </div>
        )
      ) : doctors.loading ? (
        <Spinner label="Loading doctors…" />
      ) : doctors.error ? (
        <ErrorState message={doctors.error} onRetry={doctors.refetch} />
      ) : (doctors.data?.items.length ?? 0) === 0 ? (
        <div className="card-pad">
          <EmptyState
            title="No doctor records yet"
            description="Doctor records are added by administrators or imported from an authorised source. Unverified records are never shown as confirmed practitioners."
          />
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            {doctors.data?.items.map((doctor) => (
              <DoctorCard key={doctor.id} doctor={doctor} />
            ))}
          </div>
          <Pagination
            page={doctors.data?.page ?? 1}
            pages={doctors.data?.pages ?? 1}
            total={doctors.data?.total}
            onPageChange={setPage}
          />
        </div>
      )}

      <p className="flex items-center gap-2 text-xs text-slate-500">
        <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
        Healthcare records keep their data origin and verification status. Timetables are published
        information, not live availability.
        <BedDouble className="hidden" aria-hidden="true" />
      </p>
    </div>
  );
}

function useSearchInput(
  searchParams: URLSearchParams,
  setSearchParams: (params: URLSearchParams, options?: { replace?: boolean }) => void,
) {
  const value = searchParams.get("q") ?? "";
  const setValue = (next: string) => {
    const params = new URLSearchParams(searchParams);
    if (next) params.set("q", next);
    else params.delete("q");
    params.delete("page");
    setSearchParams(params, { replace: true });
  };
  return [value, setValue] as const;
}
