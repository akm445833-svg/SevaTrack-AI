import { describe, expect, it } from "vitest";
import { availabilityBucket, formatDistance } from "@/utils/geo";

describe("geo utilities", () => {
  it("formats distances below a kilometre in metres", () => {
    expect(formatDistance(0)).toBe("10 m");
    expect(formatDistance(0.42)).toBe("420 m");
    expect(formatDistance(2.44)).toBe("2.4 km");
    expect(formatDistance(18.6)).toBe("19 km");
    expect(formatDistance(null)).toBe("—");
    expect(formatDistance(Number.NaN)).toBe("—");
  });

  it("buckets predicted availability at the documented 50% threshold", () => {
    expect(availabilityBucket(90)).toBe("available");
    expect(availabilityBucket(50)).toBe("available");
    expect(availabilityBucket(49.9)).toBe("unavailable");
    expect(availabilityBucket(0.9)).toBe("unavailable");
    expect(availabilityBucket(null)).toBe("unknown");
    expect(availabilityBucket(undefined)).toBe("unknown");
  });
});
