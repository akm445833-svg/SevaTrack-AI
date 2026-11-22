import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bell,
  BellRing,
  Building2,
  CheckCheck,
  EyeOff,
  Mail,
  RefreshCw,
  Star,
  Trash2,
} from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { extractErrorMessage } from "@/services/api";
import {
  getNotificationPreferences,
  listFacilityWatches,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  unwatchFacility,
  updateNotificationPreferences,
} from "@/services/notificationService";
import type { AppNotification, NotificationPreferenceUpdate } from "@/types/api";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { formatDateTime } from "@/utils/format";

const CATEGORY_LABELS: Record<string, string> = {
  complaint: "Complaints",
  facility: "Facility updates",
  service: "Service alerts",
  model: "Model activity",
  system: "System",
};

const CATEGORY_TONES: Record<string, "brand" | "green" | "amber" | "red" | "slate" | "sky" | "violet"> = {
  complaint: "amber",
  facility: "brand",
  service: "red",
  model: "violet",
  system: "slate",
};

function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category;
}

function NotificationCard({
  item,
  onMarkRead,
}: {
  item: AppNotification;
  onMarkRead: (item: AppNotification) => void;
}) {
  const body = (
    <>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2">
            <Badge tone={CATEGORY_TONES[item.category] ?? "slate"}>{categoryLabel(item.category)}</Badge>
            {!item.is_read ? <span className="text-[11px] font-semibold text-brand-700">Unread</span> : null}
          </p>
          <h3 className="mt-1.5 text-sm font-semibold text-slate-900">{item.title}</h3>
          <p className="mt-0.5 text-xs text-slate-600">{item.message}</p>
          <p className="mt-1 text-[11px] text-slate-400">{formatDateTime(item.created_at)}</p>
        </div>
      </div>
    </>
  );

  return (
    <li
      className={`rounded-xl border px-4 py-3 ${
        item.is_read ? "border-slate-100 bg-white" : "border-brand-100 bg-brand-50/40"
      }`}
    >
      <div className="flex items-start gap-3">
        <span
          className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
            item.is_read ? "bg-slate-200" : "bg-brand-600"
          }`}
          aria-hidden="true"
        />
        <div className="min-w-0 flex-1">
          {item.link ? (
            <Link to={item.link} className="block hover:opacity-80">
              {body}
            </Link>
          ) : (
            body
          )}
          {!item.is_read ? (
            <button
              type="button"
              className="mt-2 text-xs font-semibold text-brand-700 hover:underline"
              onClick={() => onMarkRead(item)}
            >
              Mark as read
            </button>
          ) : null}
        </div>
      </div>
    </li>
  );
}

export function NotificationsPage() {
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const feed = useFetch(() => listNotifications(unreadOnly, 10, page), [page, unreadOnly]);
  const preferences = useFetch(getNotificationPreferences, []);
  const watches = useFetch(listFacilityWatches, []);

  const [form, setForm] = useState<NotificationPreferenceUpdate>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [unwatching, setUnwatching] = useState<number | null>(null);

  useEffect(() => {
    if (!preferences.data) return;
    setForm({
      in_app_enabled: preferences.data.in_app_enabled,
      email_enabled: preferences.data.email_enabled,
      muted_categories: preferences.data.muted_categories,
    });
  }, [preferences.data]);

  const handleMarkRead = async (item: AppNotification) => {
    try {
      await markNotificationRead(item.id);
    } finally {
      feed.refetch();
    }
  };

  const handleMarkAll = async () => {
    await markAllNotificationsRead();
    feed.refetch();
  };

  const toggleMuted = (category: string, muted: boolean) => {
    setForm((prev) => {
      const current = new Set(prev.muted_categories ?? preferences.data?.muted_categories ?? []);
      if (muted) current.add(category);
      else current.delete(category);
      return { ...prev, muted_categories: Array.from(current) };
    });
  };

  const handleSavePreferences = async () => {
    setSaving(true);
    setSaveError(null);
    setSaveMessage(null);
    try {
      await updateNotificationPreferences(form);
      setSaveMessage("Notification preferences saved.");
      preferences.refetch();
    } catch (error) {
      setSaveError(extractErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  const handleUnwatch = async (facilityId: number) => {
    setUnwatching(facilityId);
    try {
      await unwatchFacility(facilityId);
      watches.refetch();
    } finally {
      setUnwatching(null);
    }
  };

  const muted = new Set(form.muted_categories ?? []);
  const pref = preferences.data;
  const items = feed.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <Bell className="h-6 w-6 text-brand-700" aria-hidden="true" />
            Notification center
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Complaint updates, facility changes and service alerts. Email delivery only happens when an
            administrator configures an email provider.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" className="btn-secondary" onClick={() => feed.refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </button>
          <button
            type="button"
            className="btn-primary"
            onClick={handleMarkAll}
            disabled={(feed.data?.unread ?? 0) === 0}
          >
            <CheckCheck className="h-4 w-4" aria-hidden="true" />
            Mark all read
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card-pad lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-slate-900">Inbox</h3>
            <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-0.5" role="group" aria-label="Filter notifications">
              <button
                type="button"
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  unreadOnly ? "text-slate-600" : "bg-white text-slate-900 shadow-sm"
                }`}
                onClick={() => {
                  setUnreadOnly(false);
                  setPage(1);
                }}
                aria-pressed={!unreadOnly}
              >
                All
              </button>
              <button
                type="button"
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  unreadOnly ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
                }`}
                onClick={() => {
                  setUnreadOnly(true);
                  setPage(1);
                }}
                aria-pressed={unreadOnly}
              >
                Unread{feed.data ? ` (${feed.data.unread})` : ""}
              </button>
            </div>
          </div>

          {feed.loading ? (
            <Spinner label="Loading notifications…" />
          ) : feed.error ? (
            <div className="mt-4">
              <ErrorState message={feed.error} onRetry={feed.refetch} />
            </div>
          ) : items.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title={unreadOnly ? "No unread notifications" : "No notifications yet"}
                description="Updates about your reports and watched facilities will appear here."
              />
            </div>
          ) : (
            <>
              <ul className="mt-4 space-y-2">
                {items.map((item) => (
                  <NotificationCard key={item.id} item={item} onMarkRead={handleMarkRead} />
                ))}
              </ul>
              <div className="mt-4">
                <Pagination
                  page={feed.data?.page ?? 1}
                  pages={feed.data?.pages ?? 1}
                  total={feed.data?.total}
                  onPageChange={setPage}
                />
              </div>
            </>
          )}
        </div>

        <div className="space-y-6">
          <div className="card-pad">
            <div className="flex items-center gap-2">
              <BellRing className="h-4 w-4 text-brand-600" aria-hidden="true" />
              <h3 className="text-base font-semibold text-slate-900">Preferences</h3>
            </div>
            {preferences.loading ? (
              <Spinner label="Loading preferences…" />
            ) : preferences.error ? (
              <div className="mt-3">
                <ErrorState message={preferences.error} onRetry={preferences.refetch} />
              </div>
            ) : pref ? (
              <div className="mt-4 space-y-4">
                <label className="flex items-start gap-3">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600"
                    checked={form.in_app_enabled ?? true}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, in_app_enabled: event.target.checked }))
                    }
                  />
                  <span>
                    <span className="block text-sm font-medium text-slate-800">In-app notifications</span>
                    <span className="block text-xs text-slate-500">
                      Show updates in this inbox and the header bell.
                    </span>
                  </span>
                </label>

                <label className="flex items-start gap-3">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 disabled:opacity-50"
                    checked={form.email_enabled ?? false}
                    disabled={!pref.email_available || !pref.email_verified}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, email_enabled: event.target.checked }))
                    }
                  />
                  <span>
                    <span className="flex items-center gap-1.5 text-sm font-medium text-slate-800">
                      <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                      Email notifications
                    </span>
                    <span className="block text-xs text-slate-500">{pref.message}</span>
                  </span>
                </label>

                <div>
                  <p className="flex items-center gap-1.5 text-sm font-medium text-slate-800">
                    <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                    Muted categories
                  </p>
                  <p className="text-xs text-slate-500">Muted categories are never delivered.</p>
                  <div className="mt-2 space-y-1.5">
                    {pref.categories.map((category) => (
                      <label key={category} className="flex items-center gap-2 text-sm text-slate-700">
                        <input
                          type="checkbox"
                          className="h-4 w-4 rounded border-slate-300 text-brand-600"
                          checked={muted.has(category)}
                          onChange={(event) => toggleMuted(category, event.target.checked)}
                        />
                        {categoryLabel(category)}
                      </label>
                    ))}
                  </div>
                </div>

                {saveError ? <InlineNotice tone="warning">{saveError}</InlineNotice> : null}
                {saveMessage ? <InlineNotice tone="success">{saveMessage}</InlineNotice> : null}

                <button
                  type="button"
                  className="btn-primary w-full"
                  onClick={handleSavePreferences}
                  disabled={saving}
                >
                  {saving ? "Saving…" : "Save preferences"}
                </button>
              </div>
            ) : null}
          </div>

          <div className="card-pad">
            <div className="flex items-center gap-2">
              <Star className="h-4 w-4 text-amber-500" aria-hidden="true" />
              <h3 className="text-base font-semibold text-slate-900">Watched facilities</h3>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Get alerts when details or verification status change on facilities you follow.
            </p>
            {watches.loading ? (
              <Spinner label="Loading watch list…" />
            ) : watches.error ? (
              <div className="mt-3">
                <ErrorState message={watches.error} onRetry={watches.refetch} />
              </div>
            ) : (watches.data?.length ?? 0) === 0 ? (
              <p className="mt-3 rounded-xl bg-slate-50 px-3 py-4 text-sm text-slate-500">
                You are not watching any facilities yet. Open a facility and use “Watch for updates”.
              </p>
            ) : (
              <ul className="mt-3 space-y-2">
                {watches.data?.map((watch) => (
                  <li
                    key={watch.facility_id}
                    className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2"
                  >
                    <div className="min-w-0">
                      <Link
                        to={`/facilities/${watch.facility_id}`}
                        className="flex items-center gap-1.5 truncate text-sm font-medium text-slate-900 hover:text-brand-700"
                      >
                        <Building2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        {watch.facility_name}
                      </Link>
                      <p className="text-[11px] text-slate-500">
                        {watch.city}, {watch.state} · watching since {formatDateTime(watch.created_at)}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="btn-ghost shrink-0 px-2 py-1 text-xs text-red-600 hover:bg-red-50"
                      onClick={() => handleUnwatch(watch.facility_id)}
                      disabled={unwatching === watch.facility_id}
                      aria-label={`Stop watching ${watch.facility_name}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Stop
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
