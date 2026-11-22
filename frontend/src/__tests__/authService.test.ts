import { beforeEach, describe, expect, it } from "vitest";
import {
  clearSession,
  getStoredRefreshToken,
  readStoredUser,
  storeSession,
} from "@/services/authService";
import { REFRESH_KEY, TOKEN_KEY, USER_KEY } from "@/services/api";
import type { TokenResponse } from "@/types/api";

const session: TokenResponse = {
  access_token: "access-token",
  refresh_token: "rt_refresh",
  token_type: "bearer",
  expires_in: 3600,
  user: {
    id: 4,
    name: "Session Tester",
    email: "session@example.com",
    role: "citizen",
    created_at: "2026-11-22T10:00:00",
    email_verified: false,
  },
};

describe("auth session storage", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("persists the refresh token alongside the access token and user", () => {
    const user = storeSession(session);

    expect(user.email).toBe("session@example.com");
    expect(localStorage.getItem(TOKEN_KEY)).toBe("access-token");
    expect(localStorage.getItem(REFRESH_KEY)).toBe("rt_refresh");
    expect(readStoredUser()?.email).toBe("session@example.com");
    expect(getStoredRefreshToken()).toBe("rt_refresh");
  });

  it("drops a stale refresh token when a response omits one", () => {
    storeSession(session);
    storeSession({ ...session, refresh_token: null });

    expect(localStorage.getItem(TOKEN_KEY)).toBe("access-token");
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull();
  });

  it("clears every stored credential on sign-out", () => {
    storeSession(session);
    clearSession();

    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull();
    expect(localStorage.getItem(USER_KEY)).toBeNull();
    expect(readStoredUser()).toBeNull();
  });
});
