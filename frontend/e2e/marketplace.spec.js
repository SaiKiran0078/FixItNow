import { test, expect } from "@playwright/test";

test.describe("FixItNow browser smoke and responsive workflows", () => {
  test("homepage loads real marketplace shell without uncaught page errors", async ({ page }) => {
    const pageErrors = [];
    page.on("pageerror", (error) => pageErrors.push(error.message));
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /good help makes home feel better/i })).toBeVisible();
    const menu = page.getByRole("button", { name: "Menu" });
  if (await menu.isVisible()) await menu.click();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    await expect(page.getByRole("group", { name: "Service categories" })).toBeVisible();
    expect(pageErrors).toEqual([]);
  });

  test("location picker opens as an unclipped dialog with a visible map", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /change location/i }).click();
    const dialog = page.getByRole("dialog", { name: /set your location/i });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("textbox", { name: "Search address" })).toBeVisible();
    const map = dialog.locator(".location-picker-map");
    await expect(map).toBeVisible();
    const box = await map.boundingBox();
    expect(box?.width || 0).toBeGreaterThan(260);
    expect(box?.height || 0).toBeGreaterThan(180);
    await dialog.getByRole("button", { name: "Close location picker" }).click();
    await expect(dialog).toBeHidden();
  });

  test("mobile header and navigation fit the viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await expect(page.getByRole("link", { name: "FixItNow home" })).toBeVisible();
    await expect(page.getByRole("button", { name: /change location/i })).toBeVisible();
    const hasHorizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
    expect(hasHorizontalOverflow).toBe(false);
    await page.getByRole("button", { name: "Menu" }).click();
    await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Find pros" })).toBeVisible();
  });

  test("admin operations page does not expose data before the admin token is supplied", async ({ page }) => {
    await page.goto("/internal/admin");
    await expect(page.getByRole("heading", { name: "Marketplace operations" })).toBeVisible();
    await expect(page.getByLabel("Admin access token")).toBeVisible();
    await expect(page.getByText("Live database records")).toBeHidden();
  });

  test("protected booking routes redirect signed-out visitors to login", async ({ page }) => {
    await page.goto("/bookings");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  });
});

const customerEmail = process.env.E2E_CUSTOMER_EMAIL;
const customerPassword = process.env.E2E_CUSTOMER_PASSWORD;
const providerEmail = process.env.E2E_PROVIDER_EMAIL;
const providerPassword = process.env.E2E_PROVIDER_PASSWORD;
const adminToken = process.env.E2E_ADMIN_TOKEN;

async function signIn(page, email, password) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.waitForURL((url) => url.pathname === "/", { timeout: 15_000 });
}

test("seeded customer can authenticate and open their bookings workspace", async ({ page }) => {
  test.skip(!customerEmail || !customerPassword, "Set E2E_CUSTOMER_EMAIL and E2E_CUSTOMER_PASSWORD for authenticated checks.");
  await signIn(page, customerEmail, customerPassword);
  await page.goto("/bookings");
  await expect(page.getByRole("heading", { name: "My bookings" })).toBeVisible();
  await expect(page.getByText(/Everything you have booked/i)).toBeVisible();
});

test("seeded professional can authenticate and open the earnings workspace", async ({ page }) => {
  test.skip(!providerEmail || !providerPassword, "Set E2E_PROVIDER_EMAIL and E2E_PROVIDER_PASSWORD for authenticated checks.");
  await signIn(page, providerEmail, providerPassword);
  await page.goto("/earnings");
  await expect(page.getByRole("heading", { name: "Earnings" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Professional payout ledger" })).toBeVisible();
});

test("configured administrator can open live operations tabs", async ({ page }) => {
  test.skip(!adminToken || adminToken.length < 32, "Set E2E_ADMIN_TOKEN to exercise the protected admin workspace.");
  await page.goto("/internal/admin");
  await page.getByLabel("Admin access token").fill(adminToken);
  await page.getByRole("button", { name: "Open operations" }).click();
  await expect(page.getByRole("tablist", { name: "Administration sections" })).toBeVisible();
  const sections = [
    ["Bookings", "Bookings"], ["Users", "Account management"], ["Disputes", "Dispute resolution"],
    ["Refunds", "Refund management"], ["Payouts", "Professional payout ledger"], ["Audit log", "Admin audit trail"],
  ];
  for (const [tab, heading] of sections) {
    await page.getByRole("tab", { name: tab }).click();
    await expect(page.getByRole("tab", { name: tab })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
  }
});
