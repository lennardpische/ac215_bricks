// Milestone 5: choosing who designs a building (Claude or Qwen + RAG) and the daily limits on generating
// (GET /api/v1/limits, 429 from POST /api/v1/jobs). Limits and jobs are faked with page.route, so these run against
// any API, with or without Redis and the limits code.
import { expect, test } from "@playwright/test";
import { API_URL, generateOn, json, openApp } from "./helpers.js";

const JOBS = `${API_URL}/api/v1/jobs`;
const RESET = "2026-12-11T05:00:00Z";
const limits = (claudeUsed, qwenUsed = 0) => ({
  day: "2026-12-11", reset_at: RESET, retry_after_s: 3600,
  generators: {
    claude: { label: "Claude", limit: 3, used: claudeUsed, remaining: 3 - claudeUsed, global: { limit: 100, used: 40, remaining: 60 } },
    qwen: { label: "Qwen", limit: 10, used: qwenUsed, remaining: 10 - qwenUsed, global: { limit: 1000, used: 5, remaining: 995 } },
  },
});
const limitHit = { detail: "Daily limit reached: 3 Claude builds per visitor.", limit: "claude_per_user", generator: "claude",
                   scope: "user", max: 3, used: 3, remaining: 0, reset_at: RESET, retry_after_s: 3600 };

// Serve /limits from the given state; each call reads the state again, so a test can change it between calls.
async function fakeLimits(page, state) {
  const userIds = [];
  await page.route(`${API_URL}/api/v1/limits`, route => {
    userIds.push(route.request().headers()["x-user-id"]);
    return json(route, 200, state.current);
  });
  return userIds;
}

const panelOf = page => page.getByRole("form", { name: "Generate a building" });

test("Qwen + RAG is offered when the API runs it, and goes out as engine brickspec with the visitor's id", async ({ page }) => {
  await generateOn(page, { brickspec: true });
  await fakeLimits(page, { current: limits(0) });
  let sent;
  await page.route(JOBS, route => {
    sent = { body: route.request().postDataJSON(), userId: route.request().headers()["x-user-id"] };
    return json(route, 202, { id: "j-e2e", status: "queued" });
  });
  await page.route(`${JOBS}/j-e2e`, route => json(route, 200, { id: "j-e2e", status: "running", stage: "generating" }));
  await openApp(page);
  const panel = panelOf(page);

  await expect(panel.getByText("3 of 3 Claude builds left today.")).toBeVisible();
  await expect(panel.getByLabel("Engine")).toBeVisible();
  await panel.getByRole("radio", { name: /Qwen \+ RAG/ }).check();
  await expect(panel.getByLabel("Engine")).toHaveCount(0);
  await expect(panel.getByText("10 of 10 Qwen + RAG builds left today.")).toBeVisible();

  await panel.getByLabel("Building name").fill("Lowell House");
  await panel.getByRole("button", { name: "Generate" }).click();
  await expect.poll(() => sent).toBeTruthy();
  expect(sent.body).toEqual({ name: "Lowell House", engine: "brickspec", mode: "generate" });
  expect(sent.userId).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
});

test("without the Qwen engine the choice says so and Claude is used", async ({ page }) => {
  await generateOn(page, { brickspec: false });
  await openApp(page);
  const qwen = panelOf(page).getByRole("radio", { name: /Qwen \+ RAG/ });
  await expect(qwen).toBeDisabled();
  await expect(panelOf(page).getByText("Not running on this deployment yet.")).toBeVisible();
  await expect(panelOf(page).getByRole("radio", { name: /Claude/ })).toBeChecked();
});

test("the same visitor id is used for limits and kept across reloads", async ({ page }) => {
  await generateOn(page);
  const userIds = await fakeLimits(page, { current: limits(1) });
  await openApp(page);
  await expect(panelOf(page).getByText("2 of 3 Claude builds left today.")).toBeVisible();
  await page.reload();
  await expect(panelOf(page).getByText("2 of 3 Claude builds left today.")).toBeVisible();
  expect(userIds.length).toBeGreaterThanOrEqual(2);
  expect(new Set(userIds).size).toBe(1);
});

test("hitting the daily limit: the panel says when it resets and switches to Qwen + RAG", async ({ page }) => {
  await generateOn(page, { brickspec: true });
  const state = { current: limits(2) };
  await fakeLimits(page, state);
  await page.route(JOBS, route => {
    state.current = limits(3);
    return route.fulfill({ status: 429, contentType: "application/json", headers: { "Retry-After": "3600" },
                           body: JSON.stringify(limitHit) });
  });
  await openApp(page);
  const panel = panelOf(page);
  await expect(panel.getByText("1 of 3 Claude builds left today.")).toBeVisible();
  await panel.getByLabel("Building name").fill("Lowell House");
  await panel.getByRole("button", { name: "Generate" }).click();

  const notice = panel.getByRole("note", { name: "Daily limit" });
  await expect(notice).toContainText("You've used today's 3 Claude builds.");
  await expect(notice).toContainText(/They reset at \d{1,2}:\d{2}/);
  await expect(panel.getByRole("button", { name: "Generate" })).toBeDisabled();
  await expect(page.getByRole("alert")).toHaveCount(0);

  await notice.getByRole("button", { name: "Use Qwen + RAG" }).click();
  await expect(panel.getByRole("radio", { name: /Qwen \+ RAG/ })).toBeChecked();
  await expect(panel.getByText("10 of 10 Qwen + RAG builds left today.")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Generate" })).toBeEnabled();
});

test("everyone's builds used up is worded as a shared limit", async ({ page }) => {
  await generateOn(page);
  const day = limits(0);
  day.generators.claude.global = { limit: 100, used: 100, remaining: 0 };
  await fakeLimits(page, { current: day });
  await openApp(page);
  await expect(panelOf(page).getByRole("note", { name: "Daily limit" }))
    .toContainText("Today's Claude builds are used up for everyone (100 in all).");
});

test("a full job queue says the API is busy and how long to wait", async ({ page }) => {
  await generateOn(page);
  await fakeLimits(page, { current: limits(0) });
  await page.route(JOBS, route => route.fulfill({ status: 429, contentType: "application/json",
    // As the API sends it: Retry-After, exposed to the page across origins (CORS expose_headers).
    headers: { "Retry-After": "30", "Access-Control-Expose-Headers": "Retry-After" }, body: JSON.stringify({ detail: "The job queue is full." }) }));
  await openApp(page);
  const panel = panelOf(page);
  await panel.getByLabel("Building name").fill("Lowell House");
  await panel.getByRole("button", { name: "Generate" }).click();
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("Too busy right now");
  await expect(alert).toContainText("The job queue is full. Try again in about 30 seconds.");
  await expect(panel.getByRole("note", { name: "Daily limit" })).toHaveCount(0);
  await expect(panel.getByRole("button", { name: "Generate" })).toBeEnabled();
});
