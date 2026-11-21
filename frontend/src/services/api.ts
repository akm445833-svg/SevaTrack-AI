import axios, { AxiosError } from "axios";

const rawBase = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").trim();
export const API_BASE_URL = rawBase.replace(/\/+$/, "");

export const TOKEN_KEY = "sevatrack.token";
export const USER_KEY = "sevatrack.user";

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
      return `Cannot reach the SevaTrack API at ${API_BASE_URL}. Is the backend running?`;
    }
    return `Request failed with status ${axiosError.response.status}.`;
  }
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred.";
}
