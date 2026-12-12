// Shared steps for the system tests.
import { expect } from "@playwright/test";

export const API_URL = process.env.E2E_API_URL ?? "http://localhost:8000";

// A small, quick build: the Giza massing model at a 100-piece budget (the same one CI's smoke test compiles).
export const QUICK = { engine: "massing", building: "giza", target: 100, name: "Great Pyramid of Giza" };

export const json = (route, status, body) =>
  route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

// Make the page believe this API has generate turned on (the real catalogue and health, one flag changed).
// brickspec true/false: report the Qwen + RAG engine (engine brickspec) as there or not, whatever this API has.
export async function generateOn(page, { brickspec } = {}) {
  await page.route(`${API_URL}/api/v1/models`, async route => {
    const real = await (await route.fetch()).json();
    await json(route, 200, { ...real, modes: { ...real.modes, generate: true } });
  });
  await page.route(`${API_URL}/api/v1/health`, async route => {
    const real = await (await route.fetch()).json();
    const engines = brickspec === undefined ? real.engines : { ...real.engines, brickspec };
    await json(route, 200, { ...real, engines, generate: true, generate_reason: null });
  });
}

export async function openApp(page, path = "/build") {
  await page.goto(path);
  await expect(page.getByText("API online")).toBeVisible();
}

export async function buildFromCatalogue(page, { engine, building, target } = QUICK) {
  const form = page.getByRole("form", { name: "Build from the catalogue" });
  await form.getByLabel("Engine").selectOption(engine);
  await form.getByLabel("Landmark").selectOption(building);
  if (target) await form.getByLabel("Piece budget").fill(String(target));
  await form.getByRole("button", { name: "Build" }).click();
}

// How much of the 3D canvas has something drawn on it (0..1): the share of pixels that differ from the corner
// pixel (the background). Reads the WebGL canvas through a 2D canvas; the renderer keeps its drawing buffer.
export function drawnShare(page) {
  return page.evaluate(() => {
    const gl = document.querySelector(".viewer canvas");
    if (!gl) return 0;
    const w = 200, h = Math.round(200 * gl.height / gl.width);
    const c = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const ctx = c.getContext("2d");
    ctx.drawImage(gl, 0, 0, w, h);
    const px = ctx.getImageData(0, 0, w, h).data;
    const bg = px.slice(0, 4);
    let drawn = 0;
    for (let i = 0; i < px.length; i += 4) {
      if (Math.abs(px[i] - bg[0]) + Math.abs(px[i + 1] - bg[1]) + Math.abs(px[i + 2] - bg[2]) > 30) drawn++;
    }
    return drawn / (w * h);
  });
}
