import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { ComplaintSubmitPage } from "@/pages/ComplaintSubmitPage";
import { getComplaintMeta, submitComplaint } from "@/services/complaintService";
import { getFacility, listFacilities } from "@/services/facilityService";
import type {
  CitizenComplaintDetail,
  ComplaintMeta,
  Facility,
  FacilityDetail,
} from "@/types/api";

vi.mock("@/services/complaintService", () => ({
  getComplaintMeta: vi.fn(),
  submitComplaint: vi.fn(),
}));

vi.mock("@/services/facilityService", () => ({
  listFacilities: vi.fn(),
  getFacility: vi.fn(),
}));

const facility: Facility = {
  id: 12,
  facility_name: "Pune District Hospital",
  facility_type: "Government Hospital",
  state: "Maharashtra",
  district: "Pune",
  city: "Pune",
  address: "Station Road, Pune",
  latitude: 18.52,
  longitude: 73.85,
  operating_hours: "24x7",
  total_capacity: 320,
  source_name: "Municipal Health Registry",
  source_url: null,
  verification_status: "verified",
  data_origin: "official",
  verified_by: 3,
  verifier_name: "Test Admin",
  verified_at: "2026-11-20T09:00:00",
  last_verified_at: "2026-11-20T09:00:00",
  created_at: "2026-01-01T00:00:00",
  updated_at: "2026-01-02T00:00:00",
  latest_prediction: null,
};

const facilityDetail: FacilityDetail = {
  ...facility,
  operational_records: 120,
  maintenance_records: 4,
  complaints: 2,
  predictions: 12,
  last_recorded_at: "2026-11-21T00:00:00",
  verification_history: [],
};

const meta: ComplaintMeta = {
  categories: [
    "unavailable",
    "damaged",
    "cleanliness_issue",
    "maintenance_required",
    "safety_concern",
    "other",
  ],
  statuses: [
    "submitted",
    "under_review",
    "approved",
    "rejected",
    "assigned",
    "in_progress",
    "resolved",
    "closed",
  ],
  priorities: ["low", "medium", "high", "critical"],
  status_transitions: {
    submitted: ["under_review", "rejected"],
    under_review: ["approved", "rejected"],
    approved: ["assigned", "in_progress"],
    rejected: [],
    assigned: ["in_progress"],
    in_progress: ["resolved"],
    resolved: ["closed"],
    closed: [],
  },
  max_attachments: 3,
  max_attachment_bytes: 5 * 1024 * 1024,
  rate_limit_per_hour: 5,
  rate_limit_per_day: 10,
};

const created: CitizenComplaintDetail = {
  id: 42,
  reference_id: "ST-20261122-ABC234",
  facility_id: 12,
  facility_name: "Pune District Hospital",
  category: "unavailable",
  status: "submitted",
  priority: null,
  assigned_admin_name: null,
  attachment_count: 0,
  admin_response: null,
  last_status_at: "2026-11-22T10:05:00",
  created_at: "2026-11-22T10:05:00",
  updated_at: "2026-11-22T10:05:00",
  description: "The outpatient wing has been closed since this morning.",
  location_details: null,
  citizen_id: 7,
  citizen_name: "Asha Verma",
  facility: {
    id: 12,
    facility_name: "Pune District Hospital",
    facility_type: "Government Hospital",
    state: "Maharashtra",
    district: "Pune",
    city: "Pune",
  },
  decision_reason: null,
  resolution_details: null,
  attachments: [],
  status_history: [],
  available_transitions: ["under_review", "rejected"],
};

function renderPage(entry = "/complaints/new") {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <ComplaintSubmitPage />
    </MemoryRouter>,
  );
}

describe("ComplaintSubmitPage", () => {
  beforeEach(() => {
    vi.mocked(getComplaintMeta).mockReset().mockResolvedValue(meta);
    vi.mocked(listFacilities).mockReset().mockResolvedValue({
      items: [facility],
      total: 1,
      page: 1,
      page_size: 8,
      pages: 1,
    });
    vi.mocked(getFacility).mockReset().mockResolvedValue(facilityDetail);
    vi.mocked(submitComplaint).mockReset();
  });

  it("requires a facility before a report can be submitted", async () => {
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole("button", { name: /Pune District Hospital/i });
    await user.click(screen.getByRole("button", { name: /submit report/i }));

    expect(
      screen.getByText(/select the facility you are reporting on/i),
    ).toBeInTheDocument();
    expect(submitComplaint).not.toHaveBeenCalled();
  });

  it("pre-selects the facility supplied in the query string", async () => {
    renderPage("/complaints/new?facility=12");

    expect(await screen.findByText("Pune District Hospital")).toBeInTheDocument();
    expect(screen.queryByLabelText(/search facilities/i)).not.toBeInTheDocument();
    expect(getFacility).toHaveBeenCalledWith(12);
  });

  it("submits category and description then shows the reference", async () => {
    const user = userEvent.setup();
    vi.mocked(submitComplaint).mockResolvedValue(created);
    renderPage();

    await user.click(
      await screen.findByRole("button", { name: /Pune District Hospital/i }),
    );
    await user.selectOptions(screen.getByLabelText(/^category$/i), "unavailable");
    await user.type(
      screen.getByLabelText(/^description$/i),
      "The outpatient wing has been closed since this morning.",
    );
    await user.click(screen.getByRole("button", { name: /submit report/i }));

    expect(await screen.findByText("Report submitted")).toBeInTheDocument();
    expect(screen.getByText("ST-20261122-ABC234")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /track this report/i })).toHaveAttribute(
      "href",
      "/complaints/42",
    );

    expect(submitComplaint).toHaveBeenCalledTimes(1);
    const [payload, files] = vi.mocked(submitComplaint).mock.calls[0];
    expect(payload).toMatchObject({
      facility_id: 12,
      category: "unavailable",
      description: "The outpatient wing has been closed since this morning.",
    });
    expect(files).toEqual([]);
  });
});
