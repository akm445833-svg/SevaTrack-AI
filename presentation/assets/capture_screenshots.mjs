import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const require = createRequire(new URL("../../frontend/package.json", import.meta.url));
const { chromium } = require("playwright");

const OUT = path.dirname(fileURLToPath(import.meta.url));
const BASE = process.env.CAPTURE_BASE_URL ?? "http://127.0.0.1:5173";
const ADMIN_EMAIL = process.env.CAPTURE_ADMIN_EMAIL;
const ADMIN_PASSWORD = process.env.CAPTURE_ADMIN_PASSWORD;

if (!ADMIN_EMAIL || !ADMIN_PASSWORD) {
  throw new Error("Set CAPTURE_ADMIN_EMAIL and CAPTURE_ADMIN_PASSWORD at run time.");
}

const shot = async (page, name) => {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(OUT, `${name}.png`) });
  console.log("saved", name);
};

const browser = await chromium.launch();
try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();

  await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
  await shot(page, "01_landing");

  await page.goto(`${BASE}/assistant`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: "Smart Citizen Assistant", exact: true }).waitFor();
  await shot(page, "10_assistant");

  await page.goto(`${BASE}/facilities`, { waitUntil: "networkidle" });
  await shot(page, "02_facilities");
  await page.locator('a[href^="/facilities/"]').first().click();
  await page.waitForURL(/\/facilities\/\d+$/);
  await page.locator("h1").waitFor();
  await page.getByText("Loading facility…", { exact: true }).waitFor({ state: "hidden" });
  await shot(page, "03_facility_detail");

  await page.goto(`${BASE}/map`, { waitUntil: "networkidle" });
  await shot(page, "04_map");

  await page.goto(`${BASE}/analytics`, { waitUntil: "networkidle" });
  await shot(page, "05_analytics");

  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await shot(page, "06_login");
  await page.getByLabel("Email address").fill(ADMIN_EMAIL);
  await page.getByLabel("Password", { exact: true }).fill(ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/(dashboard|admin)(\/|$)/);

  await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle" });
  await shot(page, "07_dashboard");

  await page.goto(`${BASE}/admin`, { waitUntil: "networkidle" });
  await shot(page, "08_admin");

  await page.goto(`${BASE}/notifications`, { waitUntil: "networkidle" });
  await shot(page, "09_notifications");

  await page.goto(`${BASE}/healthcare`, { waitUntil: "networkidle" });
  await shot(page, "11_healthcare");

  await page.goto(`${BASE}/transport`, { waitUntil: "networkidle" });
  await shot(page, "12_transport");

  await page.goto(`${BASE}/admin/sources`, { waitUntil: "networkidle" });
  await shot(page, "13_sources");
} finally {
  await browser.close();
}

console.log("done");
