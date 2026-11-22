import type {
  ComplaintCategory,
  ComplaintEvent,
  ComplaintPriority,
  ComplaintStatus,
} from "@/types/api";

export const COMPLAINT_CATEGORY_LABELS: Record<ComplaintCategory, string> = {
  unavailable: "Facility unavailable",
  damaged: "Damaged infrastructure",
  cleanliness_issue: "Cleanliness issue",
  maintenance_required: "Maintenance required",
  safety_concern: "Safety concern",
  other: "Other",
};

export const COMPLAINT_STATUS_LABELS: Record<ComplaintStatus, string> = {
  submitted: "Submitted",
  under_review: "Under review",
  approved: "Approved",
  rejected: "Rejected",
  assigned: "Assigned",
  in_progress: "In progress",
  resolved: "Resolved",
  closed: "Closed",
};

export const COMPLAINT_PRIORITY_LABELS: Record<ComplaintPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export type ComplaintTone = "brand" | "green" | "amber" | "red" | "slate" | "sky" | "violet";

export const COMPLAINT_STATUS_TONES: Record<ComplaintStatus, ComplaintTone> = {
  submitted: "slate",
  under_review: "sky",
  approved: "brand",
  rejected: "red",
  assigned: "violet",
  in_progress: "amber",
  resolved: "green",
  closed: "slate",
};

export const COMPLAINT_PRIORITY_TONES: Record<ComplaintPriority, ComplaintTone> = {
  low: "slate",
  medium: "sky",
  high: "amber",
  critical: "red",
};

export const COMPLAINT_TRANSITIONS: Record<ComplaintStatus, ComplaintStatus[]> = {
  submitted: ["under_review", "rejected"],
  under_review: ["approved", "rejected"],
  approved: ["assigned", "in_progress"],
  assigned: ["in_progress"],
  in_progress: ["resolved"],
  resolved: ["closed"],
  rejected: [],
  closed: [],
};

export function categoryLabel(category: string): string {
  return COMPLAINT_CATEGORY_LABELS[category as ComplaintCategory] ?? category;
}

export function statusLabel(status: string | null): string {
  if (!status) return "—";
  return COMPLAINT_STATUS_LABELS[status as ComplaintStatus] ?? status.replaceAll("_", " ");
}

export function priorityLabel(priority: string | null): string {
  if (!priority) return "Unset";
  return COMPLAINT_PRIORITY_LABELS[priority as ComplaintPriority] ?? priority;
}

export function complaintEventLabel(event: ComplaintEvent): string {
  if (event.action === "priority_changed") return "Priority updated";
  if (event.action === "assignment_changed") return "Administrator assigned";
  if (event.action === "note_added") return "Administrator note";
  return statusLabel(event.action);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function nextStatuses(
  current: ComplaintStatus,
  transitions?: Record<ComplaintStatus, ComplaintStatus[]>,
): ComplaintStatus[] {
  return transitions?.[current] ?? COMPLAINT_TRANSITIONS[current] ?? [];
}
