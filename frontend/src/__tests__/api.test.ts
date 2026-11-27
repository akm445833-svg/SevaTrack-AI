import { describe, expect, it } from "vitest";
import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import { API_BASE_URL, extractErrorMessage, normalizeApiBaseUrl } from "@/services/api";

function axiosErrorWithResponse(status: number, detail: unknown): AxiosError {
  const response = {
    data: { detail },
    status,
    statusText: "Error",
    headers: {},
    config: { headers: new AxiosHeaders() },
  } as AxiosResponse;
  return new AxiosError("Request failed", "ERR_BAD_RESPONSE", undefined, undefined, response);
}

describe("normalizeApiBaseUrl", () => {
  it("accepts an origin or an origin that already includes the API prefix", () => {
    expect(normalizeApiBaseUrl("https://api.example.com")).toBe("https://api.example.com");
    expect(normalizeApiBaseUrl("https://api.example.com/api/v1/")).toBe(
      "https://api.example.com",
    );
  });

  it("falls back to the local API for a blank value", () => {
    expect(normalizeApiBaseUrl("  ")).toBe("http://127.0.0.1:8000");
  });

  it("uses the same-origin API in production when nothing is configured", () => {
    expect(normalizeApiBaseUrl("", true)).toBe("");
    expect(normalizeApiBaseUrl("   ", true)).toBe("");
  });

  it("uses a configured production API origin (Vercel frontend + Render backend)", () => {
    expect(normalizeApiBaseUrl("https://sevatrack-ai.onrender.com", true)).toBe(
      "https://sevatrack-ai.onrender.com",
    );
    expect(normalizeApiBaseUrl("https://sevatrack-ai.onrender.com/api/v1/", true)).toBe(
      "https://sevatrack-ai.onrender.com",
    );
  });

  it("never ships a loopback API origin to production", () => {
    expect(normalizeApiBaseUrl("http://127.0.0.1:8000", true)).toBe("");
    expect(normalizeApiBaseUrl("http://localhost:5173", true)).toBe("");
  });

  it("allows a configured API origin for local development", () => {
    expect(normalizeApiBaseUrl("https://api.example.com", false)).toBe(
      "https://api.example.com",
    );
  });
});

describe("extractErrorMessage", () => {
  it("returns the FastAPI detail string for error responses", () => {
    expect(extractErrorMessage(axiosErrorWithResponse(404, "Facility 999 was not found"))).toBe(
      "Facility 999 was not found",
    );
  });

  it("formats validation error arrays into field messages", () => {
    const error = axiosErrorWithResponse(422, [
      { loc: ["body", "facility_id"], msg: "Field required" },
      { loc: ["body", "horizon_days"], msg: "Input should be 7" },
    ]);
    expect(extractErrorMessage(error)).toBe(
      "facility_id: Field required; horizon_days: Input should be 7",
    );
  });

  it("explains network failures with the configured API base URL", () => {
    const error = new AxiosError("Network Error", "ERR_NETWORK");
    expect(extractErrorMessage(error)).toContain(API_BASE_URL);
  });

  it("falls back to the error message for non-axios errors", () => {
    expect(extractErrorMessage(new Error("Unexpected failure"))).toBe("Unexpected failure");
  });
});
