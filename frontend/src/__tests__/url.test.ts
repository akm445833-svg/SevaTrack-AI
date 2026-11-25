import { describe, expect, it } from "vitest";
import { safeExternalUrl } from "@/utils/url";

describe("safeExternalUrl", () => {
  it("keeps absolute http and https links", () => {
    expect(safeExternalUrl("https://example.org/record/1")).toBe(
      "https://example.org/record/1",
    );
    expect(safeExternalUrl("http://example.org/record/1")).toBe(
      "http://example.org/record/1",
    );
  });

  it("trims surrounding whitespace", () => {
    expect(safeExternalUrl("  https://example.org/a  ")).toBe("https://example.org/a");
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "ftp://example.org/feed",
    "file:///C:/secrets.txt",
    "mailto:someone@example.org",
    "//example.org/no-scheme",
    "/relative/path",
    "not-a-url",
    "",
    null,
    undefined,
  ])("rejects unsafe or incomplete value %s", (value) => {
    expect(safeExternalUrl(value)).toBeNull();
  });
});
