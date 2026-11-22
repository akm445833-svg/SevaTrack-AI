import type {
  AppNotification,
  FacilityWatch,
  FacilityWatchResult,
  NotificationListResponse,
  NotificationMarkAllResult,
  NotificationPreference,
  NotificationPreferenceUpdate,
  NotificationUnreadCount,
} from "@/types/api";
import { api } from "./api";

export async function listNotifications(
  unreadOnly = false,
  pageSize = 10,
  page = 1,
): Promise<NotificationListResponse> {
  const { data } = await api.get<NotificationListResponse>("/api/v1/notifications", {
    params: { unread_only: unreadOnly, page_size: pageSize, page },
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

export async function getNotificationPreferences(): Promise<NotificationPreference> {
  const { data } = await api.get<NotificationPreference>("/api/v1/notifications/preferences");
  return data;
}

export async function updateNotificationPreferences(
  payload: NotificationPreferenceUpdate,
): Promise<NotificationPreference> {
  const { data } = await api.patch<NotificationPreference>(
    "/api/v1/notifications/preferences",
    payload,
  );
  return data;
}

export async function listFacilityWatches(): Promise<FacilityWatch[]> {
  const { data } = await api.get<FacilityWatch[]>("/api/v1/notifications/watches");
  return data;
}

export async function getFacilityWatch(facilityId: number): Promise<FacilityWatchResult> {
  const { data } = await api.get<FacilityWatchResult>(`/api/v1/facilities/${facilityId}/watch`);
  return data;
}

export async function watchFacility(facilityId: number): Promise<FacilityWatchResult> {
  const { data } = await api.post<FacilityWatchResult>(`/api/v1/facilities/${facilityId}/watch`);
  return data;
}

export async function unwatchFacility(facilityId: number): Promise<FacilityWatchResult> {
  const { data } = await api.delete<FacilityWatchResult>(`/api/v1/facilities/${facilityId}/watch`);
  return data;
}
