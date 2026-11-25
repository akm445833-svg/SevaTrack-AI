import { expect, test } from "@playwright/test";
import { loginAsAdmin, requireApi } from "./helpers";

test.beforeEach(async ({ page }) => {
  await requireApi(page);
});

test("public landing page and sign-in reach the dashboard", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: /explore facilities/i }).first()).toBeVisible();

  await loginAsAdmin(page);
  await expect(page.getByRole("heading", { name: "Administrator Console" }).first()).toBeVisible();

  await page.goto("/");
  await expect(page.getByRole("heading", { name: /predict which public services/i })).toBeVisible();
  const dimensions = await page.evaluate(() => ({
    content: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.content + 1);
});

test("notification center shows the inbox, preferences and watch list", async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto("/notifications");

  await expect(
    page.getByRole("heading", { name: "Notification center", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Inbox" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Preferences" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Watched facilities" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /in-app notifications/i })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: /email notifications/i })).toBeDisabled();
});

test("a facility can be watched and unwatched from its detail page", async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto("/facilities");

  const facilityLink = page.locator('a[href^="/facilities/"]').first();
  await expect(facilityLink).toBeVisible();
  await facilityLink.click();
  await page.waitForURL(/\/facilities\/\d+$/);

  const watchButton = page.getByRole("button", { name: /watch for updates/i });
  await expect(watchButton).toBeEnabled();
  await watchButton.click();

  const watchingButton = page.getByRole("button", { name: /^watching$/i });
  await expect(watchingButton).toBeVisible({ timeout: 20_000 });
  await watchingButton.click();

  await expect(page.getByRole("button", { name: /watch for updates/i })).toBeVisible({
    timeout: 20_000,
  });
});

test("admin console renders operations analytics and honest email status", async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto("/admin");

  await expect(page.getByRole("heading", { name: "Operations overview" })).toBeVisible();
  await expect(page.getByText("Pending complaints")).toBeVisible();
  await expect(page.getByText("Verified facilities")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Email delivery" })).toBeVisible();
  await expect(page.getByText("No provider")).toBeVisible();
  await expect(page.getByRole("button", { name: /process queue/i })).toBeDisabled();
});

test("analytics exposes the served model lineage and admin model lifecycle", async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto("/analytics");

  await expect(
    page.getByRole("heading", { name: "Served model and data lineage" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Model lifecycle" })).toBeVisible();
  await expect(page.getByText("Model version")).toBeVisible();
});

test("map, explorer and complaint routes render without dead ends", async ({ page }) => {
  await loginAsAdmin(page);

  await page.goto("/map");
  await expect(page.getByRole("heading", { name: "India Facility Map" }).first()).toBeVisible();

  await page.goto("/complaints");
  await expect(page.getByRole("heading", { name: "My reports" }).first()).toBeVisible();

  await page.goto("/complaints/new");
  await expect(page.getByRole("heading", { name: /report an issue/i }).first()).toBeVisible();

  await page.goto("/does-not-exist");
  await expect(page.getByText(/off the map/i)).toBeVisible();
});
