import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import { LandingPage } from "@/pages/LandingPage";

const summary = {
  total_facilities: 520,
  predicted_available: 408,
  high_risk_facilities: 213,
  average_reliability: 79.03,
  average_availability: 61.63,
  predictions_count: 521,
  facilities_with_predictions: 520,
  category_distribution: [],
  recent_predictions: [],
  last_updated: "2026-11-21T18:21:20",
  disclaimer: "Synthetic demonstration data.",
};

vi.mock("@/services/dashboardService", () => ({
  getDashboardSummary: vi.fn(() => Promise.resolve(summary)),
}));

function renderLanding() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LandingPage />
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("LandingPage", () => {
  it("renders the product headline and call to action", () => {
    renderLanding();
    expect(
      screen.getByRole("heading", { level: 1, name: /predict which public services/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /get started/i })).toHaveAttribute("href", "/register");
  });

  it("shows live network metrics returned by the API", async () => {
    renderLanding();
    const totals = await screen.findAllByText("520");
    expect(totals.length).toBeGreaterThan(0);
    expect(screen.getAllByText("79.0").length).toBeGreaterThan(0);
    expect(screen.getByText(/live network snapshot/i)).toBeInTheDocument();
  });
});
