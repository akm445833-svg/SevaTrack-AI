import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { CitizenComplaintsPage } from "@/pages/CitizenComplaintsPage";
import { listMyComplaints } from "@/services/complaintService";
import type { CitizenComplaintListResponse } from "@/types/api";

vi.mock("@/services/complaintService", () => ({
  listMyComplaints: vi.fn(),
}));

const response: CitizenComplaintListResponse = {
  items: [
    {
      id: 42,
      reference_id: "ST-20261120-ABC234",
      facility_id: 12,
      facility_name: "Pune District Hospital",
      category: "damaged",
      status: "under_review",
      priority: "high",
      assigned_admin_name: "Admin Rao",
      attachment_count: 2,
      admin_response: "An engineer will inspect the outpatient wing.",
      last_status_at: "2026-11-21T09:30:00",
      created_at: "2026-11-20T10:00:00",
      updated_at: "2026-11-21T09:30:00",
    },
  ],
  total: 1,
  page: 1,
  page_size: 10,
  pages: 1,
};

function renderPage() {
  return render(
    <MemoryRouter>
      <CitizenComplaintsPage />
    </MemoryRouter>,
  );
}

describe("CitizenComplaintsPage", () => {
  beforeEach(() => {
    vi.mocked(listMyComplaints).mockReset();
  });

  it("lists the citizen's own reports with status, priority and response", async () => {
    vi.mocked(listMyComplaints).mockResolvedValue(response);
    renderPage();

    expect(await screen.findByText("ST-20261120-ABC234")).toBeInTheDocument();
    const reportLink = screen.getByRole("link", { name: /ST-20261120-ABC234/ });
    expect(reportLink).toHaveAttribute("href", "/complaints/42");
    expect(
      within(reportLink).getByText(/Damaged infrastructure · Pune District Hospital/),
    ).toBeInTheDocument();
    expect(within(reportLink).getByText("Under review")).toBeInTheDocument();
    expect(within(reportLink).getByText("High priority")).toBeInTheDocument();
    expect(
      within(reportLink).getByText(/An engineer will inspect the outpatient wing/),
    ).toBeInTheDocument();
    expect(within(reportLink).getByText(/Handled by Admin Rao/)).toBeInTheDocument();
  });

  it("shows an empty state with a call to action when nothing was reported", async () => {
    vi.mocked(listMyComplaints).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      pages: 1,
    });
    renderPage();

    expect(
      await screen.findByText(/You have not reported an issue yet/),
    ).toBeInTheDocument();
    expect(
      screen.getAllByRole("link", { name: /report an issue/i }).length,
    ).toBeGreaterThan(0);
  });
});
