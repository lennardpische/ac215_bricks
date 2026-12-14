import { describe, expect, it } from "vitest";
import { BUILDS_KEY, MAX_BUILDS, addBuild, loadBuilds } from "./buildHistory.js";

function memory(initial = {}) {
  const data = { ...initial };
  return { getItem: k => data[k] ?? null, setItem: (k, v) => { data[k] = String(v); }, data };
}
const build = (n, extra = {}) => ({ run_id: `v1-brickspec-g-b${n}`, key: `b${n}`, name: `Building ${n}`, engine: "brickspec",
                                   score: 92, pieces: 1500, files: { model: `/api/outputs/v1-brickspec-g-b${n}/b${n}/model.json` }, ...extra });

describe("buildHistory", () => {
  it("starts empty, and keeps a finished build without its log or agent details", () => {
    const s = memory();
    expect(loadBuilds(s)).toEqual([]);
    const list = addBuild(build(1, { log: "x".repeat(4000), agent: { n: 4 }, generator: { history: [] }, brickspec: {}, program_source: "p" }), s, 1000);
    expect(list).toHaveLength(1);
    expect(list[0]).toMatchObject({ run_id: "v1-brickspec-g-b1", savedAt: 1000, program_source: "p" });
    for (const k of ["log", "agent", "generator", "brickspec"]) expect(list[0]).not.toHaveProperty(k);
    expect(loadBuilds(s)).toEqual(list);
  });

  it("puts the newest first, keeps each run once and at most MAX_BUILDS", () => {
    const s = memory();
    for (let i = 0; i < MAX_BUILDS + 5; i++) addBuild(build(i), s, i);
    addBuild(build(3), s, 999);
    const list = loadBuilds(s);
    expect(list).toHaveLength(MAX_BUILDS);
    expect(list[0]).toMatchObject({ run_id: "v1-brickspec-g-b3", savedAt: 999 });
    expect(list.filter(b => b.run_id === "v1-brickspec-g-b3")).toHaveLength(1);
  });

  it("ignores what it cannot use: bad JSON, no storage, entries without files", () => {
    expect(loadBuilds(memory({ [BUILDS_KEY]: "not json" }))).toEqual([]);
    expect(loadBuilds(memory({ [BUILDS_KEY]: JSON.stringify([{ run_id: "x" }, build(1)]) }))).toHaveLength(1);
    expect(loadBuilds(null)).toEqual([]);
    expect(addBuild(build(1), null)).toHaveLength(1);       // still listed for this page load
    expect(addBuild({ name: "no run" }, memory())).toEqual([]);
  });

  it("still returns the list when storage is full", () => {
    const s = memory();
    s.setItem = () => { throw new Error("QuotaExceededError"); };
    expect(addBuild(build(1), s)).toHaveLength(1);
  });
});
