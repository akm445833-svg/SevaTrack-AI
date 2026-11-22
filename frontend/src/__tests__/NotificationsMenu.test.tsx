import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { NotificationsMenu } from "@/components/NotificationsMenu";
import {
  getUnreadCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/services/notificationService";
import type { AppNotification } from "@/types/api";

vi.mock("@/services/notificationService", () => ({
  getUnreadCount: vi.fn(),
  listNotifications: vi.fn(),
  markNotificationRead: vi.fn(),
  markAllNotificationsRead: vi.fn(),
}));

const unreadItem: AppNotification = {
  id: 7,
  category: "complaint",
  event: "complaint_status_changed",
  title: "Complaint ST-20261122-ABCDEF: under review",
  message: "Complaint ST-20261122-ABCDEF moved from 'submitted' to 'under review'.",
  link: "/complaints/3",
  payload: { complaint_id: 3 },
  is_read: false,
  created_at: "2026-11-22T10:00:00",
  read_at: null,
};

function renderMenu() {
  return render(
    <MemoryRouter>
      <NotificationsMenu />
    </MemoryRouter>,
  );
}

describe("NotificationsMenu", () => {
  beforeEach(() => {
    vi.mocked(getUnreadCount).mockResolvedValue(1);
    vi.mocked(listNotifications).mockResolvedValue({
      items: [unreadItem],
      total: 1,
      page: 1,
      page_size: 10,
      pages: 1,
      unread: 1,
    });
    vi.mocked(markNotificationRead).mockResolvedValue({ ...unreadItem, is_read: true });
    vi.mocked(markAllNotificationsRead).mockResolvedValue({ updated: 1, unread: 0 });
  });

  it("shows the unread badge and marks a notification read on selection", async () => {
    renderMenu();

    const bell = await screen.findByRole("button", { name: /notifications, 1 unread/i });
    fireEvent.click(bell);

    expect((await screen.findAllByText(/under review/i)).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("link", { name: /under review/i }));

    await waitFor(() => expect(markNotificationRead).toHaveBeenCalledWith(7));
  });

  it("marks all notifications read from the menu", async () => {
    renderMenu();

    fireEvent.click(await screen.findByRole("button", { name: /notifications, 1 unread/i }));
    expect((await screen.findAllByText(/under review/i)).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: /mark all read/i }));

    await waitFor(() => expect(markAllNotificationsRead).toHaveBeenCalled());
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^notifications$/i })).toBeInTheDocument(),
    );
  });

  it("renders an empty state when there are no notifications", async () => {
    vi.mocked(getUnreadCount).mockResolvedValue(0);
    vi.mocked(listNotifications).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      pages: 0,
      unread: 0,
    });

    renderMenu();
    fireEvent.click(await screen.findByRole("button", { name: /^notifications$/i }));

    expect(await screen.findByText(/no notifications yet/i)).toBeInTheDocument();
  });
});
