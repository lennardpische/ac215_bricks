// Daily generation limits: GET /api/v1/limits, and what a 429 carries (docs/milestone5/JOBS-AND-LIMITS.md).
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, generate, getLimits, predict, startJob } from "./api.js";

const json = (status, body, headers = {}) => ({ ok: status < 400, status, json: async () => body, headers: new Headers(headers) });
const LIMITS = {
  day: "2026-12-14", reset_at: "2026-12-15T00:00:00Z", retry_after_s: 3600,
  generators: {
    claude: { label: "Claude", limit: 3, used: 1, remaining: 2, global: { limit: 100, used: 40, remaining: 60 } },
    qwen: { label: "Qwen + RAG", limit: 10, used: 0, remaining: 10, global: null },
  },
};
const OVER = {
  detail: "You have used today's 3 Claude generations", limit: "claude_per_user", generator: "claude", scope: "user",
  max: 3, used: 3, remaining: 0, reset_at: "2026-12-15T00:00:00Z", retry_after_s: 3600,
};

afterEach(() => vi.unstubAllGlobals());

describe("getLimits", () => {
  it("asks for this user's limits and returns them", async () => {
    const fetch = vi.fn(async () => json(200, LIMITS));
    vi.stubGlobal("fetch", fetch);
    expect(await getLimits()).toEqual(LIMITS);
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/v1/limits");
    expect(new Headers(options.headers).get("X-User-Id")).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
  });

  it("is null on an API without limits", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(404, { detail: "Not Found" })));
    expect(await getLimits()).toBeNull();
  });

  it("passes on other failures (Redis down is a 503)", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(503, { detail: "limit counters unavailable" })));
    await expect(getLimits()).rejects.toMatchObject({ status: 503, message: "limit counters unavailable" });
  });
});

describe("a 429", () => {
  it("for a daily limit carries which one, what is left and when to retry", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(429, OVER, { "Retry-After": "3600" })));
    const err = await startJob({ name: "X", generator: "claude" }).catch(e => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 429, message: "You have used today's 3 Claude generations", retryAfter: 3600 });
    expect(err.limit).toEqual({ generator: "claude", scope: "user", max: 3, used: 3, remaining: 0, resetAt: "2026-12-15T00:00:00Z" });
  });

  it("for the global cap says so in its scope", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(429, { ...OVER, scope: "global", max: 100, used: 100 })));
    const err = await startJob({ name: "X" }).catch(e => e);
    expect(err.limit).toMatchObject({ scope: "global", max: 100 });
  });

  it("reads the wait from the body when the header is not exposed", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(429, OVER)));
    expect((await startJob({ name: "X" }).catch(e => e)).retryAfter).toBe(3600);
  });

  it("for a full job queue has a wait but no limit", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(429, { detail: "too many generations running; try again shortly" }, { "Retry-After": "30" })));
    const err = await startJob({ name: "X" }).catch(e => e);
    expect(err).toMatchObject({ retryAfter: 30, limit: null });
  });

  it("reaches the page from generate(), without polling", async () => {
    const fetch = vi.fn(async () => json(429, OVER));
    vi.stubGlobal("fetch", fetch);
    const err = await generate({ name: "X" }).catch(e => e);
    expect(err.limit.generator).toBe("claude");
    expect(fetch).toHaveBeenCalledOnce();
  });

  it("other errors have no limit details", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(404, { detail: "unknown building" })));
    expect(await predict({ building: "x" }).catch(e => e)).toMatchObject({ limit: null, retryAfter: null });
  });
});
