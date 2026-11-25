import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AdminPage } from "@/pages/AdminPage";
import { getDashboardSummary, getRiskList } from "@/services/dashboardService";
import { getDataQuality, getDataStatistics } from "@/services/dataService";
import { listFacilities } from "@/services/facilityService";
import {
  getEmailOutboxStatus,
  getOperationsSummary,
  processEmailOutbox,
} from "@/services/adminService";
import type { DashboardSummary, EmailOutboxSummary, OperationsSummary } from "@/types/api";

vi.mock("@/services/facilityService", () => ({
  addOperationalRecord: vi.fn(),
  createFacility: vi.fn(),
  deleteFacility: vi.fn(),
  getFacility: vi.fn(),
  getFacilityHistory: vi.fn(),
  listFacilities: vi.fn(),
  listOperationalRecords: vi.fn(),
  updateFacility: vi.fn(),
}));

vi.mock("@/services/dashboardService", () => ({
  getDashboardSummary: vi.fn(),
  getRiskList: vi.fn(),
  refreshAllPredictions: vi.fn(),
}));

vi.mock("@/services/dataService", () => ({
  getDataQuality: vi.fn(),
  getDataStatistics: vi.fn(),
}));

vi.mock("@/services/adminService", () => ({
  getOperationsSummary: vi.fn(),
  getEmailOutboxStatus: vi.fn(),
  processEmailOutbox: vi.fn(),
  retryFailedEmails: vi.fn(),
}));

const summary = {
  total_facilities: 520,
  facilities_with_predictions: 518,
  high_risk_facilities: 30,
  average_reliability: 73.2,
  average_availability: 81.5,
} as unknown as DashboardSummary;

const operations: OperationsSummary = {
  generated_at: "2026-11-22T10:00:00",
  pending_complaints: {
    active: 4,
    unassigned: 2,
    older_than_7_days: 1,
    oldest_created_at: "2026-11-10T09:00:00",
    by_status: { submitted: 3, under_review: 1 },
  },
  maintenance: {
    last_30_days: 12,
    upcoming_scheduled: 3,
    total_downtime_hours: 18.5,
    by_status: { completed: 10, scheduled: 2 },
    by_type: { preventive: 7, repair: 5 },
    recent: [],
  },
  verification: {
    by_status: { unverified: 470, verified: 48, rejected: 2 },
    verified_last_30_days: 6,
    synthetic_labelled: 520,
  },
  freshness: { within_7_days: 400, within_30_days: 500, older_than_30_days: 15, never: 5 },
  predictions: {
    facilities_with_predictions: 518,
    risk_distribution: [{ label: "Low", count: 400 }],
    high_or_critical: 30,
    stale: 8,
    staleness_days: 7,
  },
  disclaimer: "Stored-record summary, not a live status monitor.",
};

const unconfiguredEmail: EmailOutboxSummary = {
  email: {
    provider: "none",
    configured: false,
    from_email: null,
    from_name: null,
    delivery: "unavailable",
    message: "Email delivery is not configured; notifications are in-app only.",
  },
  counts: { pending: 0, sent: 0, failed: 0, total: 0 },
  recent: [],
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/admin"]}>
      <AdminPage />
    </MemoryRouter>,
  );
}

describe("AdminPage operations and email panels", () => {
  beforeEach(() => {
    vi.mocked(getDashboardSummary).mockResolvedValue(summary);
    vi.mocked(getRiskList).mockResolvedValue([]);
    vi.mocked(getDataQuality).mockResolvedValue({
      average_quality: 88.4,
      counts: { Excellent: 100, Good: 300, Fair: 100, Poor: 20 },
      facilities: [],
    } as unknown as Awaited<ReturnType<typeof getDataQuality>>);
    vi.mocked(getDataStatistics).mockResolvedValue(
      {} as unknown as Awaited<ReturnType<typeof getDataStatistics>>,
    );
    vi.mocked(getOperationsSummary).mockResolvedValue(operations);
    vi.mocked(getEmailOutboxStatus).mockResolvedValue(unconfiguredEmail);
    vi.mocked(listFacilities).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      pages: 0,
    });
  });

  it("shows operations analytics and reports unconfigured email honestly", async () => {
    renderPage();

    expect(await screen.findByText("Operations overview")).toBeInTheDocument();
    expect(await screen.findByText("Pending complaints")).toBeInTheDocument();
    expect(await screen.findByText("Verified facilities")).toBeInTheDocument();
    expect(await screen.findByText("Recent data (7 days)")).toBeInTheDocument();
    expect(await screen.findByText(/not a live status monitor/i)).toBeInTheDocument();

    expect(await screen.findByText("Email delivery")).toBeInTheDocument();
    expect(screen.getByText("No provider")).toBeInTheDocument();
    expect(screen.getByText(/notifications are in-app only/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /process queue/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /retry failed/i })).toBeDisabled();
  });

  it("processes pending emails when a provider is configured", async () => {
    vi.mocked(getEmailOutboxStatus).mockResolvedValue({
      ...unconfiguredEmail,
      email: {
        provider: "smtp",
        configured: true,
        from_email: "alerts@sevatrack.example",
        from_name: "SevaTrack AI",
        delivery: "smtp",
        message: "Email delivery is configured.",
      },
      counts: { pending: 2, sent: 5, failed: 1, total: 8 },
    });
    vi.mocked(processEmailOutbox).mockResolvedValue({
      configured: true,
      processed: 2,
      sent: 2,
      failed: 0,
      retrying: 0,
      requeued: 0,
      message: "Processed 2 pending email(s)",
    });

    renderPage();

    const processButton = await screen.findByRole("button", { name: /process queue/i });
    await waitFor(() => expect(processButton).toBeEnabled());
    fireEvent.click(processButton);

    await waitFor(() => expect(processEmailOutbox).toHaveBeenCalled());
    expect(await screen.findByText(/processed 2 pending email/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /retry failed/i })).toBeEnabled();
  });
});
