// What GET /api/v1/limits (or a 429) says about one generator, in the shape the Generate panel needs.
import { GENERATORS } from "./api.js";

// The day's numbers for a generator ("claude" or "qwen-rag"), or null when the API did not report them.
// exhausted is "user" when this visitor has used their builds, "global" when everyone's builds are used up.
export function quotaFor(limits, generator) {
  const g = limits?.generators?.[GENERATORS[generator]?.limitKey];
  if (!g || typeof g.limit !== "number") return null;
  const left = Math.max(0, g.remaining ?? g.limit - (g.used ?? 0));
  const globalLeft = typeof g.global?.remaining === "number" ? Math.max(0, g.global.remaining) : null;
  return {
    max: g.limit,
    left,
    globalMax: g.global?.limit ?? null,
    globalLeft,
    exhausted: left === 0 ? "user" : globalLeft === 0 ? "global" : null,
    resetAt: limits.reset_at ?? null,
  };
}

// The limits after a 429 for one generator (ApiError.limit), so the page shows it as used up without a refetch.
export function withLimitHit(limits, hit) {
  const key = hit?.generator === "qwen" || hit?.generator === "qwen-rag" ? "qwen" : hit?.generator;
  if (!key) return limits;
  const prev = limits?.generators?.[key] ?? {};
  const max = hit.max ?? prev.limit;
  const used = hit.used ?? max;
  const next = hit.scope === "global"
    ? { ...prev, limit: prev.limit ?? max, global: { ...prev.global, limit: max, used, remaining: 0 } }
    : { ...prev, limit: max, used, remaining: 0 };
  if (typeof next.limit !== "number") return limits;
  return { ...limits, reset_at: hit.resetAt ?? limits?.reset_at ?? null,
           generators: { ...limits?.generators, [key]: next } };
}

// "7:00 PM" in the visitor's own time zone, or null for a missing or bad time.
export function resetTime(iso) {
  const t = iso ? new Date(iso) : null;
  return t && !Number.isNaN(t.getTime()) ? t.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : null;
}
