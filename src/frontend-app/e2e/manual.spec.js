// The building manual for a catalogue building: opened from the model view, paged through, its parts list and the
// Rebrickable CSV. Same quick build as catalogue.spec.js (no generator, nothing paid).
import { expect, test } from "@playwright/test";
import { QUICK, buildFromCatalogue, openApp } from "./helpers.js";

test("opens the building manual, turns its pages and ends on the parts list", async ({ page }) => {
  await openApp(page);
  await buildFromCatalogue(page);
  await expect(page.locator(".viewer")).not.toHaveAttribute("data-steps", "");

  await page.getByRole("button", { name: "Building manual" }).click();
  const manual = page.getByRole("region", { name: "Building manual" });
  const counter = manual.locator(".manual-counter");
  const kind = () => manual.locator(".manual-page").getAttribute("data-kind");
  await expect(counter).toHaveText(/^Page 1 of \d+$/);
  await expect(manual.getByRole("heading", { name: QUICK.name })).toBeVisible();
  await expect(manual.locator(".manual-view canvas")).toBeVisible();

  // The first step, by button and by keyboard, with the parts it needs.
  await manual.getByRole("button", { name: "Next page" }).click();
  while (await kind() !== "step") await page.locator("body").press("ArrowRight");
  await expect(manual.getByRole("list", { name: "Parts for this step" }).getByRole("listitem").first()).toBeVisible();
  await expect(manual.locator(".manual-num")).toHaveText("1");

  // Jump to the parts list; the CSV is in Rebrickable's format.
  await manual.getByRole("combobox", { name: "Go to section" }).selectOption({ label: "Parts list" });
  await expect(manual.getByRole("list", { name: "Parts list" })).toBeVisible();
  const href = await manual.getByRole("link", { name: "Rebrickable CSV" }).getAttribute("href");
  expect(decodeURIComponent(href.split(",").slice(1).join(","))).toMatch(/^Part,Color,Quantity\n\w+,\d+,\d+\n/);

  // Back to the model view, where the build player is again.
  await page.getByRole("button", { name: "3D model" }).click();
  await expect(page.locator(".player-status")).toBeVisible();
});
