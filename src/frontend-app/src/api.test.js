import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiUrl, getModels, predict } from "./api.js";

const json = (status, body, headers = {}) => ({
  ok: status < 400, status, json: async () => body, headers: new Headers(headers),
});

afterEach(() => vi.unstubAllGlobals());

describe("apiUrl", () => {
  it("joins API paths to the API's address", () => {
    expect(apiUrl("/api/v1/models")).toBe("http://localhost:8000/api/v1/models");
    expect(apiUrl("api/outputs/x/y/model.json")).toBe("http://localhost:8000/api/outputs/x/y/model.json");
  });

  it("leaves absolute URLs alone", () => {
    expect(apiUrl("https://example.run.app/x")).toBe("https://example.run.app/x");
  });
});

describe("request errors", () => {
  it("returns the body on success", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(200, { engines: {} })));
    expect(await getModels()).toEqual({ engines: {} });
  });

  it("posts predictions as JSON", async () => {
    const fetch = vi.fn(async () => json(200, { pieces: 1 }));
    vi.stubGlobal("fetch", fetch);
    await predict({ engine: "studio", building: "esb" });
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/v1/predict");
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({ engine: "studio", building: "esb" });
  });

  it("turns a plain error detail into the message, with the request id", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(404, { detail: "unknown building 'atlantis'" }, { "X-Request-ID": "abc123" })));
    const err = await predict({ building: "atlantis" }).catch(e => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ message: "unknown building 'atlantis'", status: 404, requestId: "abc123" });
  });

  it("keeps the compiler's log from a compile failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(422, { detail: { error: "compiler exited with 1", log: "boom" } })));
    const err = await predict({ program: "x" }).catch(e => e);
    expect(err).toMatchObject({ message: "compiler exited with 1", log: "boom" });
  });

  it("lists FastAPI's validation problems", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(422, { detail: [{ loc: ["body", "target"], msg: "too small" }] })));
    const err = await predict({ target: 5 }).catch(e => e);
    expect(err.message).toBe("target: too small");
  });

  it("names the API address when nothing answers", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
    const err = await getModels().catch(e => e);
    expect(err).toMatchObject({ status: 0 });
    expect(err.message).toContain("http://localhost:8000");
  });
});
