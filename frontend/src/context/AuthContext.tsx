import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import axios from "axios";
import type { EmailDeliveryStatus, User } from "@/types/api";
import {
  clearSession,
  fetchCurrentUser,
  getStoredRefreshToken,
  login as loginRequest,
  logoutRequest,
  readStoredUser,
  register as registerRequest,
  storeSession,
  type LoginPayload,
  type RegisterPayload,
} from "@/services/authService";
import { SESSION_EXPIRED_EVENT, TOKEN_KEY, USER_KEY } from "@/services/api";

export interface RegisterResult {
  user: User;
  verificationToken: string | null;
  verificationEmailSent: boolean;
  emailDelivery: EmailDeliveryStatus;
  emailMessage: string | null;
  emailRetryAfterSeconds: number | null;
}

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<RegisterResult>;
  logout: () => void;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => readStoredUser());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const handleExpired = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const stored = readStoredUser();
    if (!stored) {
      setLoading(false);
      return;
    }
    fetchCurrentUser()
      .then((fresh) => {
        if (cancelled) return;
        setUser(fresh);
        localStorage.setItem(USER_KEY, JSON.stringify(fresh));
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (axios.isAxiosError(error) && error.response?.status === 401) {
          clearSession();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    const session = await loginRequest(payload);
    const stored = storeSession(session);
    setUser(stored);
    return stored;
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const session = await registerRequest(payload);
    if (!session.access_token) {
      // Verification is required: no session is issued until the address is
      // confirmed. Keep the returned user for messaging only.
      clearSession();
      setUser(null);
      return {
        user: session.user,
        verificationToken: session.email_verification_token ?? null,
        verificationEmailSent: session.verification_email_sent ?? false,
        emailDelivery: session.email_delivery ?? "not_requested",
        emailMessage: session.email_message ?? null,
        emailRetryAfterSeconds: session.email_retry_after_seconds ?? null,
      };
    }
    const stored = storeSession(session);
    setUser(stored);
    return {
      user: stored,
      verificationToken: session.email_verification_token ?? null,
      verificationEmailSent: session.verification_email_sent ?? false,
      emailDelivery: session.email_delivery ?? "not_requested",
      emailMessage: session.email_message ?? null,
      emailRetryAfterSeconds: session.email_retry_after_seconds ?? null,
    };
  }, []);

  const logout = useCallback(() => {
    const accessToken = localStorage.getItem(TOKEN_KEY);
    const refreshToken = getStoredRefreshToken();
    if (accessToken || refreshToken) {
      // Fire-and-forget: local sign-out must not depend on the network.
      void logoutRequest(refreshToken, accessToken).catch(() => undefined);
    }
    clearSession();
    setUser(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, register, logout, isAdmin: user?.role === "admin" }),
    [user, loading, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
