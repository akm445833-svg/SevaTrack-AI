import { expect, test } from "@playwright/test";
import { loginAsAdmin, requireApi } from "./helpers";

const LUCKNOW = { latitude: 26.87, longitude: 80.87 };

test.describe("assistant location", () => {
  test.beforeEach(async ({ page }) => {
    await requireApi(page);
    await page.goto("/assistant");
  });

  test("manual place selection works without a facility at the searched place", async ({ page }) => {
    await page.getByLabel("Or search a city, locality or address").fill("Gomti Nagar Lucknow");
    const result = page.getByRole("button", { name: /Gomti Nagar/i }).first();
    await expect(result).toBeVisible();
    await result.click();

    await expect(page.getByText(/^Using .*Gomti Nagar/i)).toBeVisible();
    await expect(page.getByText(/\d+\.\d{5}, \d+\.\d{5} · 25 km radius/)).toBeVisible();

    await page.getByLabel("Ask the SevaTrack assistant").fill("Which hospitals are near me?");
    await page.getByRole("button", { name: "Send message" }).click();

    await expect(page.getByText("Grounded answer", { exact: true })).toBeVisible();
    await expect(page.getByText(/I found \d+ hospital record/)).toBeVisible();
    await expect(page.getByRole("link", { name: "Open source" }).first()).toBeVisible();
    await expect(page.getByText("Unverified", { exact: true }).first()).toBeVisible();
  });

  test.describe("granted browser geolocation", () => {
    test.use({ geolocation: LUCKNOW, permissions: ["geolocation"] });

    test("uses browser coordinates independently of imported facilities", async ({ page }) => {
      await page.getByRole("button", { name: "Use my location" }).click();
      await expect(page.getByText(/Using your approximate location/)).toBeVisible();
      await expect(page.getByText(/26\.87000, 80\.87000/)).toBeVisible();

      await page
        .getByRole("region", { name: "Assistant conversation" })
        .getByRole("button", { name: "Show hospitals near me" })
        .click();
      await expect(page.getByText("Grounded answer", { exact: true })).toBeVisible();
      await expect(page.getByText(/I found \d+ hospital record/)).toBeVisible();
    });
  });

  test("denied geolocation keeps manual place search available", async ({ page }) => {
    const session = await page.context().newCDPSession(page);
    await session.send("Browser.setPermission", {
      permission: { name: "geolocation" },
      setting: "denied",
      origin: "http://127.0.0.1:5173",
    });

    await page.getByRole("button", { name: "Use my location" }).click();
    await expect(page.getByText(/Location permission was denied/)).toBeVisible();

    await page.getByLabel("Or search a city, locality or address").fill("Mumbai");
    const result = page
      .getByRole("region", { name: "Nearby location" })
      .getByRole("button", { name: /^Mumbai,.*Maharashtra/i });
    await expect(result).toBeVisible();
    await result.click();
    await expect(page.getByText(/^Using .*Mumbai/i)).toBeVisible();
  });
});

test("real healthcare transport and source records render with provenance", async ({ page }) => {
  await requireApi(page);
  await loginAsAdmin(page);

  await page.goto("/healthcare");
  await expect(page.getByRole("heading", { name: "Healthcare directory", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Source record" }).first()).toBeVisible();
  await expect(page.getByText("Open data", { exact: true }).first()).toBeVisible();

  await page.goto("/transport");
  await expect(page.getByRole("heading", { name: "Transport schedules", exact: true })).toBeVisible();
  await expect(page.getByText("492", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/not live vehicle positions/i).first()).toBeVisible();

  await page.goto("/admin/sources");
  await expect(page.getByRole("heading", { name: "Data sources & provenance", exact: true })).toBeVisible();
  await expect(page.getByText("OpenStreetMap (official map API)", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Open Database License (ODbL) 1.0", { exact: true }).first()).toBeVisible();
  const coverage = page.getByRole("cell", { name: /7,702 linked records/ });
  for (const city of ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Kolkata", "Lucknow", "Mumbai", "Pune"]) {
    await expect(coverage).toContainText(city);
  }
});
