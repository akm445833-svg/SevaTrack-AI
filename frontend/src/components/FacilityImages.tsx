import { useState } from "react";
import { Camera, ImageOff, Loader2, Trash2, Upload } from "lucide-react";
import type { FacilityImage } from "@/types/api";
import { useFetch } from "@/hooks/useFetch";
import { useAuth } from "@/context/AuthContext";
import {
  deleteFacilityImage,
  facilityImageUrl,
  listFacilityImages,
  uploadFacilityImage,
} from "@/services/facilityService";
import { extractErrorMessage } from "@/services/api";
import { Badge } from "@/components/Badge";
import { InlineNotice, Spinner } from "@/components/Feedback";
import { formatBytes } from "@/utils/complaints";
import { formatDateTime } from "@/utils/format";

export function FacilityImages({ facilityId }: { facilityId: number }) {
  const { isAdmin } = useAuth();
  const images = useFetch(() => listFacilityImages(facilityId), [facilityId]);
  const [file, setFile] = useState<File | null>(null);
  const [caption, setCaption] = useState("");
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [brokenIds, setBrokenIds] = useState<number[]>([]);

  const resetForm = () => {
    setFile(null);
    setCaption("");
    const input = document.getElementById("facility-image-input") as HTMLInputElement | null;
    if (input) input.value = "";
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await uploadFacilityImage(facilityId, file, caption.trim() || undefined);
      resetForm();
      images.refetch();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (image: FacilityImage) => {
    setDeletingId(image.id);
    setError(null);
    try {
      await deleteFacilityImage(facilityId, image.id);
      images.refetch();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setDeletingId(null);
    }
  };

  const items = images.data ?? [];

  return (
    <div className="card-pad">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Camera className="h-4 w-4 text-brand-600" aria-hidden="true" />
            Facility photos
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Photographs uploaded by administrators. Historical facility photos only — they are not live
            status.
          </p>
        </div>
        <Badge tone="slate">{items.length} photos</Badge>
      </div>

      {error ? (
        <div className="mt-3">
          <InlineNotice tone="warning">{error}</InlineNotice>
        </div>
      ) : null}

      {isAdmin ? (
        <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-3">
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-0 flex-1">
              <label htmlFor="facility-image-input" className="label">
                Image file
              </label>
              <input
                id="facility-image-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="input py-1.5 text-sm"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
            </div>
            <div className="min-w-0 flex-1">
              <label htmlFor="facility-image-caption" className="label">
                Caption (optional)
              </label>
              <input
                id="facility-image-caption"
                type="text"
                className="input py-1.5 text-sm"
                maxLength={300}
                value={caption}
                placeholder="e.g. Main entrance ramp"
                onChange={(event) => setCaption(event.target.value)}
              />
            </div>
            <button
              type="button"
              className="btn-primary"
              disabled={!file || uploading}
              onClick={handleUpload}
            >
              {uploading ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Upload className="h-4 w-4" aria-hidden="true" />
              )}
              Upload
            </button>
          </div>
          <p className="mt-2 text-[11px] text-slate-500">
            JPEG, PNG or WebP. Files are validated on the server, renamed, and stored privately; only this
            facility&apos;s photos are streamed to visitors.
          </p>
        </div>
      ) : null}

      {images.loading ? (
        <div className="mt-4">
          <Spinner label="Loading photos…" />
        </div>
      ) : images.error ? (
        <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{images.error}</p>
      ) : items.length === 0 ? (
        <p className="mt-4 rounded-xl bg-slate-50 px-3 py-4 text-sm text-slate-500">
          No facility photos have been uploaded yet.
        </p>
      ) : (
        <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((image) => {
            const broken = brokenIds.includes(image.id);
            return (
              <li
                key={image.id}
                className="overflow-hidden rounded-xl border border-slate-200 bg-white"
              >
                <div className="grid h-40 place-items-center bg-slate-50">
                  {broken ? (
                    <span className="flex items-center gap-1.5 px-2 text-center text-xs text-slate-500">
                      <ImageOff className="h-4 w-4" aria-hidden="true" />
                      Preview unavailable
                    </span>
                  ) : (
                    <img
                      src={facilityImageUrl(facilityId, image.id)}
                      alt={image.caption ?? image.original_filename}
                      className="h-full w-full object-cover"
                      onError={() =>
                        setBrokenIds((current) =>
                          current.includes(image.id) ? current : [...current, image.id],
                        )
                      }
                    />
                  )}
                </div>
                <div className="space-y-1 px-3 py-2">
                  <div className="flex items-start justify-between gap-2">
                    <p
                      className="truncate text-xs font-semibold text-slate-800"
                      title={image.caption ?? image.original_filename}
                    >
                      {image.caption ?? image.original_filename}
                    </p>
                    {isAdmin ? (
                      <button
                        type="button"
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-red-600 hover:underline disabled:opacity-50"
                        disabled={deletingId === image.id}
                        onClick={() => handleDelete(image)}
                        aria-label={`Delete photo ${image.original_filename}`}
                      >
                        {deletingId === image.id ? (
                          <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                        ) : (
                          <Trash2 className="h-3 w-3" aria-hidden="true" />
                        )}
                        Delete
                      </button>
                    ) : null}
                  </div>
                  <p className="text-[11px] text-slate-500">
                    {formatBytes(image.size_bytes)} · {formatDateTime(image.created_at)}
                    {image.uploaded_by_name ? ` · ${image.uploaded_by_name}` : ""}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
