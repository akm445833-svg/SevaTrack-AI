import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AdminComplaintsPage } from "@/pages/AdminComplaintsPage";
import {
  getAdminComplaint,
  getAdminComplaintMeta,
  listAdminComplaints,
  updateAdminComplaint,
} from "@/services/complaintService";
import type {
  AdminComplaintDetail,
  AdminComplaintListItem,
  AdminComplaintMeta,
} from "@/types/api";

vi.mock("@/services/complaintService", () => ({
  getAdminComplaint: vi.fn(),
  getAdminComplaintMeta: vi.fn(),
  listAdminComplaints: vi.fn(),
  updateAdminComplaint: vi.fn(),
  fetchComplaintAttachment: vi.fn(),
}));

const listItem: AdminComplaintListItem = {
  id: 42,
  reference_id: "ST-20261120-ABC234",
  facility_id: 12,
  facility_name: "Pune District Hospital",
  category: "damaged",
  status: "submitted",
  priority: null,
  assigned_admin_name: null,
  attachment_count: 0,
  admin_response: null,
  last_status_at: "2026-11-20T10:00:00",
  created_at: "2026-11-20T10:00:00",
  updated_at: "2026-11-20T10:00:00",
  citizen_id: 7,
  citizen_name: "Asha Verma",
  citizen_email: "asha@example.com",
  assigned_admin_id: null,
};

const detail: AdminComplaintDetail = {
  ...listItem,
  description: "The front entrance ramp is cracked and unsafe.",
  location_details: "Main entrance",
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
  status_history: [
    {
      id: 1,
      actor_id: 7,
      actor_name: "Asha Verma",
      actor_role: "citizen",
      action: "submitted",
      previous_status: null,
      new_status: "submitted",
      note: null,
      created_at: "2026-11-20T10:00:00",
    },
  ],
  available_transitions: ["under_review", "rejected"],
};

const rejectedDetail: AdminComplaintDetail = {
  ...detail,
  status: "rejected",
  decision_reason: "Not a valid report",
  available_transitions: [],
};

const meta: AdminComplaintMeta = {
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
  administrators: [{ id: 1, name: "Admin Rao", email: "rao@example.com" }],
  counts: { submitted: 1 },
  total: 1,
};

function renderPage() {
  return render(
    <MemoryRouter>
      <AdminComplaintsPage />
    </MemoryRouter>,
  );
}

describe("AdminComplaintsPage", () => {
  beforeEach(() => {
    vi.mocked(getAdminComplaintMeta).mockReset().mockResolvedValue(meta);
    vi.mocked(listAdminComplaints).mockReset().mockResolvedValue({
      items: [listItem],
      total: 1,
      page: 1,
      page_size: 20,
      pages: 1,
    });
    vi.mocked(getAdminComplaint).mockReset().mockResolvedValue(detail);
    vi.mocked(updateAdminComplaint).mockReset();
  });

  it("loads the selected complaint and offers only allowed next statuses", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "The front entrance ramp is cracked and unsafe.",
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText("ST-20261120-ABC234").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Asha Verma").length).toBeGreaterThan(0);
    expect(screen.getByText("asha@example.com")).toBeInTheDocument();

    const statusSelect = screen.getByLabelText(/move to status/i);
    expect(within(statusSelect).getByRole("option", { name: "Under review" })).toBeInTheDocument();
    expect(within(statusSelect).getByRole("option", { name: "Rejected" })).toBeInTheDocument();
    expect(within(statusSelect).queryByRole("option", { name: "Approved" })).not.toBeInTheDocument();
  });

  it("requires a reason before rejecting, then records the workflow update", async () => {
    const user = userEvent.setup();
    vi.mocked(updateAdminComplaint).mockResolvedValue(rejectedDetail);
    renderPage();

    await screen.findByText(
      "The front entrance ramp is cracked and unsafe.",
      {},
      { timeout: 5000 },
    );
    await user.selectOptions(screen.getByLabelText(/move to status/i), "rejected");
    await user.click(screen.getByRole("button", { name: /save workflow update/i }));

    expect(
      screen.getByText(/a decision reason is required when rejecting a complaint/i),
    ).toBeInTheDocument();
    expect(updateAdminComplaint).not.toHaveBeenCalled();

    await user.type(
      screen.getByLabelText(/decision reason/i),
      "Not a valid report",
    );
    await user.click(screen.getByRole("button", { name: /save workflow update/i }));

    expect(
      await screen.findByText(
        /ST-20261120-ABC234 updated — now rejected/i,
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    expect(updateAdminComplaint).toHaveBeenCalledWith(42, {
      status: "rejected",
      decision_reason: "Not a valid report",
    });
  });

  it("makes rejected complaints read-only", async () => {
    vi.mocked(getAdminComplaint).mockReset().mockResolvedValue(rejectedDetail);
    renderPage();

    expect(
      await screen.findByText(
        /This complaint is rejected and is read-only/i,
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/move to status/i)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /save workflow update/i }),
    ).not.toBeInTheDocument();
  });
});
