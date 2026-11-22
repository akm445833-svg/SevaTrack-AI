import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AdminUsersPage } from "@/pages/AdminUsersPage";
import {
  getAuditActions,
  listAuditLogs,
  listUsers,
  updateUser,
} from "@/services/adminService";
import type { AuditLogEntry, User } from "@/types/api";

const admin: User = {
  id: 1,
  name: "Admin Rao",
  email: "admin@test.example.com",
  role: "admin",
  created_at: "2026-11-01T09:00:00",
  email_verified: true,
  is_locked: false,
  is_disabled: false,
  last_login_at: "2026-11-22T10:00:00",
  failed_login_attempts: 0,
};

const citizen: User = {
  id: 2,
  name: "Test Citizen",
  email: "citizen@test.example.com",
  role: "citizen",
  created_at: "2026-11-10T09:00:00",
  email_verified: false,
  is_locked: false,
  is_disabled: false,
  last_login_at: null,
  failed_login_attempts: 2,
};

const auditEntry: AuditLogEntry = {
  id: 99,
  actor_id: 1,
  actor_email: "admin@test.example.com",
  actor_role: "admin",
  action: "password_reset",
  target_type: "user",
  target_id: "2",
  detail: "Password reset completed",
  ip_address: "127.0.0.1",
  created_at: "2026-11-22T10:05:00",
};

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: 1,
      name: "Admin Rao",
      email: "admin@test.example.com",
      role: "admin",
      created_at: "2026-11-01T09:00:00",
    },
    loading: false,
    isAdmin: true,
  }),
}));

vi.mock("@/services/adminService", () => ({
  listUsers: vi.fn(),
  updateUser: vi.fn(),
  listAuditLogs: vi.fn(),
  getAuditActions: vi.fn(),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <AdminUsersPage />
    </MemoryRouter>,
  );
}

describe("AdminUsersPage", () => {
  beforeEach(() => {
    vi.mocked(listUsers).mockReset().mockResolvedValue({
      items: [admin, citizen],
      total: 2,
      page: 1,
      page_size: 20,
      pages: 1,
    });
    vi.mocked(updateUser).mockReset();
    vi.mocked(listAuditLogs).mockReset().mockResolvedValue({
      items: [auditEntry],
      total: 1,
      page: 1,
      page_size: 20,
      pages: 1,
    });
    vi.mocked(getAuditActions).mockReset().mockResolvedValue(["login_success", "password_reset"]);
  });

  it("lists accounts and protects the signed-in administrator's own row", async () => {
    renderPage();

    expect(await screen.findByText("Test Citizen")).toBeInTheDocument();
    expect(screen.getByText("2 failed attempts")).toBeInTheDocument();

    const ownRole = screen.getByLabelText("Role for admin@test.example.com");
    expect(ownRole).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: "Disable account admin@test.example.com" }),
    ).not.toBeInTheDocument();
  });

  it("changes another user's role", async () => {
    vi.mocked(updateUser).mockResolvedValue({ ...citizen, role: "admin" });
    renderPage();

    const roleSelect = await screen.findByLabelText("Role for citizen@test.example.com");
    fireEvent.change(roleSelect, { target: { value: "admin" } });

    await waitFor(() =>
      expect(updateUser).toHaveBeenCalledWith(2, { role: "admin" }),
    );
    expect(await screen.findByText(/role set to admin/i)).toBeInTheDocument();
  });

  it("disables another user's account", async () => {
    vi.mocked(updateUser).mockResolvedValue({ ...citizen, is_disabled: true, is_locked: false });
    renderPage();

    const disable = await screen.findByRole("button", {
      name: "Disable account citizen@test.example.com",
    });
    fireEvent.click(disable);

    await waitFor(() =>
      expect(updateUser).toHaveBeenCalledWith(2, { is_locked: true }),
    );
    expect(await screen.findByText(/account disabled/i)).toBeInTheDocument();
  });

  it("shows the audit trail with formatted actions", async () => {
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name: /audit log/i }));

    expect(await screen.findByText("password reset")).toBeInTheDocument();
    expect(screen.getByText("Password reset completed")).toBeInTheDocument();
    expect(screen.getByText("127.0.0.1")).toBeInTheDocument();
    expect(getAuditActions).toHaveBeenCalled();
  });
});
