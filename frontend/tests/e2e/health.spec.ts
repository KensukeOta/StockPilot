import { expect, test } from "@playwright/test";

const livePath = "**/api/v1/health/live";

test("E2E-001: initial page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("StockPilot", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "開発環境ステータス" }),
  ).toBeVisible();
  await expect(page.getByRole("status")).toHaveText("未確認");
});

test("E2E-002: pending request disables button", async ({ page }) => {
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(livePath, async (route) => {
    await pending;
    await route.fulfill({ json: { status: "ok" } });
  });
  await page.goto("/");
  const button = page.getByRole("button", { name: "接続を確認" });
  try {
    await button.click();
    await expect(page.getByRole("status")).toHaveText("確認中");
    await expect(button).toBeDisabled();
  } finally {
    release();
  }
  await expect(page.getByRole("status")).toHaveText("接続成功");
  await expect(button).toBeEnabled();
});

test("E2E-003: real backend connection", async ({ page }) => {
  await page.goto("/");
  const responsePromise = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/health/live"),
  );
  await page.getByRole("button", { name: "接続を確認" }).click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const requestId = response.headers()["x-request-id"];
  expect(requestId).toBeTruthy();
  await expect(page.getByRole("status")).toHaveText("接続成功");
  await expect(
    page.getByText(`Request ID: ${requestId}`, { exact: true }),
  ).toBeVisible();
});

test("E2E-004: failed request and retry", async ({ page }) => {
  await page.route(
    livePath,
    (route) => route.fulfill({ status: 503, json: { detail: "Unavailable" } }),
    { times: 1 },
  );
  await page.goto("/");
  const button = page.getByRole("button", { name: "接続を確認" });
  await button.click();
  await expect(page.getByRole("status")).toHaveText("接続失敗");
  await expect(button).toBeEnabled();
  await button.click();
  await expect(page.getByRole("status")).toHaveText("接続成功");
});

test("E2E-005: mobile viewport", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await page.getByRole("button", { name: "接続を確認" }).click();
  await expect(page.getByRole("status")).toHaveText("接続成功");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});
