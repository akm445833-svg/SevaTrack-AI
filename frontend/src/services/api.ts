import axios, {
  AxiosError,
  type InternalAxiosRequestConfig,
} from "axios";
import type { TokenResponse } from "@/types/api";

const LOCAL_API_BASE_URL = "http://127.0.0.1:8000";
// Default production behaviour is same-origin: the top-level Vercel rewrite
// sends /api/* and /health to the FastAPI service, so a relative URL avoids
// CORS entirely. When the frontend and API are deployed separately (Vercel
// frontend + Render backend), set VITE_API_BASE_URL to the API origin at build
// time and it takes precedence. A loopback URL is never shipped to production.
const SAME_ORIGIN_API_BASE_URL = "";

function normalizeConfiguredUrl(value: string): string {
  return value.trim().replace(/\/+$/, "").replace(/\/api\/v1$/, "");
}

function isLoopbackUrl(value: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(value);
}

export function productionApiBaseUrl(value: string): string {
  const normalized = normalizeConfiguredUrl(value);
  if (!normalized || isLoopbackUrl(normalized)) return SAME_ORIGIN_API_BASE_URL;
  return normalized;
}

export function normalizeApiBaseUrl(
  value: string,
  isProduction = import.meta.env.PROD,
): string {
  if (isProduction) return productionApiBaseUrl(value);
  const normalized = normalizeConfiguredUrl(value);
  if (normalized) return normalized;
  return LOCAL_API_BASE_URL;
}

const rawBase = import.meta.env.PROD
  ? (import.meta.env.VITE_API_BASE_URL ?? "")
  : (import.meta.env.VITE_API_BASE_URL ?? LOCAL_API_BASE_URL).trim();
export const API_BASE_URL = normalizeApiBaseUrl(rawBase);

export const TOKEN_KEY = "sevatrack.token";
export const REFRESH_KEY = "sevatrack.refresh";
export const USER_KEY = "sevatrack.user";
export const SESSION_EXPIRED_EVENT = "sevatrack:session-expired";

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

function clearStoredSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

// Single-flight refresh so concurrent 401s share one rotation request.
let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const refreshToken = localStorage.getItem(REFRESH_KEY);
      if (!refreshToken) throw new Error("No stored refresh token");
      const { data } = await axios.post<TokenResponse>(
        `${API_BASE_URL}/api/v1/auth/refresh`,
        { refresh_token: refreshToken },
        { timeout: 30_000 },
      );
      const access = data.access_token;
      if (!access) throw new Error("Refresh response did not include an access token");
      localStorage.setItem(TOKEN_KEY, access);
      if (data.refresh_token) localStorage.setItem(REFRESH_KEY, data.refresh_token);
      if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));
      return access;
    })().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

// These calls establish or replace the session, so a 401 from them is final.
const NO_REFRESH_PATHS = ["/auth/login", "/auth/register", "/auth/refresh"];

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetryableConfig | undefined;
    const url = config?.url ?? "";
    const isAuthCall = NO_REFRESH_PATHS.some((path) => url.includes(path));
    if (error.response?.status === 401 && config && !config._retry && !isAuthCall) {
      config._retry = true;
      try {
        const token = await refreshAccessToken();
        config.headers.Authorization = `Bearer ${token}`;
        return await api(config);
      } catch {
        clearStoredSession();
        window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      }
    }
    return Promise.reject(error);
  },
);

interface ValidationIssue {
  loc?: (string | number)[];
  msg?: string;
}

function formatValidationDetail(detail: unknown): string | null {
  if (!Array.isArray(detail)) return null;
  const messages = detail
    .map((issue: ValidationIssue) => {
      const field = issue.loc?.filter((part) => part !== "body").join(".");
      const message = issue.msg ?? "Invalid value";
      return field ? `${field}: ${message}` : message;
    })
    .filter(Boolean);
  return messages.length ? messages.join("; ") : null;
}

export function extractErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: unknown }>;
    const detail = axiosError.response?.data?.detail;
    if (typeof detail === "string") return detail;
    const formatted = formatValidationDetail(detail);
    if (formatted) return formatted;
    if (axiosError.code === "ECONNABORTED") {
      return "The request timed out. Please try again.";
    }
    if (!axiosError.response) {
      const target = API_BASE_URL || window.location.origin;
      return `Cannot reach the SevaTrack API at ${target}. Is the backend running?`;
    }
    return `Request failed with status ${axiosError.response.status}.`;
  }
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred.";
}
