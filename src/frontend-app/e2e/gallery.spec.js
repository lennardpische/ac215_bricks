// Milestone 5: the gallery at /gallery. The page is static (src/gallery.json and the pictures in public/gallery/),
// but opening a card is not: it asks the real API for the catalogue build and draws it. For the one card these
// tests open, the numbers printed on it must be the numbers the API's build has (compiled fresh on CI; on a laptop
// with builds already in ./data/outputs it can be a cached one).
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { API_URL, drawnShare } from "./helpers.js";

const GALLERY = JSON.parse(readFileSync(new URL("../src/gallery.json", import.meta.url), "utf8"));
// The smallest model in the gallery: the quickest to compile and to draw in software WebGL.
const SMALL = [...GALLERY].sort((a, b) => a.pieces - b.pieces)[0];
const pieces = n => n.toLocaleString("en-US");

const dialog = page => page.getByRole("dialog");
const isPredict = r => r.url() === `${API_URL}/api/v1/predict` && r.request().method() === "POST";

test("the home page leads to the gallery, which lists every landmark", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "See the gallery" }).click();
  await expect(page).toHaveURL(/\/gallery$/);
  await expect(page.getByRole("heading", { name: "Gallery" })).toBeVisible();
  await expect(page.getByText(`${GALLERY.length} landmarks, each one a real model`)).toBeVisible();

  const cards = page.locator(".gallery-card");
  await expect(cards).toHaveCount(GALLERY.length);
  for (const [i, entry] of GALLERY.entries()) {
    await expect(cards.nth(i)).toContainText(entry.title);
    await expect(cards.nth(i)).toContainText(`${entry.city} · ${pieces(entry.pieces)} pieces`);
  }
  await expect(dialog(page)).toHaveCount(0);
  // The card pictures really load in the page, from the address the page itself asks for.
  const first = cards.first().locator("img");
  await expect(first).toHaveAttribute("src", `/gallery/${GALLERY[0].key}-card.webp`);
  await expect.poll(() => first.evaluate(el => el.complete && el.naturalWidth)).toBeGreaterThan(0);
});

test("every picture the gallery uses is served by the frontend image", async ({ request }) => {
  // Three pictures per landmark, made ahead of time (scripts/gallery/). A missing one is a broken card or a
  // broken slider, and the cards load lazily, so a browser would only notice after scrolling.
  for (const entry of GALLERY) {
    for (const kind of ["card", "lego", ...(entry.photo ? ["photo"] : [])]) {
      const r = await request.get(`/gallery/${entry.key}-${kind}.webp`);
      expect(r.status(), `${entry.key}-${kind}.webp`).toBe(200);
      expect(r.headers()["content-type"]).toContain("image/webp");
      expect((await r.body()).length).toBeGreaterThan(1000);
    }
  }
});

test("opening a card builds the landmark on the real API and draws it in 3D", async ({ page }) => {
  test.slow();      // the first studio compile in the suite (the other specs build a 100-piece massing model)
  await page.goto("/gallery");
  const predicted = page.waitForResponse(isPredict);
  await page.locator(".gallery-card", { hasText: SMALL.title }).click();

  await expect(dialog(page).getByRole("heading", { name: SMALL.title })).toBeVisible();
  await expect(dialog(page)).toContainText(`${SMALL.city} · ${pieces(SMALL.pieces)} pieces · validator score ${SMALL.score}/100`);
  await expect(page).toHaveURL(new RegExp(`[?&]b=${SMALL.key}$`));

  // A catalogue build: no generator, nothing counted against the daily limits.
  const response = await predicted;
  expect(response.status()).toBe(200);
  expect(response.request().postDataJSON()).toEqual({ engine: "studio", building: SMALL.key });
  // The card's numbers were written down when the gallery was made; the compiler must still agree with them.
  const built = await response.json();
  expect(built.valid).toBe(true);
  expect(built.pieces).toBe(SMALL.pieces);
  expect(built.score).toBe(SMALL.score);

  await expect(dialog(page).locator(".viewer")).not.toHaveAttribute("data-steps", "");
  await expect.poll(() => drawnShare(page), { message: "the model is drawn on the canvas" }).toBeGreaterThan(0.01);
});

test("the divider wipes between the real photo and the LEGO render, and the photo is credited", async ({ page }) => {
  await page.goto(`/gallery?b=${SMALL.key}`);      // a shared link opens the card directly
  const compare = dialog(page).locator(".compare");
  const photo = compare.getByAltText(`${SMALL.title}: photo`);
  const lego = compare.getByAltText(`${SMALL.title}: LEGO model`);
  for (const picture of [photo, lego]) {
    await expect.poll(() => picture.evaluate(el => el.complete && el.naturalWidth)).toBeGreaterThan(0);
  }

  await expect(compare).toHaveAttribute("style", /--at:\s*50%/);
  const clip = () => lego.evaluate(el => getComputedStyle(el).clipPath);
  const before = await clip();
  expect(before).toContain("inset");
  await compare.getByRole("slider").fill("20");
  await expect(compare).toHaveAttribute("style", /--at:\s*20%/);
  expect(await clip()).not.toBe(before);
  expect(await clip()).toMatch(/inset\(0(px)? 80% 0(px)? 0(px)?\)/);     // cut at the divider: 80% hidden on the right
  // and the yellow line stands at the same place, a fifth of the way across
  expect(await compare.evaluate(el => parseFloat(getComputedStyle(el.querySelector(".compare-line")).left) / el.clientWidth))
    .toBeCloseTo(0.2, 2);
  await compare.getByRole("slider").press("ArrowRight");   // the arrow keys move it too
  await expect(compare).toHaveAttribute("style", /--at:\s*21%/);

  const credit = dialog(page).getByRole("link", { name: SMALL.photo.author || "Wikimedia Commons" });
  await expect(credit).toHaveAttribute("href", SMALL.photo.url);
  await expect(dialog(page).locator("figcaption")).toContainText(SMALL.photo.licence);
});

test("the card closes with Escape or the button, and the address follows", async ({ page }) => {
  await page.goto(`/gallery?b=${SMALL.key}`);
  await expect(dialog(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog(page)).toHaveCount(0);
  await expect(page).toHaveURL(/\/gallery$/);

  await page.locator(".gallery-card", { hasText: SMALL.title }).click();
  await expect(page).toHaveURL(new RegExp(`[?&]b=${SMALL.key}$`));
  await dialog(page).getByRole("button", { name: "Close" }).click();
  await expect(dialog(page)).toHaveCount(0);
  await expect(page).toHaveURL(/\/gallery$/);

  // A link to a landmark that is not in the gallery opens the gallery, not an empty card.
  await page.goto("/gallery?b=no-such-landmark");
  await expect(page.locator(".gallery-card")).toHaveCount(GALLERY.length);
  await expect(dialog(page)).toHaveCount(0);
});

test("Build it step by step opens the builder on that landmark", async ({ page }) => {
  test.slow();      // a studio build, a few MB of model and the draw; cold if this test runs on its own
  await page.goto(`/gallery?b=${SMALL.key}`);
  const link = dialog(page).getByRole("link", { name: "Build it step by step" });
  await expect(link).toHaveAttribute("href", `/build?engine=studio&building=${SMALL.key}`);
  await link.click();

  await expect(page).toHaveURL(new RegExp(`/build\\?engine=studio&building=${SMALL.key}`));
  await expect(page.getByText("API online")).toBeVisible();
  await expect(page.getByRole("heading", { name: SMALL.title })).toBeVisible({ timeout: 90_000 });
  const form = page.getByRole("form", { name: "Build from the catalogue" });
  await expect(form.getByLabel("Engine")).toHaveValue("studio");
  await expect(form.getByLabel("Landmark")).toHaveValue(SMALL.key);
  await expect(page.locator(".viewer")).not.toHaveAttribute("data-steps", "");
  await expect(page.locator(".player-status strong")).toHaveText("Finished model");
});
