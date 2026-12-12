// The jobs client: start a generation, poll it to the end, cancel it, and fall back to /predict.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, generate, isCancelled } from "./api.js";

const json = (status, body) => ({ ok: status < 400, status, json: async () => body, headers: new Headers() });
const job = (over = {}) => ({ id: "j-1", status: "queued", stage: null, message: null, elapsed_s: 0, result: null, error: null, ...over });
const RESULT = { run_id: "v1-studio-g-lowell-house-1", name: "Lowell House", pieces: 3000 };

// A fake API: routes "METHOD path" to a list of responses, served in order (the last one repeats).
function fakeApi(routes) {
  const calls = [];
  const fetch = vi.fn(async (url, options = {}) => {
    const key = `${options.method ?? "GET"} ${new URL(url).pathname}`;
    calls.push({ key, body: options.body && JSON.parse(options.body) });
    const queue = routes[key];
    if (!queue) return json(404, { detail: "Not Found" });
    const next = queue.length > 1 ? queue.shift() : queue[0];
    if (next instanceof Error) throw next;
    return json(...next);
  });
  vi.stubGlobal("fetch", fetch);
  return calls;
}

// Run generate() while advancing fake time until it settles.
async function settle(promise) {
  let done = false;
  promise.finally(() => { done = true; }).catch(() => {});
  while (!done) await vi.advanceTimersByTimeAsync(500);
  return promise;
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("generate", () => {
  it("starts a job, reports each state, and resolves with the result", async () => {
    const calls = fakeApi({
      "POST /api/v1/jobs": [[202, job()]],
      "GET /api/v1/jobs/j-1": [
        [200, job({ status: "running", stage: "generating", message: "Critique round 1 of 3" })],
        [200, job({ status: "running", stage: "compiling" })],
        [200, job({ status: "succeeded", result: RESULT })],
      ],
    });
    const updates = [];
    const result = await settle(generate({ name: "Lowell House", engine: "studio" }, { onUpdate: j => updates.push(j) }));
    expect(result).toEqual(RESULT);
    expect(calls[0].body).toEqual({ name: "Lowell House", engine: "studio", mode: "generate" });
    expect(updates.map(u => u.stage ?? u.status)).toEqual(["queued", "generating", "compiling", "succeeded"]);
  });

  it("turns a failed job into an ApiError with the code and log /predict would have given", async () => {
    fakeApi({
      "POST /api/v1/jobs": [[202, job({ status: "running", stage: "generating" })]],
      "GET /api/v1/jobs/j-1": [[200, job({ status: "failed", error: { status: 502, detail: { error: "generator exited with 1", log: "Traceback…" } } })]],
    });
    const err = await settle(generate({ name: "X" })).catch(e => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 502, message: "generator exited with 1", log: "Traceback…" });
  });

  it("passes on a refusal to start (generate off) without polling", async () => {
    const calls = fakeApi({ "POST /api/v1/jobs": [[501, { detail: "mode=generate is turned off on this deployment" }]] });
    const err = await settle(generate({ name: "X" })).catch(e => e);
    expect(err).toMatchObject({ status: 501, message: "mode=generate is turned off on this deployment" });
    expect(calls).toHaveLength(1);
  });

  it("cancels the job on the API when the signal aborts", async () => {
    const calls = fakeApi({
      "POST /api/v1/jobs": [[202, job({ status: "running", stage: "generating" })]],
      "GET /api/v1/jobs/j-1": [[200, job({ status: "running", stage: "generating" })]],
      "DELETE /api/v1/jobs/j-1": [[200, job({ status: "cancelled" })]],
    });
    const control = new AbortController();
    const running = generate({ name: "X" }, { signal: control.signal });
    await vi.advanceTimersByTimeAsync(2000);
    control.abort();
    const err = await running.catch(e => e);
    expect(isCancelled(err)).toBe(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(calls.map(c => c.key)).toContain("DELETE /api/v1/jobs/j-1");
  });

  it("rides out a short network blip while polling", async () => {
    fakeApi({
      "POST /api/v1/jobs": [[202, job({ status: "running" })]],
      "GET /api/v1/jobs/j-1": [new TypeError("Failed to fetch"), new TypeError("Failed to fetch"), [200, job({ status: "succeeded", result: RESULT })]],
    });
    expect(await settle(generate({ name: "X" }))).toEqual(RESULT);
  });

  it("gives up after three failed polls in a row", async () => {
    fakeApi({
      "POST /api/v1/jobs": [[202, job({ status: "running" })]],
      "GET /api/v1/jobs/j-1": [new TypeError("Failed to fetch")],
    });
    const err = await settle(generate({ name: "X" })).catch(e => e);
    expect(err).toMatchObject({ status: 0 });
    expect(err.message).toContain("Cannot reach the API");
  });

  it("says so when the API forgets the job", async () => {
    fakeApi({ "POST /api/v1/jobs": [[202, job({ status: "running" })]] });   // GET -> 404
    const err = await settle(generate({ name: "X" })).catch(e => e);
    expect(err).toMatchObject({ status: 404 });
    expect(err.message).toContain("no longer knows this generation");
  });

  it("falls back to the blocking /predict on an API without jobs", async () => {
    const calls = fakeApi({ "POST /api/v1/predict": [[200, RESULT]] });       // POST /jobs -> 404
    const updates = [];
    expect(await settle(generate({ name: "X", engine: "studio" }, { onUpdate: j => updates.push(j) }))).toEqual(RESULT);
    expect(calls.map(c => c.key)).toEqual(["POST /api/v1/jobs", "POST /api/v1/predict"]);
    expect(calls[1].body).toEqual({ name: "X", engine: "studio", mode: "generate" });
    expect(updates[0]).toMatchObject({ stage: "generating", blocking: true });
  });
});

describe("the anonymous user id", () => {
  it("goes with generations (job or blocking fallback), not with catalogue builds", async () => {
    const headers = [];
    vi.stubGlobal("fetch", vi.fn(async (url, options = {}) => {
      headers.push([`${options.method ?? "GET"} ${new URL(url).pathname}`, new Headers(options.headers).get("X-User-Id")]);
      if (url.endsWith("/api/v1/jobs")) return json(404, { detail: "Not Found" });
      return json(200, RESULT);
    }));
    await settle(generate({ name: "X" }));
    const { predict } = await import("./api.js");
    await predict({ engine: "studio", building: "harvard-hall" });
    expect(headers[0][0]).toBe("POST /api/v1/jobs");
    expect(headers[0][1]).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
    expect(headers[1]).toEqual(["POST /api/v1/predict", headers[0][1]]);   // the fallback, same id
    expect(headers[2]).toEqual(["POST /api/v1/predict", null]);            // a catalogue build
  });
});
