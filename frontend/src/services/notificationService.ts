import type {
  AppNotification,
  NotificationListResponse,
  NotificationMarkAllResult,
  NotificationUnreadCount,
} from "@/types/api";
import { api } from "./api";

export async function listNotifications(
  unreadOnly = false,
  pageSize = 10,
): Promise<NotificationListResponse> {
  const { data } = await api.get<NotificationListResponse>("/api/v1/notifications", {
    params: { unread_only: unreadOnly, page_size: pageSize },
  });
  return data;
}

export async function getUnreadCount(): Promise<number> {
  const { data } = await api.get<NotificationUnreadCount>("/api/v1/notifications/unread-count");
  return data.unread;
}

export async function markNotificationRead(id: number): Promise<AppNotification> {
  const { data } = await api.post<AppNotification>(`/api/v1/notifications/${id}/read`);
  return data;
}

export async function markAllNotificationsRead(): Promise<NotificationMarkAllResult> {
  const { data } = await api.post<NotificationMarkAllResult>("/api/v1/notifications/read-all");
  return data;
}
