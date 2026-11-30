// A catalogue build through the whole app: the browser picks a building, the frontend calls the real API,
// the API runs the compiler, and the model is drawn and played step by step.
import { expect, test } from "@playwright/test";
import { API_URL, QUICK, buildFromCatalogue, drawnShare, openApp } from "./helpers.js";

test("builds a catalogue building and draws it", async ({ page }) => {
  await openApp(page);
  await expect(page.getByText("Pick a building and press Build")).toBeVisible();

  const predicted = page.waitForResponse(r => r.url().endsWith("/api/v1/predict") && r.request().method() === "POST");
  await buildFromCatalogue(page);
  const response = await predicted;
  expect(response.status()).toBe(200);
  expect(response.request().postDataJSON()).toEqual({ engine: QUICK.engine, building: QUICK.building, target: QUICK.target });

  await expect(page.getByRole("heading", { name: QUICK.name })).toBeVisible();
  await expect(page.getByText("Valid: buildable")).toBeVisible();
  await expect(page.locator(".viewer")).not.toHaveAttribute("data-steps", "");
  await expect.poll(() => drawnShare(page), { message: "the model is drawn on the canvas" }).toBeGreaterThan(0.01);
});

test("the build player steps through the model", async ({ page }) => {
  await openApp(page);
  await buildFromCatalogue(page);
  const viewer = page.locator(".viewer");
  await expect(viewer).not.toHaveAttribute("data-steps", "");
  const total = Number(await viewer.getAttribute("data-steps"));
  expect(total).toBeGreaterThan(1);

  const status = page.locator(".player-status strong");
  await expect(status).toHaveText("Finished model");
  await expect.poll(() => drawnShare(page)).toBeGreaterThan(0.01);
  const finished = await drawnShare(page);

  await page.getByRole("button", { name: "Start" }).click();
  await expect(status).toHaveText("Before step 1");
  await page.getByRole("button", { name: "Next step" }).click();
  await expect(status).toHaveText(`Step 1 of ${total}`);
  await expect(page.getByRole("list", { name: "Parts in this step" })).toBeVisible();
  // One layer of the pyramid covers less of the view than the finished model.
  await expect.poll(() => drawnShare(page)).toBeLessThan(finished);

  // The keyboard moves too, and the scrubber follows.
  await page.locator("body").press("ArrowRight");
  await expect(status).toHaveText(`Step 2 of ${total}`);
  await expect(page.getByLabel("Build step")).toHaveValue("2");
  await page.getByRole("button", { name: "Finished model" }).click();
  await expect(status).toHaveText("Finished model");
});

test("the downloads come from the API", async ({ page, request }) => {
  await openApp(page);
  await buildFromCatalogue(page);
  for (const name of ["LDraw model (.ldr)", "Parts list (.csv)"]) {
    const href = await page.getByRole("link", { name }).getAttribute("href");
    expect(href.startsWith(API_URL)).toBe(true);
    expect((await request.get(href)).status()).toBe(200);
  }
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Render of this view (.png)" }).click();
  expect((await download).suggestedFilename()).toBe("giza-finished.png");
});

test("a link opens a build on a given step", async ({ page }) => {
  await openApp(page, `/?engine=${QUICK.engine}&building=${QUICK.building}&target=${QUICK.target}&step=3`);
  await expect(page.getByRole("heading", { name: QUICK.name })).toBeVisible();
  await expect(page.locator(".player-status strong")).toHaveText(/^Step 3 of \d+$/);
});
