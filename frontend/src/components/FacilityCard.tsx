import { Link } from "react-router-dom";
import { Building2, ChevronRight, MapPin } from "lucide-react";
import type { Facility } from "@/types/api";
import {
  availabilityTone,
  failureTone,
  formatPercent,
  formatDecimal,
  reliabilityTone,
  formatDateTime,
} from "@/utils/format";
import { RiskBadge } from "./Badge";
import { ProvenanceBadges } from "./Provenance";

export function FacilityCard({ facility }: { facility: Facility }) {
  const prediction = facility.latest_prediction;
  return (
    <Link
      to={`/facilities/${facility.id}`}
      className="group card flex flex-col gap-4 p-5 transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-float"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-brand-600">{facility.facility_type}</p>
          <h3 className="mt-1 line-clamp-2 text-base font-semibold text-slate-900 group-hover:text-brand-800">
            {facility.facility_name}
          </h3>
          <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
            <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate">
              {facility.city}, {facility.district}, {facility.state}
            </span>
          </p>
          <ProvenanceBadges
            origin={facility.data_origin}
            status={facility.verification_status}
            className="mt-2"
          />
        </div>
        <RiskBadge risk={prediction?.risk_category} />
      </div>

      {prediction ? (
        <div className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Availability</p>
            <p className={`text-lg font-bold ${availabilityTone(prediction.availability_probability)}`}>
              {formatPercent(prediction.availability_probability)}
            </p>
          </div>
          <div>
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Reliability</p>
            <p className={`text-lg font-bold ${reliabilityTone(prediction.reliability_score)}`}>
              {formatDecimal(prediction.reliability_score)}
            </p>
          </div>
          <div>
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Failure risk</p>
            <p className={`text-lg font-bold ${failureTone(prediction.failure_probability)}`}>
              {formatPercent(prediction.failure_probability)}
            </p>
          </div>
        </div>
      ) : (
        <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-4 text-sm text-slate-500">
          <Building2 className="h-4 w-4" aria-hidden="true" />
          No prediction snapshot yet
        </div>
      )}

      <div className="mt-auto flex items-center justify-between text-xs text-slate-400">
        <span>
          {prediction ? `Predicted ${formatDateTime(prediction.prediction_timestamp)}` : "Awaiting data"}
        </span>
        <span className="inline-flex items-center gap-1 font-semibold text-brand-700">
          Details
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
      </div>
    </Link>
  );
}
