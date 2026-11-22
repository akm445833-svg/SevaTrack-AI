import { expect, type Page } from "@playwright/test";

export const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? "admin@sevatrack.ai";
// Credentials are supplied at run time so no password is committed to the repo.
export const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD;
export const CITIZEN_EMAIL = process.env.E2E_CITIZEN_EMAIL;
export const CITIZEN_PASSWORD = process.env.E2E_CITIZEN_PASSWORD;

export const API_URL = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";

export async function requireApi(page: Page): Promise<void> {
  const response = await page.request.get(`${API_URL}/health`);
  expect(
    response.ok(),
    `The backend must be running at ${API_URL} with a seeded database for E2E tests.`,
  ).toBeTruthy();
}

export async function login(page: Page, email: string, password: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/(dashboard|admin)(\/|$)/);
}

export async function loginAsAdmin(page: Page): Promise<void> {
  if (!ADMIN_PASSWORD) {
    throw new Error(
      "Set E2E_ADMIN_PASSWORD to the seeded administrator password before running browser E2E tests.",
    );
  }
  await login(page, ADMIN_EMAIL, ADMIN_PASSWORD);
}
