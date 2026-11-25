import { expect, test } from "@playwright/test";
import { loginAsAdmin, requireApi } from "./helpers";

test.beforeEach(async ({ page }) => {
  await requireApi(page);
});

test("mobile layout uses a drawer and keeps the notification center usable", async ({ page }) => {
  await loginAsAdmin(page);

  const sidebar = page.locator("aside").first();
  await expect(sidebar).toBeHidden();

  await page.getByRole("button", { name: "Open menu" }).click();
  await expect(page.getByRole("navigation", { name: "Dashboard navigation" })).toBeVisible();
  await page.getByRole("link", { name: "Notifications" }).click();
  await page.waitForURL("**/notifications");

  await expect(
    page.getByRole("heading", { name: "Notification center", exact: true }),
  ).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
});

test.describe("320px layout", () => {
  test.use({ viewport: { width: 320, height: 720 } });

  test("coverage page stays within a 320px viewport", async ({ page }) => {
    await page.goto("/coverage");
    await expect(page.getByRole("heading", { name: "Data coverage" })).toBeVisible();
    await expect(page.getByLabel("City coverage")).toBeVisible();

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
  });
});
