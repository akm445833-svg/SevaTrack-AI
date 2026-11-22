import { CheckCircle2, Circle, History, UserRound } from "lucide-react";
import type { ComplaintEvent } from "@/types/api";
import { complaintEventLabel, statusLabel } from "@/utils/complaints";
import { formatDateTime } from "@/utils/format";

export function ComplaintTimeline({ events }: { events: ComplaintEvent[] }) {
  if (events.length === 0) {
    return (
      <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-3 text-xs text-slate-500">
        <History className="h-4 w-4" aria-hidden="true" />
        No status updates recorded yet.
      </div>
    );
  }

  return (
    <ol className="relative space-y-4 border-l border-slate-200 pl-5">
      {events.map((event, index) => {
        const latest = index === events.length - 1;
        return (
          <li key={event.id} className="relative">
            <span
              className={`absolute -left-[27px] top-0.5 grid h-4 w-4 place-items-center rounded-full ring-4 ring-white ${
                latest ? "bg-brand-600 text-white" : "bg-slate-200 text-slate-500"
              }`}
              aria-hidden="true"
            >
              {latest ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : (
                <Circle className="h-2 w-2 fill-current" />
              )}
            </span>
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
              <p className="text-sm font-semibold text-slate-900">
                {complaintEventLabel(event)}
                {event.previous_status && event.new_status && event.previous_status !== event.new_status ? (
                  <span className="ml-2 text-xs font-normal text-slate-500">
                    {statusLabel(event.previous_status)} → {statusLabel(event.new_status)}
                  </span>
                ) : null}
              </p>
              <span className="text-[11px] text-slate-500">{formatDateTime(event.created_at)}</span>
            </div>
            <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-500">
              <UserRound className="h-3 w-3" aria-hidden="true" />
              {event.actor_name ?? "SevaTrack system"}
              <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                {event.actor_role}
              </span>
            </p>
            {event.note ? (
              <p className="mt-1 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700">
                {event.note}
              </p>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
