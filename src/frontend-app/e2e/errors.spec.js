// What the user sees when things go wrong: the API is down, the API refuses a building, a build fails, or a
// build is slow. Failures the real stack won't produce on demand are injected with page.route.
import { expect, test } from "@playwright/test";
import { API_URL, QUICK, buildFromCatalogue, openApp } from "./helpers.js";

test("API down: says what to do, and Retry recovers once it is back", async ({ page }) => {
  await page.route(`${API_URL}/**`, route => route.abort("connectionrefused"));
  await page.goto("/build");
  await expect(page.getByRole("heading", { name: "Can't reach the API" })).toBeVisible();
  await expect(page.getByText(`Cannot reach the API at ${API_URL}`)).toBeVisible();
  await expect(page.getByText("API unreachable")).toBeVisible();
  await expect(page.getByRole("form", { name: "Build from the catalogue" })).toHaveCount(0);

  await page.unroute(`${API_URL}/**`);
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("form", { name: "Build from the catalogue" })).toBeVisible();
  await expect(page.getByText("API online")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Can't reach the API" })).toHaveCount(0);
});

test("a link to a building this API does not have", async ({ page }) => {
  await openApp(page, "/?engine=massing&building=atlantis");
  await expect(page.getByRole("alert")).toContainText('massing building "atlantis", which this API does not have');
});

test("the API's own answer for an unknown building", async ({ page }) => {
  // The picker only offers known buildings, so swap the key on the way out; the real API answers 404.
  await page.route(`${API_URL}/api/v1/predict`, route =>
    route.continue({ postData: JSON.stringify({ ...route.request().postDataJSON(), building: "atlantis" }) }));
  await openApp(page);
  await buildFromCatalogue(page);
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("Build failed");
  await expect(alert).toContainText("atlantis");
  await expect(alert).toContainText(/Request id \S+/);
  await alert.getByRole("button", { name: "Dismiss" }).click();
  await expect(alert).toHaveCount(0);
});

test("a failed compile shows the compiler's log", async ({ page }) => {
  await page.route(`${API_URL}/api/v1/predict`, route => route.fulfill({
    status: 422, contentType: "application/json",
    body: JSON.stringify({ detail: { error: "compiler exited with 1", log: "Error: wall at z=12 has nothing under it" } }),
  }));
  await openApp(page);
  await buildFromCatalogue(page);
  await expect(page.getByRole("alert")).toContainText("compiler exited with 1");
  await expect(page.locator(".log")).toHaveText("Error: wall at z=12 has nothing under it");
  await expect(page.getByText("Valid: buildable")).toHaveCount(0);
});

test("a slow build shows progress and blocks a second build", async ({ page }) => {
  await page.route(`${API_URL}/api/v1/predict`, async route => {
    await new Promise(resolve => setTimeout(resolve, 2500));
    await route.continue();
  });
  await openApp(page);
  await buildFromCatalogue(page);
  const status = page.getByRole("status");
  await expect(status).toContainText("Compiling");
  await expect(status).toContainText(/\d+ s/);
  await expect(page.getByRole("button", { name: "Building…" })).toBeDisabled();
  await expect(page.getByRole("heading", { name: QUICK.name })).toBeVisible();
});
