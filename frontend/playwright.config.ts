import { defineConfig } from "@playwright/test";

const baseURL = process.env.E2E_BASE_URL;
if (baseURL !== "http://web:3000") {
  throw new Error("Run E2E tests in the dedicated Compose test environment");
}

export default defineConfig({
  testDir: "./tests/e2e",
  workers: 1,
  retries: 0,
  timeout: 30000,
  reporter: "list",
  use: {
    baseURL,
    browserName: "chromium",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "off",
  },
});
