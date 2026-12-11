import { describe, expect, it } from "vitest";
import { quotaFor, resetTime, withLimitHit } from "./limits.js";

const limits = (claude = {}, qwen = {}) => ({
  day: "2026-12-10", reset_at: "2026-12-11T00:00:00Z", retry_after_s: 3600,
  generators: {
    claude: { label: "Claude", limit: 3, used: 1, remaining: 2, global: { limit: 100, used: 40, remaining: 60 }, ...claude },
    qwen: { label: "Qwen", limit: 10, used: 0, remaining: 10, global: { limit: 1000, used: 0, remaining: 1000 }, ...qwen },
  },
});

describe("quotaFor", () => {
  it("reads a generator's day, under the API's name for it", () => {
    expect(quotaFor(limits(), "claude")).toEqual({ max: 3, left: 2, globalMax: 100, globalLeft: 60, exhausted: null,
                                                   resetAt: "2026-12-11T00:00:00Z" });
    expect(quotaFor(limits(), "qwen-rag")).toMatchObject({ max: 10, left: 10 });
  });

  it("says whose builds ran out", () => {
    expect(quotaFor(limits({ used: 3, remaining: 0 }), "claude").exhausted).toBe("user");
    expect(quotaFor(limits({ global: { limit: 100, used: 100, remaining: 0 } }), "claude").exhausted).toBe("global");
  });

  it("is null when the API reported nothing for it", () => {
    expect(quotaFor(null, "claude")).toBeNull();
    expect(quotaFor({ generators: {} }, "claude")).toBeNull();
    expect(quotaFor(limits(), "nope")).toBeNull();
  });
});

describe("withLimitHit", () => {
  it("marks this visitor's builds as used up after a 429", () => {
    const hit = { generator: "claude", scope: "user", max: 3, used: 3, remaining: 0, resetAt: "2026-12-11T05:00:00Z" };
    const q = quotaFor(withLimitHit(limits(), hit), "claude");
    expect(q).toMatchObject({ left: 0, max: 3, exhausted: "user", resetAt: "2026-12-11T05:00:00Z" });
  });

  it("marks everyone's builds as used up after a global 429, even with no limits loaded", () => {
    const hit = { generator: "claude", scope: "global", max: 100, used: 100, remaining: 0, resetAt: null };
    expect(quotaFor(withLimitHit(limits(), hit), "claude")).toMatchObject({ left: 2, exhausted: "global" });
    expect(quotaFor(withLimitHit(null, { ...hit, scope: "user", max: 3, used: 3 }), "claude"))
      .toMatchObject({ left: 0, max: 3, exhausted: "user" });
  });

  it("leaves the limits alone for a 429 that names no generator (a full queue)", () => {
    const l = limits();
    expect(withLimitHit(l, null)).toBe(l);
    expect(withLimitHit(l, {})).toBe(l);
  });
});

describe("resetTime", () => {
  it("formats a time, and gives null for none", () => {
    expect(resetTime("2026-12-11T00:00:00Z")).toMatch(/\d/);
    expect(resetTime(null)).toBeNull();
    expect(resetTime("soon")).toBeNull();
  });
});
