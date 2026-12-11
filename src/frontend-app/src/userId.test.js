import { beforeEach, describe, expect, it } from "vitest";
import { USER_ID_KEY, USER_ID_PATTERN, getUserId, resetPageUserId } from "./userId.js";

// A Storage stand-in: a Map with the two methods the module uses.
function memoryStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  return { getItem: k => (map.has(k) ? map.get(k) : null), setItem: (k, v) => map.set(k, String(v)), map };
}

beforeEach(() => resetPageUserId());

describe("getUserId", () => {
  it("makes an id the API accepts and keeps it", () => {
    const storage = memoryStorage();
    const id = getUserId(storage);
    expect(id).toMatch(USER_ID_PATTERN);
    expect(storage.map.get(USER_ID_KEY)).toBe(id);
    expect(getUserId(storage)).toBe(id);
  });

  it("reuses an id from an earlier visit", () => {
    expect(getUserId(memoryStorage({ [USER_ID_KEY]: "abcdefgh-1234" }))).toBe("abcdefgh-1234");
  });

  it("replaces a stored value the API would reject", () => {
    for (const bad of ["short", "has spaces in it", "x".repeat(65), "<script>"]) {
      const storage = memoryStorage({ [USER_ID_KEY]: bad });
      const id = getUserId(storage);
      expect(id).not.toBe(bad);
      expect(id).toMatch(USER_ID_PATTERN);
      expect(storage.map.get(USER_ID_KEY)).toBe(id);
    }
  });

  it("without storage, keeps one id for the page", () => {
    const id = getUserId(null);
    expect(id).toMatch(USER_ID_PATTERN);
    expect(getUserId(null)).toBe(id);
  });

  it("when storage throws (blocked or full), still answers with a page id", () => {
    const broken = { getItem() { throw new Error("SecurityError"); }, setItem() { throw new Error("QuotaExceededError"); } };
    const id = getUserId(broken);
    expect(id).toMatch(USER_ID_PATTERN);
    expect(getUserId(broken)).toBe(id);
  });

  it("works without crypto.randomUUID (older browsers)", () => {
    const id = getUserId(memoryStorage(), { getRandomValues: a => a.fill(171) });
    expect(id).toBe("ab".repeat(16));
  });
});
