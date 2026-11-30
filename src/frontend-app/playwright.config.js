// Playwright system tests: a real browser against the running app (frontend :3000 calling the API on :8000).
// They do not start anything: bring the stack up first (`make up` from the repo root), then `npm run test:e2e`.
// CI's system job does exactly that. E2E_BASE_URL and E2E_API_URL point them at another deployment.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,                 // a first compile plus drawing in software WebGL (CI has no GPU)
  expect: { timeout: 30_000 },
  fullyParallel: false,            // one API behind the tests; builds share its compile cache
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    viewport: { width: 1400, height: 900 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{
    name: "chromium",
    use: {
      ...devices["Desktop Chrome"],
      viewport: { width: 1400, height: 900 },
      // WebGL without a GPU: Chromium's software renderer, the same on a laptop and on the CI runner.
      launchOptions: { args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] },
    },
  }],
});
