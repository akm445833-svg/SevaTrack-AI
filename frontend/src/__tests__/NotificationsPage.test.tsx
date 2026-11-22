import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { NotificationsPage } from "@/pages/NotificationsPage";
import {
  getNotificationPreferences,
  listFacilityWatches,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  unwatchFacility,
  updateNotificationPreferences,
} from "@/services/notificationService";
import type { AppNotification, NotificationPreference } from "@/types/api";

vi.mock("@/services/notificationService", () => ({
  getNotificationPreferences: vi.fn(),
  listFacilityWatches: vi.fn(),
  listNotifications: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  markNotificationRead: vi.fn(),
  unwatchFacility: vi.fn(),
  updateNotificationPreferences: vi.fn(),
  getFacilityWatch: vi.fn(),
  watchFacility: vi.fn(),
}));

const unreadItem: AppNotification = {
  id: 7,
  category: "facility",
  event: "facility_updated",
  title: "Facility updated: Pune District Hospital",
  message: "Facility details were updated by an administrator.",
  link: "/facilities/12",
  payload: { facility_id: 12 },
  is_read: false,
  created_at: "2026-11-22T10:00:00",
  read_at: null,
};

const preference: NotificationPreference = {
  in_app_enabled: true,
  email_enabled: false,
  muted_categories: [],
  categories: ["complaint", "facility", "service", "model", "system"],
  email_available: false,
  email_verified: false,
  message: "Email notifications are unavailable because no email provider is configured.",
};

function renderPage() {
  return render(
    <MemoryRouter>
      <NotificationsPage />
    </MemoryRouter>,
  );
}

describe("NotificationsPage", () => {
  beforeEach(() => {
    vi.mocked(listNotifications).mockResolvedValue({
      items: [unreadItem],
      total: 1,
      page: 1,
      page_size: 10,
      pages: 1,
      unread: 1,
    });
    vi.mocked(getNotificationPreferences).mockResolvedValue(preference);
    vi.mocked(listFacilityWatches).mockResolvedValue([]);
    vi.mocked(markNotificationRead).mockResolvedValue({ ...unreadItem, is_read: true });
    vi.mocked(markAllNotificationsRead).mockResolvedValue({ updated: 1, unread: 0 });
    vi.mocked(updateNotificationPreferences).mockResolvedValue(preference);
  });

  it("renders the inbox and marks an individual notification read", async () => {
    renderPage();

    expect(await screen.findByText("Facility updated: Pune District Hospital")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Facility updated/i })).toHaveAttribute(
      "href",
      "/facilities/12",
    );

    fireEvent.click(screen.getByRole("button", { name: /mark as read/i }));

    await waitFor(() => expect(markNotificationRead).toHaveBeenCalledWith(7));
  });

  it("marks all notifications read", async () => {
    renderPage();

    await screen.findByText("Facility updated: Pune District Hospital");
    fireEvent.click(screen.getByRole("button", { name: /mark all read/i }));

    await waitFor(() => expect(markAllNotificationsRead).toHaveBeenCalled());
  });

  it("explains when email delivery is unavailable and saves in-app preferences", async () => {
    renderPage();

    expect(
      await screen.findByText(/no email provider is configured/i),
    ).toBeInTheDocument();
    const emailToggle = screen.getByRole("checkbox", { name: /email notifications/i });
    expect(emailToggle).toBeDisabled();

    const inAppToggle = screen.getByRole("checkbox", { name: /in-app notifications/i });
    fireEvent.click(inAppToggle);
    fireEvent.click(screen.getByRole("button", { name: /save preferences/i }));

    await waitFor(() =>
      expect(updateNotificationPreferences).toHaveBeenCalledWith(
        expect.objectContaining({ in_app_enabled: false }),
      ),
    );
    expect(await screen.findByText(/preferences saved/i)).toBeInTheDocument();
  });

  it("lists watched facilities and allows unwatching", async () => {
    vi.mocked(listFacilityWatches).mockResolvedValue([
      {
        facility_id: 12,
        facility_name: "Pune District Hospital",
        facility_type: "Government Hospital",
        city: "Pune",
        state: "Maharashtra",
        verification_status: "verified",
        data_origin: "admin",
        created_at: "2026-11-20T08:00:00",
      },
    ]);
    vi.mocked(unwatchFacility).mockResolvedValue({
      facility_id: 12,
      watching: false,
      message: "You are no longer watching this facility.",
    });

    renderPage();

    expect(await screen.findByRole("link", { name: /^Pune District Hospital/ })).toHaveAttribute(
      "href",
      "/facilities/12",
    );
    fireEvent.click(screen.getByRole("button", { name: /stop watching Pune District Hospital/i }));

    await waitFor(() => expect(unwatchFacility).toHaveBeenCalledWith(12));
  });
});
