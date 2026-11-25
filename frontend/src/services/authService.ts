import type { MessageResponse, TokenResponse, User } from "@/types/api";
import { api, REFRESH_KEY, TOKEN_KEY, USER_KEY } from "./api";

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

export function storeSession(session: TokenResponse): User {
  if (!session.access_token) {
    throw new Error("The authentication response did not include an active session.");
  }
  localStorage.setItem(TOKEN_KEY, session.access_token);
  if (session.refresh_token) {
    localStorage.setItem(REFRESH_KEY, session.refresh_token);
  } else {
    localStorage.removeItem(REFRESH_KEY);
  }
  localStorage.setItem(USER_KEY, JSON.stringify(session.user));
  return session.user;
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function readStoredUser(): User | null {
  const token = localStorage.getItem(TOKEN_KEY);
  const raw = localStorage.getItem(USER_KEY);
  if (!token || !raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    clearSession();
    return null;
  }
}

export async function login(payload: LoginPayload): Promise<TokenResponse> {
  const { data } = await api.post<TokenResponse>("/api/v1/auth/login", payload);
  return data;
}

export async function register(payload: RegisterPayload): Promise<TokenResponse> {
  const { data } = await api.post<TokenResponse>("/api/v1/auth/register", payload);
  return data;
}

export async function fetchCurrentUser(): Promise<User> {
  const { data } = await api.get<User>("/api/v1/auth/me");
  return data;
}

export async function logoutRequest(
  refreshToken: string | null,
  accessToken: string | null,
): Promise<void> {
  await api.post(
    "/api/v1/auth/logout",
    { refresh_token: refreshToken },
    accessToken ? { headers: { Authorization: `Bearer ${accessToken}` } } : undefined,
  );
}

export async function requestPasswordReset(email: string): Promise<MessageResponse> {
  const { data } = await api.post<MessageResponse>(
    "/api/v1/auth/password-reset/request",
    { email },
  );
  return data;
}

export async function confirmPasswordReset(
  token: string,
  newPassword: string,
): Promise<MessageResponse> {
  const { data } = await api.post<MessageResponse>(
    "/api/v1/auth/password-reset/confirm",
    { token, new_password: newPassword },
  );
  return data;
}

export async function requestEmailVerification(email: string): Promise<MessageResponse> {
  const { data } = await api.post<MessageResponse>(
    "/api/v1/auth/verify-email/request",
    { email },
  );
  return data;
}

export async function confirmEmailVerification(token: string): Promise<MessageResponse> {
  const { data } = await api.post<MessageResponse>(
    "/api/v1/auth/verify-email/confirm",
    { token },
  );
  return data;
}
