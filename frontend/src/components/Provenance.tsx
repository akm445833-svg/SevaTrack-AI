import type { DataOrigin, VerificationStatus } from "@/types/api";
import { Badge } from "./Badge";

const ORIGIN_LABELS: Record<DataOrigin, string> = {
  official: "Official source",
  admin: "Admin entered",
  citizen_report: "Citizen reported",
  synthetic_demo: "Synthetic demo",
  open_data: "Open data",
  authorized_feed: "Authorised feed",
  other: "Unspecified source",
};

const ORIGIN_TONES: Record<DataOrigin, "green" | "sky" | "amber" | "violet" | "slate"> = {
  official: "green",
  admin: "sky",
  citizen_report: "amber",
  synthetic_demo: "violet",
  open_data: "green",
  authorized_feed: "sky",
  other: "slate",
};

const ORIGIN_TITLES: Record<DataOrigin, string> = {
  official: "Record supplied by an identified official source. Verification is tracked separately.",
  admin: "Record entered manually by a SevaTrack administrator.",
  citizen_report: "Record originates from a citizen report and may not be independently confirmed.",
  synthetic_demo: "Synthetic demonstration record generated for this project. Not real government data.",
  open_data: "Record imported from a published open-data source under its stated licence.",
  authorized_feed: "Record imported from a feed used with documented provider permission.",
  other: "Record origin has not been specified.",
};

const VERIFICATION_LABELS: Record<VerificationStatus, string> = {
  verified: "Verified",
  unverified: "Unverified",
  rejected: "Rejected",
};

const VERIFICATION_TONES: Record<VerificationStatus, "green" | "amber" | "red"> = {
  verified: "green",
  unverified: "amber",
  rejected: "red",
};

const VERIFICATION_TITLES: Record<VerificationStatus, string> = {
  verified: "An administrator reviewed this facility and marked it verified.",
  unverified: "No administrator has confirmed this facility's provenance yet.",
  rejected: "An administrator rejected this facility during review.",
};

export function OriginBadge({ origin, className = "" }: { origin: DataOrigin; className?: string }) {
  return (
    <span title={ORIGIN_TITLES[origin] ?? ORIGIN_TITLES.other} className={className}>
      <Badge tone={ORIGIN_TONES[origin] ?? "slate"}>{ORIGIN_LABELS[origin] ?? ORIGIN_LABELS.other}</Badge>
    </span>
  );
}

export function VerificationBadge({
  status,
  className = "",
}: {
  status: VerificationStatus;
  className?: string;
}) {
  return (
    <span title={VERIFICATION_TITLES[status] ?? VERIFICATION_TITLES.unverified} className={className}>
      <Badge tone={VERIFICATION_TONES[status] ?? "amber"}>
        {VERIFICATION_LABELS[status] ?? VERIFICATION_LABELS.unverified}
      </Badge>
    </span>
  );
}

export function ProvenanceBadges({
  origin,
  status,
  className = "",
}: {
  origin: DataOrigin;
  status: VerificationStatus;
  className?: string;
}) {
  return (
    <span className={`inline-flex flex-wrap items-center gap-1.5 ${className}`}>
      <OriginBadge origin={origin} />
      <VerificationBadge status={status} />
    </span>
  );
}

export function ProvenanceBadge() {
  return (
    <span
      className="inline-flex items-center rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-violet-700 ring-1 ring-inset ring-violet-200"
      title="Every facility carries a data-origin label and a verification status. Synthetic records are never presented as verified real-world data."
    >
      Provenance labelled
    </span>
  );
}

export { ORIGIN_LABELS, VERIFICATION_LABELS };
