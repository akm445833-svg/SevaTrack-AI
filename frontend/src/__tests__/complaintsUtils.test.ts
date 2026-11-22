import { describe, expect, it } from "vitest";
import type { ComplaintEvent } from "@/types/api";
import {
  categoryLabel,
  complaintEventLabel,
  formatBytes,
  nextStatuses,
  priorityLabel,
  statusLabel,
} from "@/utils/complaints";

function event(action: string): ComplaintEvent {
  return {
    id: 1,
    actor_id: 1,
    actor_name: "Admin",
    actor_role: "admin",
    action,
    previous_status: null,
    new_status: null,
    note: null,
    created_at: "2026-11-22T10:00:00",
  };
}

describe("complaint utilities", () => {
  it("maps complaint codes to readable labels", () => {
    expect(categoryLabel("cleanliness_issue")).toBe("Cleanliness issue");
    expect(categoryLabel("safety_concern")).toBe("Safety concern");
    expect(statusLabel("under_review")).toBe("Under review");
    expect(statusLabel(null)).toBe("—");
    expect(priorityLabel("critical")).toBe("Critical");
    expect(priorityLabel(null)).toBe("Unset");
  });

  it("describes workflow and audit events", () => {
    expect(complaintEventLabel(event("resolved"))).toBe("Resolved");
    expect(complaintEventLabel(event("priority_changed"))).toBe("Priority updated");
    expect(complaintEventLabel(event("assignment_changed"))).toBe("Administrator assigned");
    expect(complaintEventLabel(event("note_added"))).toBe("Administrator note");
  });

  it("follows the server-side status transition map", () => {
    expect(nextStatuses("submitted")).toEqual(["under_review", "rejected"]);
    expect(nextStatuses("approved")).toEqual(["assigned", "in_progress"]);
    expect(nextStatuses("resolved")).toEqual(["closed"]);
    expect(nextStatuses("rejected")).toEqual([]);
    expect(nextStatuses("closed")).toEqual([]);
  });

  it("formats attachment sizes", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
  });
});
