import { useEffect, useState } from "react";
import { Download, ImageOff, Loader2, Lock } from "lucide-react";
import type { ComplaintAttachment } from "@/types/api";
import { fetchComplaintAttachment } from "@/services/complaintService";
import { extractErrorMessage } from "@/services/api";
import { formatBytes } from "@/utils/complaints";

interface AttachmentState {
  url: string | null;
  loading: boolean;
  error: string | null;
}

function AttachmentCard({
  complaintId,
  attachment,
  scope,
}: {
  complaintId: number;
  attachment: ComplaintAttachment;
  scope: "citizen" | "admin";
}) {
  const [state, setState] = useState<AttachmentState>({
    url: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    let objectUrl: string | null = null;
    setState({ url: null, loading: true, error: null });
    fetchComplaintAttachment(complaintId, attachment.id, scope)
      .then((blob) => {
        if (cancelled) return;
        if (typeof URL.createObjectURL === "function") {
          objectUrl = URL.createObjectURL(blob);
          setState({ url: objectUrl, loading: false, error: null });
        } else {
          setState({ url: null, loading: false, error: null });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setState({ url: null, loading: false, error: extractErrorMessage(error) });
        }
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [complaintId, attachment.id, scope]);

  return (
    <figure className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="grid h-36 place-items-center bg-slate-50">
        {state.loading ? (
          <Loader2 className="h-5 w-5 animate-spin text-slate-400" aria-hidden="true" />
        ) : state.error ? (
          <span className="flex items-center gap-1.5 px-2 text-center text-xs text-red-600">
            <ImageOff className="h-4 w-4 shrink-0" aria-hidden="true" />
            {state.error}
          </span>
        ) : state.url ? (
          <img
            src={state.url}
            alt={attachment.original_filename}
            className="h-full w-full object-cover"
          />
        ) : (
          <ImageOff className="h-5 w-5 text-slate-400" aria-hidden="true" />
        )}
      </div>
      <figcaption className="space-y-1 px-2.5 py-2">
        <p className="truncate text-xs font-semibold text-slate-800" title={attachment.original_filename}>
          {attachment.original_filename}
        </p>
        <div className="flex items-center justify-between text-[11px] text-slate-500">
          <span>{formatBytes(attachment.size_bytes)}</span>
          {state.url ? (
            <a
              href={state.url}
              download={attachment.original_filename}
              className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
            >
              <Download className="h-3 w-3" aria-hidden="true" />
              Download
            </a>
          ) : null}
        </div>
      </figcaption>
    </figure>
  );
}

export function AttachmentGallery({
  complaintId,
  attachments,
  scope,
}: {
  complaintId: number;
  attachments: ComplaintAttachment[];
  scope: "citizen" | "admin";
}) {
  if (attachments.length === 0) {
    return <p className="text-sm text-slate-500">No photo attachments were supplied.</p>;
  }
  return (
    <div className="space-y-2">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {attachments.map((attachment) => (
          <AttachmentCard
            key={attachment.id}
            complaintId={complaintId}
            attachment={attachment}
            scope={scope}
          />
        ))}
      </div>
      <p className="flex items-center gap-1.5 text-[11px] text-slate-500">
        <Lock className="h-3 w-3" aria-hidden="true" />
        Attachments are private. They are streamed only to the reporting citizen and administrators.
      </p>
    </div>
  );
}
