// Generating a building that is not in the catalogue (docs/milestone4/GENERATE-JOBS.md). The jobs endpoints are
// faked here with page.route, so these tests need no LLM key: the fake job ends with a real build from the API
// (Giza at 100 pieces), whose model file the page then downloads and draws like any other.
import { expect, test } from "@playwright/test";
import { API_URL, QUICK, drawnShare, openApp } from "./helpers.js";

const JOBS = `${API_URL}/api/v1/jobs`;
const job = (over = {}) => ({ id: "j-e2e", status: "queued", stage: null, message: null, elapsed_s: 0, result: null, error: null, ...over });
const json = (route, status, body) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

// Make the page believe this API has generate turned on (the real catalogue and health, one flag changed).
async function generateOn(page) {
  await page.route(`${API_URL}/api/v1/models`, async route => {
    const real = await (await route.fetch()).json();
    await json(route, 200, { ...real, modes: { ...real.modes, generate: true } });
  });
  await page.route(`${API_URL}/api/v1/health`, async route => {
    const real = await (await route.fetch()).json();
    await json(route, 200, { ...real, generate: true, generate_reason: null });
  });
}

// Serve GET /api/v1/jobs/j-e2e from a list of job states, one per poll (the last one repeats).
async function fakeJob(page, states) {
  const seen = [];
  await page.route(JOBS, route => {
    seen.push(`POST ${JSON.stringify(route.request().postDataJSON())}`);
    return json(route, 202, job());
  });
  await page.route(`${JOBS}/j-e2e`, route => {
    const method = route.request().method();
    seen.push(method);
    if (method === "DELETE") return json(route, 200, job({ status: "cancelled" }));
    return json(route, 200, states.length > 1 ? states.shift() : states[0]);
  });
  return seen;
}

async function startGenerating(page, name = "Lowell House") {
  const panel = page.getByRole("form", { name: "Generate a building" });
  await panel.getByLabel("Building name").fill(name);
  await panel.getByRole("button", { name: "Generate" }).click();
  return panel;
}

test("generates a building: stages while it runs, then the model in the viewer", async ({ page, request }) => {
  const built = await (await request.post(`${API_URL}/api/v1/predict`,
    { data: { engine: QUICK.engine, building: QUICK.building, target: QUICK.target } })).json();
  const result = { ...built, mode: "generate", name: "Lowell House", key: "lowell-house", program_source: "module.exports = {};\n" };
  await generateOn(page);
  const seen = await fakeJob(page, [
    job({ status: "running", stage: "generating", message: "Critique round 1 of 2" }),
    job({ status: "running", stage: "compiling" }),
    job({ status: "succeeded", result }),
  ]);
  await openApp(page);
  await startGenerating(page);

  const status = page.getByRole("status");
  await expect(status).toContainText("Designing Lowell House: the agent is writing a brick program… Critique round 1 of 2");
  await expect(status).toContainText("Compiling the program for Lowell House");
  await expect(page.getByRole("heading", { name: "Lowell House" })).toBeVisible();
  await expect(page.getByText("AI agent", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "The agent's program (.js)" })).toHaveAttribute("download", "lowell-house.js");
  await expect.poll(() => drawnShare(page)).toBeGreaterThan(0.01);
  await expect(page.locator(".player-status strong")).toHaveText("Finished model");
  expect(seen[0]).toBe('POST {"name":"Lowell House","engine":"studio","mode":"generate"}');
});

test("Cancel stops the job on the API and leaves no error", async ({ page }) => {
  await generateOn(page);
  const seen = await fakeJob(page, [job({ status: "running", stage: "generating" })]);
  await openApp(page);
  const panel = await startGenerating(page);
  await expect(page.getByRole("status")).toContainText("Designing Lowell House");
  await panel.getByRole("button", { name: "Cancel" }).click();
  await expect(panel.getByRole("button", { name: "Generate" })).toBeEnabled();
  await expect.poll(() => seen).toContain("DELETE");
  await expect(page.getByRole("alert")).toHaveCount(0);
  // The Cancel click must not also submit the form and start a second job.
  await page.waitForTimeout(500);
  expect(seen.filter(s => s.startsWith("POST"))).toHaveLength(1);
});

test("a failed generation shows the generator's error and log", async ({ page }) => {
  await generateOn(page);
  await fakeJob(page, [job({ status: "failed", error: { status: 502, detail: { error: "generator exited with 1", log: "anthropic: overloaded" } } })]);
  await openApp(page);
  await startGenerating(page);
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("generator exited with 1");
  await expect(alert).toContainText("anthropic: overloaded");
});

test("the real API refuses when generate is off on it", async ({ page, request }) => {
  const models = await (await request.get(`${API_URL}/api/v1/models`)).json();
  test.skip(models.modes.generate, "this API has generate on; the refusal can't be seen");
  // The page is told generate is on, but the real API (jobs endpoint, or /predict on an API without one) says no.
  await generateOn(page);
  await openApp(page);
  await startGenerating(page);
  await expect(page.getByRole("alert")).toContainText("turned off");
});

test("without a generator the panel says why and stays disabled", async ({ page, request }) => {
  const models = await (await request.get(`${API_URL}/api/v1/models`)).json();
  test.skip(models.modes.generate, "this API has generate on");
  await openApp(page);
  const panel = page.getByRole("form", { name: "Generate a building" });
  await expect(panel.getByRole("note")).toContainText("Generating is off on this API");
  await expect(panel.getByRole("button", { name: "Generate" })).toBeDisabled();
});
