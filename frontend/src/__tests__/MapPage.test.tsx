import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { MapPage } from "@/pages/MapPage";
import {
  fetchAllFacilitiesForMap,
  fetchFilterMeta,
  listNearbyFacilities,
} from "@/services/facilityService";
import { searchPlaces } from "@/services/geoService";
import type { Facility, FacilityFiltersMeta } from "@/types/api";

vi.mock("@/components/IndiaMap", () => ({
  IndiaMap: ({
    facilities,
    onSelect,
    focus,
    selectedId,
  }: {
    facilities: Facility[];
    onSelect?: (facility: Facility) => void;
    focus?: { latitude: number; longitude: number } | null;
    selectedId?: number | null;
  }) => (
    <div data-testid="mock-map">
      <span data-testid="map-count">{facilities.length}</span>
      <span data-testid="map-focus">{focus ? `${focus.latitude},${focus.longitude}` : ""}</span>
      <span data-testid="map-selected">{selectedId ?? ""}</span>
      {facilities.map((facility) => (
        <button key={facility.id} type="button" onClick={() => onSelect?.(facility)}>
          marker {facility.facility_name}
        </button>
      ))}
    </div>
  ),
}));

vi.mock("@/services/facilityService", () => ({
  fetchAllFacilitiesForMap: vi.fn(),
  fetchFilterMeta: vi.fn(),
  listNearbyFacilities: vi.fn(),
}));

vi.mock("@/services/geoService", () => ({
  searchPlaces: vi.fn(),
}));

function makeFacility(overrides: Partial<Facility> = {}): Facility {
  return {
    id: 1,
    facility_name: "Pune Referral Hospital",
    facility_type: "Government Hospital",
    state: "Maharashtra",
    district: "Pune",
    city: "Pune",
    address: "Station Road",
    latitude: 18.5204,
    longitude: 73.8567,
    operating_hours: "24x7",
    total_capacity: 200,
    source_name: null,
    source_url: null,
    verification_status: "verified",
    data_origin: "synthetic_demo",
    verified_by: null,
    verified_at: null,
    last_verified_at: null,
    created_at: "2026-01-01T00:00:00",
    updated_at: "2026-01-01T00:00:00",
    latest_prediction: {
      availability_probability: 90,
      availability_class: "available",
      reliability_score: 0.81,
      failure_probability: 0.12,
      risk_category: "Low",
      confidence_score: 0.8,
      data_quality_score: 0.9,
      prediction_timestamp: "2026-11-22T08:00:00",
      model_version: "v1",
    },
    ...overrides,
  };
}

const hospital = makeFacility();
const clinic = makeFacility({
  id: 2,
  facility_name: "Chennai Primary Clinic",
  facility_type: "Government Clinic",
  state: "Tamil Nadu",
  district: "Chennai",
  city: "Chennai",
  latitude: 13.0827,
  longitude: 80.2707,
  verification_status: "unverified",
  data_origin: "official",
  latest_prediction: {
    availability_probability: 20,
    availability_class: "unavailable",
    reliability_score: 0.44,
    failure_probability: 0.71,
    risk_category: "High",
    confidence_score: 0.6,
    data_quality_score: 0.7,
    prediction_timestamp: "2026-11-22T08:00:00",
    model_version: "v1",
  },
});

const meta: FacilityFiltersMeta = {
  states: ["Maharashtra", "Tamil Nadu"],
  districts: [
    { state: "Maharashtra", district: "Pune" },
    { state: "Tamil Nadu", district: "Chennai" },
  ],
  facility_types: [
    { facility_type: "Government Hospital", count: 1 },
    { facility_type: "Government Clinic", count: 1 },
  ],
  verification_statuses: [
    { status: "verified", count: 1 },
    { status: "unverified", count: 1 },
  ],
  data_origins: [
    { origin: "synthetic_demo", count: 1 },
    { origin: "official", count: 1 },
  ],
  total: 2,
};

function renderPage() {
  return render(
    <MemoryRouter>
      <MapPage />
    </MemoryRouter>,
  );
}

function stubGeolocation(
  implementation: (
    success: PositionCallback,
    error?: PositionErrorCallback | null,
  ) => void,
) {
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { getCurrentPosition: vi.fn(implementation) },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchAllFacilitiesForMap).mockResolvedValue([hospital, clinic]);
  vi.mocked(fetchFilterMeta).mockResolvedValue(meta);
  vi.mocked(listNearbyFacilities).mockResolvedValue([
    { ...hospital, distance_km: 2.4 },
  ]);
  vi.mocked(searchPlaces).mockResolvedValue({
    query: "Pune",
    cached: false,
    results: [
      {
        display_name: "Pune, Maharashtra, India",
        name: "Pune",
        latitude: 18.5204,
        longitude: 73.8567,
        category: "boundary",
        place_type: "administrative",
        city: "Pune",
        district: "Pune",
        state: "Maharashtra",
        importance: 0.8,
      },
    ],
  });
  stubGeolocation((_success, error) => {
    error?.({
      code: 1,
      message: "denied",
      PERMISSION_DENIED: 1,
      POSITION_UNAVAILABLE: 2,
      TIMEOUT: 3,
    } as unknown as GeolocationPositionError);
  });
});

describe("MapPage", () => {
  it("filters by predicted availability and keeps map and list selection in sync", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(await screen.findByText("Pune Referral Hospital")).toBeInTheDocument();
    expect(screen.getByTestId("map-count")).toHaveTextContent("2");

    await user.selectOptions(screen.getByLabelText(/predicted availability/i), "unavailable");
    expect(screen.getByTestId("map-count")).toHaveTextContent("1");
    expect(screen.queryByText("Pune Referral Hospital")).not.toBeInTheDocument();

    const listItem = document.getElementById("map-facility-2");
    expect(listItem).not.toBeNull();
    await user.click(within(listItem as HTMLElement).getByRole("button"));

    await waitFor(() =>
      expect(screen.getByTestId("map-focus")).toHaveTextContent("13.0827,80.2707"),
    );
    expect(screen.getByLabelText("Selected facility")).toHaveTextContent("Chennai Primary Clinic");
  });

  it("handles denied location permission without querying nearby facilities", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("Pune Referral Hospital");

    await user.click(screen.getByRole("button", { name: /use my location/i }));

    expect(await screen.findByText(/location permission was denied/i)).toBeInTheDocument();
    expect(listNearbyFacilities).not.toHaveBeenCalled();
  });

  it("shows straight-line nearby distances after location is granted", async () => {
    stubGeolocation((success) => {
      success({
        coords: { latitude: 18.52, longitude: 73.85, accuracy: 40 },
        timestamp: Date.now(),
      } as unknown as GeolocationPosition);
    });
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("Pune Referral Hospital");

    await user.click(screen.getByRole("button", { name: /use my location/i }));

    expect(await screen.findByText(/Using your approximate location/i)).toBeInTheDocument();
    await waitFor(() =>
      expect(listNearbyFacilities).toHaveBeenCalledWith(
        expect.objectContaining({ latitude: 18.52, longitude: 73.85, radius_km: 25 }),
      ),
    );
    expect(await screen.findByText("2.4 km")).toBeInTheDocument();
  });

  it("searches for a place by name and focuses the map on it", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("Pune Referral Hospital");

    await user.type(screen.getByLabelText(/find a city or area/i), "Pune");
    const result = await screen.findByRole(
      "button",
      { name: /Pune, Maharashtra, India/ },
      { timeout: 3000 },
    );
    await user.click(result);

    await waitFor(() =>
      expect(screen.getByTestId("map-focus")).toHaveTextContent("18.5204,73.8567"),
    );
    expect(searchPlaces).toHaveBeenCalledWith("Pune", 5);
  });

  it("selects a facility from a map marker and highlights it", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("Pune Referral Hospital");

    await user.click(screen.getByRole("button", { name: "marker Pune Referral Hospital" }));

    expect(screen.getByTestId("map-selected")).toHaveTextContent("1");
    expect(screen.getByLabelText("Selected facility")).toHaveTextContent("Pune Referral Hospital");
  });

  it("reports facilities without stored coordinates instead of plotting them", async () => {
    vi.mocked(fetchAllFacilitiesForMap).mockResolvedValue([
      hospital,
      { ...clinic, latitude: Number.NaN, longitude: Number.NaN },
    ]);
    renderPage();

    expect(await screen.findByText(/no stored coordinates/i)).toBeInTheDocument();
    expect(screen.getByTestId("map-count")).toHaveTextContent("1");
    expect(screen.getByText("Chennai Primary Clinic")).toBeInTheDocument();
  });
});
