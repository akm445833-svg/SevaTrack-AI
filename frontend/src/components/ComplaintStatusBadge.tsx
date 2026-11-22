import { Badge } from "@/components/Badge";
import type { ComplaintPriority, ComplaintStatus } from "@/types/api";
import {
  COMPLAINT_PRIORITY_TONES,
  COMPLAINT_STATUS_TONES,
  priorityLabel,
  statusLabel,
} from "@/utils/complaints";

export function ComplaintStatusBadge({ status }: { status: ComplaintStatus }) {
  return <Badge tone={COMPLAINT_STATUS_TONES[status]}>{statusLabel(status)}</Badge>;
}

export function ComplaintPriorityBadge({
  priority,
}: {
  priority: ComplaintPriority | null;
}) {
  if (!priority) return null;
  return (
    <Badge tone={COMPLAINT_PRIORITY_TONES[priority]}>
      {priorityLabel(priority)} priority
    </Badge>
  );
}
