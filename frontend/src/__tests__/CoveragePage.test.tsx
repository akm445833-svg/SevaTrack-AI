import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { CoveragePage } from "@/pages/CoveragePage";
import {
  getGeoCoverage,
  getHierarchyChildren,
  getHierarchyStates,
} from "@/services/geoService";
import type { GeoCoverageResponse } from "@/types/api";

vi.mock("@/services/geoService", () => ({
  getGeoCoverage: vi.fn(),
  getHierarchyStates: vi.fn(),
  getHierarchyChildren: vi.fn(),
}));

const coverage: GeoCoverageResponse = {
  total_facilities: 1254,
  total_states: 3,
  total_districts: 8,
  total_cities: 12,
  with_locality: 410,
  with_postal_code: 320,
  generated_at: "2026-11-25T10:30:00",
  cached: false,
  note: "Counts are aggregated read-only from stored facility records.",
  cities: [
    {
      state: "Maharashtra",
      district: "Pune",
      city: "Pune",
      facility_count: 819,
      locality_count: 260,
      postal_code_count: 180,
      verified_count: 500,
      unverified_count: 319,
    },
    {
      state: "Karnataka",
      district: "Bengaluru Urban",
      city: "Bengaluru",
      facility_count: 435,
      locality_count: 150,
      postal_code_count: 140,
      verified_count: 300,
      unverified_count: 135,
    },
  ],
};

const hierarchyStates = {
  level: "state" as const,
  parent: null,
  nodes: [
    { name: "Maharashtra", level: "state" as const, facility_count: 819 },
    { name: "Karnataka", level: "state" as const, facility_count: 435 },
  ],
  generated_at: "2026-11-25T10:30:00",
  cached: false,
};

const districts = {
  level: "district" as const,
  parent: "Maharashtra",
  nodes: [{ name: "Pune", level: "district" as const, facility_count: 819 }],
  generated_at: "2026-11-25T10:30:00",
  cached: false,
};

const cities = {
  level: "city" as const,
  parent: "Pune",
  nodes: [{ name: "Pune", level: "city" as const, facility_count: 819 }],
  generated_at: "2026-11-25T10:30:00",
  cached: false,
};

describe("CoveragePage", () => {
  beforeEach(() => {
    vi.mocked(getGeoCoverage).mockReset();
    vi.mocked(getHierarchyStates).mockReset();
    vi.mocked(getHierarchyChildren).mockReset();
    vi.mocked(getGeoCoverage).mockResolvedValue(coverage);
    vi.mocked(getHierarchyStates).mockResolvedValue(hierarchyStates);
    vi.mocked(getHierarchyChildren).mockImplementation(async (parent, level) =>
      level === "district" && parent === "Maharashtra" ? districts : cities,
    );
  });

  it("renders aggregated coverage and per-city counts", async () => {
    render(<CoveragePage />);

    expect(await screen.findByText("1,254")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    const table = screen.getByLabelText("City coverage");
    expect(within(table).getByText("Bengaluru")).toBeInTheDocument();
    expect(within(table).getByText("819")).toBeInTheDocument();
    expect(within(table).getByText("435")).toBeInTheDocument();
    expect(screen.getByText(/generated/i)).toBeInTheDocument();
  });

  it("reports locality and PIN completeness without inferring missing values", async () => {
    render(<CoveragePage />);

    expect(await screen.findByText(/facilities with a locality/i)).toBeInTheDocument();
    expect(screen.getByText("410 / 1,254")).toBeInTheDocument();
    expect(screen.getByText("320 / 1,254")).toBeInTheDocument();
    expect(screen.getByText(/never treated as a locality/i)).toBeInTheDocument();
    expect(screen.getByText(/missing locality or PIN values are reported as absent/i)).toBeInTheDocument();
  });

  it("keeps the city table horizontally scrollable at narrow widths", async () => {
    render(<CoveragePage />);

    await screen.findByText("Bengaluru");
    const section = screen.getByLabelText("City coverage");
    expect(section.querySelector(".overflow-x-auto")).not.toBeNull();
    expect(section.querySelector("table")).not.toBeNull();
  });

  it("browses states, districts and cities read-only", async () => {
    render(<CoveragePage />);

    fireEvent.click(await screen.findByRole("button", { name: /Maharashtra/ }, { timeout: 3000 }));
    await waitFor(() =>
      expect(getHierarchyChildren).toHaveBeenCalledWith("Maharashtra", "district"),
    );
    fireEvent.click(await screen.findByRole("button", { name: /^Pune/ }, { timeout: 3000 }));
    await waitFor(() => expect(getHierarchyChildren).toHaveBeenCalledWith("Pune", "city"));
    expect(await screen.findByText(/Cities in Pune/i)).toBeInTheDocument();
  });

  it("shows an empty state when no facilities are stored", async () => {
    vi.mocked(getGeoCoverage).mockResolvedValue({
      ...coverage,
      total_facilities: 0,
      total_states: 0,
      total_districts: 0,
      total_cities: 0,
      with_locality: 0,
      with_postal_code: 0,
      cities: [],
    });
    vi.mocked(getHierarchyStates).mockResolvedValue({
      ...hierarchyStates,
      nodes: [],
    });

    render(<CoveragePage />);

    expect(await screen.findByText(/no facilities stored yet/i)).toBeInTheDocument();
    expect(await screen.findByText(/no states stored yet/i)).toBeInTheDocument();
  });

  it("offers a retry when coverage fails to load", async () => {
    vi.mocked(getGeoCoverage).mockRejectedValueOnce(new Error("network down"));

    render(<CoveragePage />);

    expect(await screen.findByText("Coverage unavailable")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
  });
});
