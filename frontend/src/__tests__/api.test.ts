import { describe, expect, it } from "vitest";
import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import { API_BASE_URL, extractErrorMessage } from "@/services/api";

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
