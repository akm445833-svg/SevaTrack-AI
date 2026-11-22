import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { FacilityDetail } from "@/pages/FacilityDetail";
import { getFacility, getFacilityHistory } from "@/services/facilityService";
import { getPredictionHistory } from "@/services/predictionService";
import {
  getFacilityWatch,
  unwatchFacility,
  watchFacility,
} from "@/services/notificationService";
import type { FacilityDetail as FacilityDetailType, FacilityHistory } from "@/types/api";

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 5, name: "Citizen One", email: "citizen@example.com", role: "citizen" },
    isAdmin: false,
    loading: false,
    login: vi.fn(),
    logout: vi.fn(),
    register: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

vi.mock("@/services/facilityService", () => ({
  getFacility: vi.fn(),
  getFacilityHistory: vi.fn(),
}));

vi.mock("@/services/predictionService", () => ({
  getPredictionHistory: vi.fn(),
  predictAvailability: vi.fn(),
  predictReliability: vi.fn(),
  predictFailureRisk: vi.fn(),
}));

vi.mock("@/services/notificationService", () => ({
  getFacilityWatch: vi.fn(),
  watchFacility: vi.fn(),
  unwatchFacility: vi.fn(),
}));

vi.mock("@/components/FacilityImages", () => ({ FacilityImages: () => null }));
vi.mock("@/components/IndiaMap", () => ({ IndiaMap: () => null }));
vi.mock("@/charts/ScoreGauge", () => ({ ScoreGauge: () => null }));
vi.mock("@/charts/OperationalChart", () => ({ OperationalChart: () => null }));

const facility = {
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
  total_capacity: 240,
  source_name: "Municipal register",
  source_url: null,
  verification_status: "unverified",
  data_origin: "admin",
  verified_by: null,
  verified_at: null,
  last_verified_at: null,
  created_at: "2026-01-01T00:00:00",
  updated_at: "2026-01-02T00:00:00",
  latest_prediction: null,
  operational_records: 20,
  maintenance_records: 1,
  complaints: 0,
  predictions: 0,
  last_recorded_at: "2026-11-20T00:00:00",
  verification_history: [],
} as unknown as FacilityDetailType;

const history: FacilityHistory = {
  facility_id: 12,
  facility_name: "Pune District Hospital",
  operational_records: [],
  maintenance_records: [],
  complaints: [],
  predictions: [],
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/facilities/12"]}>
      <Routes>
        <Route path="/facilities/:facilityId" element={<FacilityDetail />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("FacilityDetail watch toggle", () => {
  let watching = false;

  beforeEach(() => {
    watching = false;
    vi.mocked(getFacility).mockResolvedValue(facility);
    vi.mocked(getFacilityHistory).mockResolvedValue(history);
    vi.mocked(getPredictionHistory).mockResolvedValue({
      facility_id: 12,
      latest: null,
      history: [],
    });
    vi.mocked(getFacilityWatch).mockImplementation(async () => ({
      facility_id: 12,
      watching,
      message: watching ? "Watching" : "Not watching",
    }));
    vi.mocked(watchFacility).mockImplementation(async () => {
      watching = true;
      return { facility_id: 12, watching: true, message: "Watching this facility" };
    });
    vi.mocked(unwatchFacility).mockImplementation(async () => {
      watching = false;
      return { facility_id: 12, watching: false, message: "No longer watching" };
    });
  });

  it("subscribes the signed-in user to facility alerts", async () => {
    renderPage();

    const watchButton = await screen.findByRole("button", { name: /watch for updates/i });
    await waitFor(() => expect(watchButton).toBeEnabled());
    fireEvent.click(watchButton);

    await waitFor(() => expect(watchFacility).toHaveBeenCalledWith(12));
    expect(await screen.findByRole("button", { name: /^watching$/i })).toBeInTheDocument();
  });
});
