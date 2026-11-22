import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";
import {
  confirmEmailVerification,
  confirmPasswordReset,
  requestEmailVerification,
  requestPasswordReset,
} from "@/services/authService";

vi.mock("@/services/authService", () => ({
  requestPasswordReset: vi.fn(),
  confirmPasswordReset: vi.fn(),
  requestEmailVerification: vi.fn(),
  confirmEmailVerification: vi.fn(),
}));

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/login" element={<div>Login destination</div>} />
        <Route path="/dashboard" element={<div>Dashboard destination</div>} />
        <Route path="*" element={<div>Not found</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("password reset UI", () => {
  beforeEach(() => {
    vi.mocked(requestPasswordReset).mockReset();
    vi.mocked(confirmPasswordReset).mockReset();
  });

  it("shows a development reset link when the API returns a token", async () => {
    vi.mocked(requestPasswordReset).mockResolvedValue({
      message: "If an account exists for that address, a password reset link has been generated.",
      token: "st_reset_token",
    });
    renderAt("/forgot-password");

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "citizen@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send reset link/i }));

    expect(await screen.findByText(/generated/i)).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /continue to reset/i });
    expect(link).toHaveAttribute("href", "/reset-password?token=st_reset_token");
    expect(requestPasswordReset).toHaveBeenCalledWith("citizen@example.com");
  });

  it("requires a token before showing the reset form", () => {
    renderAt("/reset-password");
    expect(screen.getByText("Reset link missing")).toBeInTheDocument();
  });

  it("submits a valid new password and confirms success", async () => {
    vi.mocked(confirmPasswordReset).mockResolvedValue({
      message: "Password updated. Sign in with your new password.",
    });
    renderAt("/reset-password?token=st_reset_token");

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "BrandNewPass123" },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: "BrandNewPass123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /update password/i }));

    expect(await screen.findByText("Password updated")).toBeInTheDocument();
    expect(confirmPasswordReset).toHaveBeenCalledWith("st_reset_token", "BrandNewPass123");
  });

  it("blocks weak passwords before calling the API", () => {
    renderAt("/reset-password?token=st_reset_token");

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "weakpass" },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: "weakpass" },
    });
    fireEvent.click(screen.getByRole("button", { name: /update password/i }));

    expect(screen.getByRole("alert")).toHaveTextContent(/at least 10 characters/i);
    expect(confirmPasswordReset).not.toHaveBeenCalled();
  });
});

describe("email verification UI", () => {
  beforeEach(() => {
    vi.mocked(confirmEmailVerification).mockReset();
    vi.mocked(requestEmailVerification).mockReset();
  });

  it("confirms the token once and reports success", async () => {
    vi.mocked(confirmEmailVerification).mockResolvedValue({ message: "Email address verified" });
    renderAt("/verify-email?token=st_verify_token");

    expect(await screen.findByText("Email verified")).toBeInTheDocument();
    expect(confirmEmailVerification).toHaveBeenCalledTimes(1);
    expect(confirmEmailVerification).toHaveBeenCalledWith("st_verify_token");
  });

  it("requests a verification token when no token is present", async () => {
    vi.mocked(requestEmailVerification).mockResolvedValue({
      message: "If that address belongs to an unverified account, a verification link has been generated.",
      token: "st_new_token",
    });
    renderAt("/verify-email");

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "citizen@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send verification link/i }));

    await waitFor(() =>
      expect(requestEmailVerification).toHaveBeenCalledWith("citizen@example.com"),
    );
    const link = await screen.findByRole("link", { name: /verify now/i });
    expect(link).toHaveAttribute("href", "/verify-email?token=st_new_token");
  });
});
