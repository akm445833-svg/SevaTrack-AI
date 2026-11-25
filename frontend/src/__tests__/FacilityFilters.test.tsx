import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { FacilityFilters, DEFAULT_FILTERS } from "@/components/FacilityFilters";
import type { FacilityFiltersMeta } from "@/types/api";

const meta: FacilityFiltersMeta = {
  states: ["Maharashtra", "Punjab"],
  districts: [
    { state: "Maharashtra", district: "Pune" },
    { state: "Maharashtra", district: "Mumbai" },
    { state: "Punjab", district: "Ludhiana" },
  ],
  facility_types: [
    { facility_type: "Government Hospital", count: 52 },
    { facility_type: "Bus Station", count: 52 },
  ],
  verification_statuses: [
    { status: "verified", count: 1 },
    { status: "unverified", count: 1 },
  ],
  data_origins: [
    { origin: "official", count: 1 },
    { origin: "synthetic_demo", count: 1 },
  ],
  total: 2,
};

describe("FacilityFilters", () => {
  it("updates search values and resets districts when the state changes", async () => {
    const user = userEvent.setup();
    const changes: unknown[] = [];
    const { rerender } = render(
      <FacilityFilters
        value={{ ...DEFAULT_FILTERS, state: "Maharashtra", district: "Pune" }}
        meta={meta}
        onChange={(next) => changes.push(next)}
      />,
    );

    expect(screen.getByRole("option", { name: "Pune" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Ludhiana" })).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/^state$/i), "Punjab");
    expect(changes[0]).toMatchObject({ state: "Punjab", district: "" });

    await user.type(screen.getByLabelText(/^search$/i), "c");
    expect(changes[changes.length - 1]).toMatchObject({ search: "c" });

    rerender(<FacilityFilters value={{ ...DEFAULT_FILTERS, state: "Punjab" }} meta={meta} onChange={() => {}} />);
    expect(screen.getByRole("option", { name: "Ludhiana" })).toBeInTheDocument();
  }, 15000);

  it("surfaces provenance filters with counts and reports changes", async () => {
    const user = userEvent.setup();
    const changes: unknown[] = [];
    render(
      <FacilityFilters value={DEFAULT_FILTERS} meta={meta} onChange={(next) => changes.push(next)} />,
    );

    expect(screen.getByRole("option", { name: "Verified (1)" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Unverified (1)" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Synthetic demo (1)" })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/^verification$/i), "unverified");
    expect(changes[changes.length - 1]).toMatchObject({ verificationStatus: "unverified" });

    await user.selectOptions(screen.getByLabelText(/^data origin$/i), "synthetic_demo");
    expect(changes[changes.length - 1]).toMatchObject({ dataOrigin: "synthetic_demo" });
  });
});
