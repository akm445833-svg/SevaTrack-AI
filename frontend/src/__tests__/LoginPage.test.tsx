import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import { LoginPage } from "@/pages/LoginPage";
import { clearSession, login } from "@/services/authService";

vi.mock("@/services/authService", async () => {
  const actual = await vi.importActual<typeof import("@/services/authService")>(
    "@/services/authService",
  );
  return { ...actual, login: vi.fn() };
});

const mockedLogin = vi.mocked(login);

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={["/login"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard" element={<div>Citizen dashboard destination</div>} />
          <Route path="/admin" element={<div>Admin destination</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("LoginPage", () => {
  beforeEach(() => {
    clearSession();
    mockedLogin.mockReset();
  });

  it("submits credentials and redirects citizens to the dashboard", async () => {
    mockedLogin.mockResolvedValue({
      access_token: "token",
      token_type: "bearer",
      user: {
        id: 7,
        name: "Test Citizen",
        email: "citizen@test.example.com",
        role: "citizen",
        created_at: "2026-01-01T00:00:00",
      },
    });

    const user = userEvent.setup();
    renderLogin();
    await user.type(screen.getByLabelText(/email address/i), "citizen@test.example.com");
    await user.type(screen.getByLabelText(/^password$/i), "Password123");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("Citizen dashboard destination")).toBeInTheDocument();
    expect(mockedLogin).toHaveBeenCalledWith({
      email: "citizen@test.example.com",
      password: "Password123",
    });
  }, 15000);

  it("shows an error message when the API rejects the credentials", async () => {
    mockedLogin.mockRejectedValue(new Error("Invalid email or password"));

    const user = userEvent.setup();
    renderLogin();
    await user.type(screen.getByLabelText(/email address/i), "wrong@test.example.com");
    await user.type(screen.getByLabelText(/^password$/i), "wrong-password");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  }, 15000);
});
