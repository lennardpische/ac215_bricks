// Milestone 5: "Your builds". A finished generation is remembered in this browser (buildHistory.js) and can be
// opened again from the files the API still has, without generating. The generation is faked with page.route, as in
// generate.spec.js, and ends in a real build from the API, so reopening it downloads real files.
import { expect, test } from "@playwright/test";
import { API_URL, QUICK, buildFromCatalogue, drawnShare, generateOn, json, openApp } from "./helpers.js";

const JOBS = `${API_URL}/api/v1/jobs`;
const BUILDS_KEY = "brickedup.builds";     // buildHistory.js

const builds = page => page.getByRole("region", { name: "Your builds" });
const stored = page => page.evaluate(key => JSON.parse(localStorage.getItem(key) ?? "[]"), BUILDS_KEY);

// A real build from the API, dressed as the result of a generation called `name`.
async function generated(request, name, key) {
  const response = await request.post(`${API_URL}/api/v1/predict`,
    { data: { engine: QUICK.engine, building: QUICK.building, target: QUICK.target } });
  expect(response.status(), "the real build these tests reopen").toBe(200);
  const built = await response.json();
  return { ...built, mode: "generate", name, key, program_source: "module.exports = {};\n",
           log: "x".repeat(5000), generator: { client: "fake", agent: "designer" },
           agent: { rounds: 2 }, brickspec: { tiers: [] } };
}

// Every request that would start a build or a generation, to show that reopening makes none.
function watchBuilds(page) {
  const started = [];
  page.on("request", r => {
    if (r.method() === "POST" && /\/api\/v1\/(jobs|predict)$/.test(r.url())) started.push(r.url());
  });
  return started;
}

async function generate(page, result) {
  await page.route(JOBS, route => json(route, 202, { id: "j-e2e", status: "queued" }));
  await page.route(`${JOBS}/j-e2e`, route => json(route, 200, { id: "j-e2e", status: "succeeded", result }));
  const panel = page.getByRole("form", { name: "Generate a building" });
  await panel.getByLabel("Building name").fill(result.name);
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect(page.getByRole("heading", { name: result.name, exact: true })).toBeVisible();
  await expect(page.locator(".player-status strong")).toHaveText("Finished model");
}

test("a fresh browser has no list, and a catalogue build does not start one", async ({ page }) => {
  await openApp(page);
  await expect(builds(page)).toHaveCount(0);
  await buildFromCatalogue(page);
  await expect(page.locator(".viewer")).not.toHaveAttribute("data-steps", "");
  await expect(builds(page)).toHaveCount(0);
  expect(await stored(page)).toEqual([]);
});

test("a finished generation is listed, survives a reload, and opens again without generating", async ({ page, request }) => {
  const result = await generated(request, "Lowell House", "lowell-house");
  await generateOn(page);
  await openApp(page);
  await generate(page, result);

  const entry = builds(page).getByRole("button", { name: /Lowell House/ });
  await expect(entry).toContainText(`Claude · ${result.score}/100 · ${result.pieces.toLocaleString("en-US")} pieces · just now`);
  await expect(builds(page).getByText("Kept in this browser; open one again without waiting.")).toBeVisible();

  // The summary is kept, enough to reopen it, without the log or the generator's details (buildHistory.js DROP).
  const kept = await stored(page);
  expect(kept).toHaveLength(1);
  expect(kept[0]).toMatchObject({ run_id: result.run_id, name: "Lowell House", files: result.files });
  expect(kept[0].savedAt).toBeGreaterThan(Date.now() - 60_000);
  for (const dropped of ["log", "generator", "agent", "brickspec"]) expect(kept[0]).not.toHaveProperty(dropped);

  // A new page load: nothing on screen, the list still there.
  await page.reload();
  await expect(page.getByText("API online")).toBeVisible();
  await expect(page.getByText("Pick a building and press Build")).toBeVisible();
  await expect(builds(page).getByRole("button", { name: /Lowell House/ })).toBeVisible();

  const started = watchBuilds(page);
  const model = page.waitForResponse(r => r.url() === `${API_URL}${result.files.model}`);
  await builds(page).getByRole("button", { name: /Lowell House/ }).click();
  expect((await model).status()).toBe(200);
  await expect(page.getByRole("heading", { name: "Lowell House", exact: true })).toBeVisible();
  await expect(page.locator(".player-status strong")).toHaveText("Finished model");
  await expect.poll(() => drawnShare(page), { message: "the reopened model is drawn" }).toBeGreaterThan(0.01);
  await expect(page.getByRole("alert")).toHaveCount(0);
  expect(started, "reopening a build must not build or generate anything").toEqual([]);
  expect(await stored(page)).toHaveLength(1);       // opening a saved build is not a new entry
});

test("the newest build is first, and the same run is listed once", async ({ page, request }) => {
  const first = await generated(request, "Lowell House", "lowell-house");
  const second = { ...await generated(request, "Widener Library", "widener-library"), run_id: `${first.run_id}-b` };
  await generateOn(page);
  await openApp(page);
  await generate(page, first);
  await generate(page, second);
  await expect(builds(page).getByRole("button")).toHaveText([/Widener Library/, /Lowell House/]);

  await generate(page, first);          // the same run again moves it to the top instead of adding a third
  await expect(builds(page).getByRole("button")).toHaveText([/Lowell House/, /Widener Library/]);
  expect((await stored(page)).map(b => b.name)).toEqual(["Lowell House", "Widener Library"]);
});

test("a build the API no longer has says so instead of drawing nothing", async ({ page, request }) => {
  const real = await generated(request, "Old Build", "old-build");
  // The same summary under a run the API never made: what a build looks like once the API has neither its files
  // nor the copy it keeps in Redis for 7 days.
  const gone = "v1-massing-gone-t100-v0";
  const files = Object.fromEntries(Object.entries(real.files).map(([kind, path]) => [kind, path.replace(real.run_id, gone)]));
  await page.addInitScript(([key, list]) => localStorage.setItem(key, JSON.stringify(list)),
    [BUILDS_KEY, [{ ...real, run_id: gone, files, savedAt: Date.now() - 8 * 24 * 3600 * 1000 }]]);
  await openApp(page);

  const entry = builds(page).getByRole("button", { name: /Old Build/ });
  await expect(entry).toContainText("8 d ago");
  const started = watchBuilds(page);
  await entry.click();
  await expect(page.getByRole("alert")).toContainText("Can't open this build (the API keeps builds for 7 days)");
  await expect(page.locator(".viewer")).toHaveAttribute("data-steps", "");
  expect(started).toEqual([]);
});

test("the list shows who designed each build, a clean name, and at most the last 20", async ({ page, request }) => {
  const real = await generated(request, "Any", "any");
  const entry = (i, over) => ({ ...real, run_id: `${real.run_id}-${i}`, name: `Build ${i}`, savedAt: Date.now() - i * 60_000, ...over });
  const list = [
    entry(0, { name: "Washington Monument 1:500", engine: "brickspec", pieces: 12345, savedAt: Date.now() - 3 * 3600_000 }),
    entry(1, { name: "Lowell House", engine: "studio", savedAt: Date.now() - 5 * 60_000 }),
    { ...real, name: "No run id", run_id: undefined },             // cannot be reopened: left out
    { ...real, name: "No model file", run_id: "x", files: {} },
    ...Array.from({ length: 25 }, (_, i) => entry(i + 2)),
  ];
  await page.addInitScript(([key, value]) => localStorage.setItem(key, JSON.stringify(value)), [BUILDS_KEY, list]);
  await openApp(page);

  const buttons = builds(page).getByRole("button");
  await expect(buttons).toHaveCount(20);
  // The first 20 that can be reopened, in the order they were saved: the two above, then Build 2 to Build 19.
  await expect(buttons.nth(19)).toContainText("Build 19");
  await expect(builds(page)).not.toContainText("Build 20");
  await expect(buttons.nth(0)).toContainText("Washington Monument");
  await expect(buttons.nth(0)).not.toContainText("1:500");
  await expect(buttons.nth(0)).toContainText(`Qwen + RAG · ${real.score}/100 · 12,345 pieces · 3 h ago`);
  await expect(buttons.nth(1)).toContainText(`Claude · ${real.score}/100`);
  await expect(buttons.nth(1)).toContainText("5 min ago");
  await expect(builds(page)).not.toContainText("No run id");
  await expect(builds(page)).not.toContainText("No model file");
});

test("a list that is not valid is ignored, not a crash", async ({ page }) => {
  await page.addInitScript(key => localStorage.setItem(key, "{not json"), BUILDS_KEY);
  await openApp(page);
  await expect(builds(page)).toHaveCount(0);
  await buildFromCatalogue(page);        // the page still works
  await expect(page.locator(".viewer")).not.toHaveAttribute("data-steps", "");
});
