import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import {
  getUnreadCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/services/notificationService";
import type { AppNotification } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const POLL_INTERVAL_MS = 45_000;

function NotificationRow({
  item,
  onSelect,
}: {
  item: AppNotification;
  onSelect: (item: AppNotification) => void;
}) {
  const body = (
    <>
      <div className="flex items-start gap-2">
        <span
          className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
            item.is_read ? "bg-transparent" : "bg-brand-600"
          }`}
          aria-hidden="true"
        />
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900">{item.title}</p>
          <p className="mt-0.5 line-clamp-3 text-xs text-slate-600">{item.message}</p>
          <p className="mt-1 text-[11px] text-slate-400">{formatDateTime(item.created_at)}</p>
        </div>
      </div>
    </>
  );

  return (
    <li>
      {item.link ? (
        <Link
          to={item.link}
          onClick={() => onSelect(item)}
          className="block rounded-lg px-3 py-2.5 hover:bg-slate-50"
        >
          {body}
        </Link>
      ) : (
        <button
          type="button"
          onClick={() => onSelect(item)}
          className="block w-full rounded-lg px-3 py-2.5 text-left hover:bg-slate-50"
        >
          {body}
        </button>
      )}
    </li>
  );
}

export function NotificationsMenu() {
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [items, setItems] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const refreshUnread = useCallback(async () => {
    try {
      setUnread(await getUnreadCount());
    } catch {
      // The badge is best effort; the layout should never fail because of it.
    }
  }, []);

  useEffect(() => {
    void refreshUnread();
    const timer = window.setInterval(() => {
      void refreshUnread();
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [refreshUnread]);

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (event: PointerEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  const loadFeed = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listNotifications();
      setItems(data.items);
      setUnread(data.unread);
    } catch {
      setError("Notifications could not be loaded.");
    } finally {
      setLoading(false);
    }
  };

  const toggle = () => {
    const next = !open;
    setOpen(next);
    if (next) void loadFeed();
  };

  const handleSelect = async (item: AppNotification) => {
    setOpen(false);
    if (item.is_read) return;
    setItems((prev) => prev.map((entry) => (entry.id === item.id ? { ...entry, is_read: true } : entry)));
    setUnread((prev) => Math.max(0, prev - 1));
    try {
      await markNotificationRead(item.id);
    } catch {
      // Re-sync below so the badge reflects the server's view.
      void refreshUnread();
    }
  };

  const handleMarkAll = async () => {
    try {
      const result = await markAllNotificationsRead();
      setUnread(result.unread);
      setItems((prev) => prev.map((entry) => ({ ...entry, is_read: true })));
    } catch {
      setError("Notifications could not be updated.");
    }
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={toggle}
        className="btn-ghost relative"
        aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
        aria-expanded={open}
        aria-haspopup="true"
      >
        <Bell className="h-5 w-5" aria-hidden="true" />
        {unread > 0 ? (
          <span className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-brand-600 px-1 text-[10px] font-bold text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="absolute right-0 top-full z-50 mt-2 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-float sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-100 px-3 py-2.5">
            <p className="text-sm font-semibold text-slate-900">Notifications</p>
            <button
              type="button"
              onClick={handleMarkAll}
              disabled={unread === 0}
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:text-brand-900 disabled:cursor-not-allowed disabled:text-slate-300"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark all read
            </button>
          </div>

          <div className="max-h-96 overflow-y-auto p-1.5">
            {loading ? (
              <p className="px-3 py-6 text-center text-sm text-slate-500">Loading…</p>
            ) : error ? (
              <p className="px-3 py-6 text-center text-sm text-red-600">{error}</p>
            ) : items.length === 0 ? (
              <p className="px-3 py-6 text-center text-sm text-slate-500">No notifications yet.</p>
            ) : (
              <ul className="space-y-0.5">
                {items.map((item) => (
                  <NotificationRow key={item.id} item={item} onSelect={handleSelect} />
                ))}
              </ul>
            )}
          </div>
          <Link
            to="/notifications"
            onClick={() => setOpen(false)}
            className="block border-t border-slate-100 px-3 py-2.5 text-center text-xs font-semibold text-brand-700 hover:bg-slate-50"
          >
            Open notification center
          </Link>
        </div>
      ) : null}
    </div>
  );
}
