import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ComplaintTimeline } from "@/components/ComplaintTimeline";
import type { ComplaintEvent } from "@/types/api";

const events: ComplaintEvent[] = [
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
  {
    id: 2,
    actor_id: 1,
    actor_name: "Admin Rao",
    actor_role: "admin",
    action: "under_review",
    previous_status: "submitted",
    new_status: "under_review",
    note: "Inspecting the site tomorrow.",
    created_at: "2026-11-21T09:30:00",
  },
];

describe("ComplaintTimeline", () => {
  it("renders every status event with actor, transition and note", () => {
    render(<ComplaintTimeline events={events} />);

    expect(screen.getByText("Submitted")).toBeInTheDocument();
    expect(screen.getByText("Under review")).toBeInTheDocument();
    expect(screen.getByText(/Submitted → Under review/)).toBeInTheDocument();
    expect(screen.getByText("Asha Verma")).toBeInTheDocument();
    expect(screen.getByText("Admin Rao")).toBeInTheDocument();
    expect(screen.getByText("citizen")).toBeInTheDocument();
    expect(screen.getByText("admin")).toBeInTheDocument();
    expect(screen.getByText("Inspecting the site tomorrow.")).toBeInTheDocument();
  });

  it("shows an empty state when no history is recorded", () => {
    render(<ComplaintTimeline events={[]} />);
    expect(screen.getByText(/no status updates recorded yet/i)).toBeInTheDocument();
  });
});
