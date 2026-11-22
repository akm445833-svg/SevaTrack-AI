import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Brain,
  CheckCircle2,
  Database,
  Gauge,
  MapPin,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { getDashboardSummary } from "@/services/dashboardService";
import { CategoryDonut } from "@/charts/DistributionChart";
import { StatCard } from "@/components/StatCard";
import { Spinner } from "@/components/Feedback";
import { ProvenanceBadge } from "@/components/Provenance";
import { formatDecimal, formatNumber, formatPercent } from "@/utils/format";
import { useAuth } from "@/context/AuthContext";

const FEATURES = [
  {
    icon: TrendingUp,
    title: "Availability forecasting",
    body: "Logistic Regression, Random Forest and XGBoost models estimate the probability a facility will be operational on a target day.",
  },
  {
    icon: Gauge,
    title: "Reliability scoring",
    body: "A transparent 0–100 score blending historical uptime, service continuity, maintenance performance and complaint resolution.",
  },
  {
    icon: AlertTriangle,
    title: "Failure-risk early warning",
    body: "Predicts the probability of a service interruption in the next seven days, with the contributing factors behind each risk.",
  },
  {
    icon: Brain,
    title: "Anomaly detection",
    body: "Isolation Forest flags unusual operational patterns — sudden downtime spikes, missing telemetry or odd utilisation.",
  },
  {
    icon: Database,
    title: "Data quality transparency",
    body: "Every prediction reports data completeness, freshness and a quality score. Insufficient history means no fabricated prediction.",
  },
  {
    icon: MapPin,
    title: "Interactive India map",
    body: "Explore predicted availability and risk across states, districts and facility categories on an OpenStreetMap layer.",
  },
];

const STEPS = [
  {
    title: "Operational data intake",
    body: "Daily operational records, maintenance logs and citizen complaints are collected per facility.",
  },
  {
    title: "Feature engineering",
    body: "Leak-free rolling windows summarise uptime, downtime, maintenance frequency and complaint resolution up to the forecast date.",
  },
  {
    title: "Prediction & explanation",
    body: "Models produce availability, reliability and failure-risk outputs with confidence, data quality and contributing factors.",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const summary = useFetch(() => getDashboardSummary(), []);

  return (
    <div>
      <section className="relative overflow-hidden border-b border-slate-200 bg-gradient-to-br from-white via-brand-50 to-emerald-50">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              "linear-gradient(to right, #dbeafe 1px, transparent 1px), linear-gradient(to bottom, #dbeafe 1px, transparent 1px)",
            backgroundSize: "48px 48px",
            maskImage: "radial-gradient(ellipse at center, black 30%, transparent 75%)",
          }}
          aria-hidden="true"
        />
        <div className="container-page relative grid items-center gap-12 py-16 lg:grid-cols-2 lg:py-24">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/80 px-3 py-1 text-xs font-semibold text-brand-800 shadow-sm">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              AI-based public facility intelligence · India-wide demonstration
            </span>
            <h1 className="mt-5 max-w-2xl text-4xl font-extrabold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl">
              Predict which public services will be{" "}
              <span className="bg-gradient-to-r from-brand-700 to-emerald-600 bg-clip-text text-transparent">
                available and reliable
              </span>{" "}
              when people need them.
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
              SevaTrack AI turns operational history from hospitals, schools, water points, transport hubs and
              other public facilities into forward-looking availability, reliability and failure-risk signals.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link to="/register" className="btn-primary px-5 py-3 text-sm">
                Get started
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link to="/facilities" className="btn-secondary px-5 py-3 text-sm">
                <MapPin className="h-4 w-4" aria-hidden="true" />
                Explore facilities
              </Link>
              {user ? (
                <Link to="/dashboard" className="btn-ghost px-4 py-3 text-sm">
                  Open your dashboard
                </Link>
              ) : null}
            </div>
            <p className="mt-6 flex items-center gap-2 text-xs text-slate-500">
              <ProvenanceBadge />
              <span>
                Mixed-provenance demonstration data — every record is labelled and synthetic or unverified
                records are never presented as verified government data.
              </span>
            </p>
          </div>

          <div className="relative">
            <div className="absolute -inset-4 -z-10 rounded-[2rem] bg-gradient-to-br from-brand-200/60 to-emerald-200/50 blur-2xl" aria-hidden="true" />
            <div className="card overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-100 bg-white/90 px-5 py-4">
                <div className="flex items-center gap-2">
                  <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-700 text-white">
                    <Activity className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">Live network snapshot</p>
                    <p className="text-[11px] text-slate-500">Served from the running prediction API</p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" aria-hidden="true" />
                  Live
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3 p-5">
                {summary.loading ? (
                  <div className="col-span-2 py-10">
                    <Spinner label="Loading network snapshot…" />
                  </div>
                ) : summary.data ? (
                  <>
                    <div className="rounded-xl bg-slate-50 p-4">
                      <p className="text-xs font-medium text-slate-500">Facilities tracked</p>
                      <p className="mt-1 text-2xl font-bold text-slate-900">
                        {formatNumber(summary.data.total_facilities)}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-4">
                      <p className="text-xs font-medium text-slate-500">Average reliability</p>
                      <p className="mt-1 text-2xl font-bold text-emerald-600">
                        {formatDecimal(summary.data.average_reliability)}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-4">
                      <p className="text-xs font-medium text-slate-500">Predicted available</p>
                      <p className="mt-1 text-2xl font-bold text-brand-700">
                        {formatNumber(summary.data.predicted_available)}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-4">
                      <p className="text-xs font-medium text-slate-500">High / critical risk</p>
                      <p className="mt-1 text-2xl font-bold text-red-600">
                        {formatNumber(summary.data.high_risk_facilities)}
                      </p>
                    </div>
                    <div className="col-span-2 mt-1 rounded-xl border border-slate-100 p-4">
                      <div className="mb-2 flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-600">Average predicted availability</span>
                        <span className="font-bold text-slate-900">
                          {formatPercent(summary.data.average_availability)}
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-brand-500 to-emerald-500"
                          style={{ width: `${summary.data.average_availability ?? 0}%` }}
                        />
                      </div>
                      <p className="mt-2 text-[11px] text-slate-400">
                        {formatNumber(summary.data.facilities_with_predictions)} facilities currently have a
                        prediction snapshot
                      </p>
                    </div>
                  </>
                ) : (
                  <div className="col-span-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-800">
                    Could not load the live snapshot. {summary.error}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {summary.data ? (
        <section className="border-b border-slate-200 bg-white py-10">
          <div className="container-page grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Facilities tracked"
              value={formatNumber(summary.data.total_facilities)}
              hint={`${summary.data.category_distribution.length} public service categories`}
              icon={MapPin}
              tone="brand"
            />
            <StatCard
              label="Predicted available"
              value={formatNumber(summary.data.predicted_available)}
              hint={`${formatPercent(
                (summary.data.predicted_available / Math.max(1, summary.data.total_facilities)) * 100,
              )} of facilities`}
              icon={CheckCircle2}
              tone="green"
            />
            <StatCard
              label="High / critical risk"
              value={formatNumber(summary.data.high_risk_facilities)}
              hint="Predicted failure risk ≥ 50% in 7 days"
              icon={AlertTriangle}
              tone="red"
            />
            <StatCard
              label="Average reliability"
              value={formatDecimal(summary.data.average_reliability)}
              hint="Weighted 0–100 reliability score"
              icon={Gauge}
              tone="amber"
            />
          </div>
        </section>
      ) : null}

      <section className="py-16">
        <div className="container-page">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-brand-600">Capabilities</span>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
              One platform for facility performance intelligence
            </h2>
            <p className="mt-3 text-slate-600">
              Four models, a transparent reliability formula and a data-quality layer work together to support
              citizens, administrators and planners.
            </p>
          </div>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => (
              <div key={feature.title} className="card-pad transition hover:-translate-y-0.5 hover:shadow-float">
                <span className="inline-flex rounded-xl bg-brand-50 p-2.5 text-brand-700">
                  <feature.icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-slate-900">{feature.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{feature.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {summary.data && summary.data.category_distribution.length > 0 ? (
        <section className="border-y border-slate-200 bg-white py-16">
          <div className="container-page grid items-center gap-10 lg:grid-cols-2">
            <div>
              <span className="text-xs font-bold uppercase tracking-widest text-brand-600">Coverage</span>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
                Ten categories of public infrastructure
              </h2>
              <p className="mt-3 text-slate-600">
                The demonstration network spans government hospitals and clinics, public toilets, drinking water
                facilities, schools, bus stations, railway facilities, parking, community shelters and other
                public infrastructure across Indian states and districts.
              </p>
              <ul className="mt-6 grid gap-3 sm:grid-cols-2">
                {summary.data.category_distribution.map((category) => (
                  <li
                    key={category.facility_type}
                    className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2.5 text-sm"
                  >
                    <span className="text-slate-700">{category.facility_type}</span>
                    <span className="font-bold text-slate-900">{formatNumber(category.count)}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="card p-5">
              <CategoryDonut data={summary.data.category_distribution} />
            </div>
          </div>
        </section>
      ) : null}

      <section className="py-16">
        <div className="container-page">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-brand-600">How it works</span>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
              From daily records to forward-looking signals
            </h2>
          </div>
          <ol className="mt-10 grid gap-5 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title} className="card-pad relative">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-700 text-base font-bold text-white">
                  {index + 1}
                </span>
                <h3 className="mt-4 text-base font-semibold text-slate-900">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.body}</p>
              </li>
            ))}
          </ol>
          <div className="mt-10 grid gap-5 md:grid-cols-2">
            <div className="card-pad">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                <h3 className="font-semibold text-slate-900">Built for honest reporting</h3>
              </div>
              <p className="mt-2 text-sm text-slate-600">
                Prediction probability is not confidence. Every response separates model probability, model
                confidence, data-quality score and data freshness so users can judge how much to trust a signal.
              </p>
            </div>
            <div className="card-pad">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-brand-600" aria-hidden="true" />
                <h3 className="font-semibold text-slate-900">Measured on a chronological hold-out</h3>
              </div>
              <p className="mt-2 text-sm text-slate-600">
                Models are compared using a time-based split with purging to prevent leakage. Actual recorded
                metrics are published in the AI Analytics dashboard and the project evaluation report.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="border-t border-slate-200 bg-gradient-to-br from-brand-800 to-brand-950 py-16 text-white">
        <div className="container-page flex flex-col items-center text-center">
          <h2 className="max-w-2xl text-3xl font-bold tracking-tight">
            Explore predicted availability across India
          </h2>
          <p className="mt-3 max-w-xl text-brand-100">
            Browse facilities by state, district and category, inspect reliability scores and review the factors
            driving risk.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Link to="/facilities" className="btn bg-white px-5 py-3 text-brand-900 hover:bg-brand-50">
              Open facility explorer
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              to="/analytics"
              className="btn border border-white/30 bg-white/10 px-5 py-3 text-white hover:bg-white/20"
            >
              View AI analytics
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
