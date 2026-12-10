// The home page at / and its two ways into the app.
import { expect, test } from "@playwright/test";

test("home page leads to the catalogue and to Generate", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "BrickedUp" })).toBeVisible();

  await page.getByRole("link", { name: "Build a landmark" }).click();
  await expect(page).toHaveURL(/\/build$/);
  await expect(page.getByRole("form", { name: "Build from the catalogue" })).toBeVisible();

  await page.goto("/");
  await page.getByRole("link", { name: "Generate any building" }).click();
  await expect(page).toHaveURL(/\/build#generate$/);
  await expect(page.getByRole("form", { name: "Generate a building" })).toBeVisible();
});
