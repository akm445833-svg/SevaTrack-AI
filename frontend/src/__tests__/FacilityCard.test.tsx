import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { FacilityCard } from "@/components/FacilityCard";
import type { Facility } from "@/types/api";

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
  source_url: "https://registry.example.gov.in/pune",
  verification_status: "verified",
  data_origin: "official",
  verified_by: 3,
  verifier_name: "Test Admin",
  verified_at: "2026-11-20T09:00:00",
  last_verified_at: "2026-11-20T09:00:00",
  created_at: "2026-01-01T00:00:00",
  updated_at: "2026-01-02T00:00:00",
  latest_prediction: {
    availability_probability: 72.5,
    availability_class: "available",
    reliability_score: 81.2,
    failure_probability: 18.4,
    risk_category: "Low",
    confidence_score: 90.1,
    data_quality_score: 96.4,
    prediction_timestamp: "2026-11-21T12:00:00",
    model_version: "test-1.0",
  },
};

describe("FacilityCard", () => {
  it("renders facility details, predictions and a detail link", () => {
    render(
      <MemoryRouter>
        <FacilityCard facility={facility} />
      </MemoryRouter>,
    );

    expect(screen.getByText("Pune District Hospital")).toBeInTheDocument();
    expect(screen.getByText("Government Hospital")).toBeInTheDocument();
    expect(screen.getByText(/Pune, Pune, Maharashtra/)).toBeInTheDocument();
    expect(screen.getByText("72.5%")).toBeInTheDocument();
    expect(screen.getByText("81.2")).toBeInTheDocument();
    expect(screen.getByText("18.4%")).toBeInTheDocument();
    expect(screen.getByText(/low risk/i)).toBeInTheDocument();
    expect(screen.getByText("Official source")).toBeInTheDocument();
    expect(screen.getByText("Verified")).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute("href", "/facilities/12");
  });

  it("shows a fallback when no prediction snapshot exists", () => {
    render(
      <MemoryRouter>
        <FacilityCard facility={{ ...facility, latest_prediction: null }} />
      </MemoryRouter>,
    );
    expect(screen.getByText(/no prediction snapshot yet/i)).toBeInTheDocument();
    expect(screen.queryByText("72.5%")).not.toBeInTheDocument();
  });
});
