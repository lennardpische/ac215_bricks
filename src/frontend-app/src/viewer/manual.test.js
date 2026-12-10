import { describe, expect, it } from "vitest";
import { EARLIER, HIDDEN, NEW, billOfMaterials, buildManual, calloutOf, coverStats, lotsOf, pageView, rebrickableCSV,
  sectionOfPage, sizeLabel } from "./manual.js";

const part = (t, c, x0, z0, y, g, rw = 1, rd = 2) => ({ t, c, x0, z0, y, r: 0, rw, rd, x: x0 + rw / 2, z: z0 + rd / 2, g });

// A small studio model: a base (2 steps), a column sub-build made twice and attached, and a roof step.
const model = () => ({
  title: "Tiny Hall",
  description: "A test building.",
  baseplates: [{ w: 16, d: 16, x: 8, z: 8, c: "green", id: "3867" }],
  parts: [
    part("plate 2x4", "green", 0, 0, 0, 1, 2, 4),    // 0  base
    part("plate 2x4", "green", 2, 0, 0, 1, 2, 4),    // 1  base
    part("brick 1x2", "red", 0, 0, 1, 1),            // 2  base
    part("brick 1x2", "red", 0, 2, 1, 2),            // 3  column, copy 1
    part("tile 1x1", "white", 0, 2, 4, 2, 1, 1),     // 4  column, copy 1
    part("brick 1x2", "red", 3, 2, 1, 2),            // 5  column, copy 2
    part("tile 1x1", "white", 3, 2, 4, 2, 1, 1),     // 6  column, copy 2
    part("brick 2x4", "white", 0, 0, 7, 3, 2, 4),    // 7  roof
  ],
  steps: [
    { parts: [0, 1], group: 1, label: "Base" },
    { parts: [2], group: 1, label: "Base" },
    { parts: [3], group: 2, sub: true, label: "Column" },
    { parts: [4], group: 2, sub: true, label: "Column" },
    { parts: [3, 4, 5, 6], group: 2, attach: true, count: 2, label: "Column" },
    { parts: [7], group: 3, label: "Roof" },
  ],
  groups: [
    { name: "Main build", size: 0, count: 1 }, { name: "Base", size: 3, count: 1 },
    { name: "Column", size: 4, count: 2 }, { name: "Roof", size: 1, count: 1 },
  ],
});

describe("buildManual pages", () => {
  const m = buildManual(model());
  const kinds = m.pages.map(p => p.kind);

  it("has a cover, chapters, numbered steps, sub-build steps, an attach step and the parts list", () => {
    expect(kinds).toEqual(["cover", "chapter", "step", "step", "chapter", "sub", "sub", "attach", "chapter", "step", "bom"]);
    expect(m.pages.map(p => p.label)).toEqual([
      "Cover", "Base", "Step 1", "Step 2", "Column (sub-build)", "Column · step 1", "Column · step 2",
      "Step 3 · add Column", "Roof", "Step 4", "Parts list",
    ]);
    expect(m.pages.map(p => p.index)).toEqual(kinds.map((_, i) => i));
  });

  it("numbers main steps through the attach step, and sub-build steps within their sub-build", () => {
    expect(m.pages.filter(p => p.kind === "step" || p.kind === "attach").map(p => p.n)).toEqual([1, 2, 3, 4]);
    expect(m.pages.filter(p => p.kind === "sub").map(p => p.n)).toEqual([1, 2]);
    expect(m.pages[7].count).toBe(2);
  });

  it("gives each chapter its pieces and how many times it is built", () => {
    const chapters = m.pages.filter(p => p.kind === "chapter");
    expect(chapters.map(c => [c.group, c.pieces, c.count, c.sub])).toEqual([[1, 3, 1, false], [2, 4, 2, true], [3, 1, 1, false]]);
  });

  it("lists the cover, the chapters and the parts list in Go to, and finds a page's section", () => {
    expect(m.sections).toEqual([
      { page: 0, label: "Cover" }, { page: 1, label: "Base" }, { page: 4, label: "Column (sub-build)" }, { page: 8, label: "Roof" },
      { page: 10, label: "Parts list" },
    ]);
    expect([0, 3, 6, 7, 9, 10].map(i => sectionOfPage(m.sections, i))).toEqual([0, 1, 2, 2, 3, 4]);
  });

  it("has no chapter pages for a model with one section, and lists runs of steps in Go to", () => {
    const one = model();
    one.steps = [{ parts: [0, 1, 2], group: 1, label: "Base" }, { parts: [3, 4, 5, 6, 7], group: 1, label: "Top" }];
    const single = buildManual(one);
    expect(single.pages.map(p => p.kind)).toEqual(["cover", "step", "step", "bom"]);
    expect(single.sections.map(s => s.label)).toEqual(["Cover", "Base", "Top", "Parts list"]);
  });

  it("opens a chapter once, even when the build order comes back to its section later", () => {
    const back = model();
    back.steps = [
      { parts: [0, 1], group: 1, label: "Base" }, { parts: [7], group: 3, label: "Roof" },
      { parts: [2, 3, 4, 5, 6], group: 1, label: "Base" },
    ];
    expect(buildManual(back).pages.map(p => p.kind === "chapter" ? p.label : p.kind))
      .toEqual(["cover", "Base", "step", "Roof", "step", "step", "bom"]);
  });

  it("splits a long parts list over several pages", () => {
    const big = model();
    const colours = ["red", "blue", "yellow", "black", "white", "green", "tan", "orange", "lime", "darkgray"];
    big.parts = [];
    for (let i = 0; i < 45; i++) big.parts.push(part(["brick 1x2", "brick 1x4", "plate 1x2", "plate 1x4", "tile 1x2"][i % 5], colours[Math.floor(i / 5)], i, 0, 0, 1));
    big.steps = [{ parts: big.parts.map((_, i) => i), group: 1 }];
    const pages = buildManual(big).pages.filter(p => p.kind === "bom");
    expect(pages.map(p => [p.first, p.items.length, p.label])).toEqual([[true, 40, "Parts list"], [false, 6, "Parts list (cont.)"]]);
  });
});

describe("callouts and the parts list", () => {
  const m = buildManual(model());

  it("calls out the parts a step places, with size, name and count", () => {
    expect(calloutOf(m, m.pages[2])).toEqual([{ type: "plate 2x4", colour: "green", count: 2, name: "Plate 2 x 4", size: "2×4" }]);
    expect(calloutOf(m, m.pages[6]).map(l => [l.type, l.count])).toEqual([["tile 1x1", 1]]);
    expect(calloutOf(m, m.pages[7])).toEqual([]);      // attach: the sub-builds are already made
  });

  it("sorts lots by count, then type", () => {
    expect(lotsOf(model(), [2, 3, 7, 5]).map(l => `${l.count} ${l.type}`)).toEqual(["3 brick 1x2", "1 brick 2x4"]);
  });

  it("labels sizes from the type key, the catalogue or the box", () => {
    expect(sizeLabel("brick 1x2")).toBe("1×2");
    expect(sizeLabel("Slope 45", [2, 3, 1])).toBe("2×1");
  });

  it("is the engine's bill of materials, baseplate included", () => {
    expect(billOfMaterials(model()).map(r => [r.n, r.id, r.c])).toEqual([
      [3, "3004", "red"], [2, "3020", "green"], [2, "3070b", "white"], [1, "3867", "green"], [1, "3001", "white"],
    ]);
    expect(m.pages.at(-1).items).toHaveLength(5);
  });

  it("adds box-drawn parts (massing slopes) as their own rows, and leaves them out of the Rebrickable CSV", () => {
    const massing = { parts: [part("brick 1x2", "red", 0, 0, 0), { ...part("Slope 45 2 x 1", "tan", 1, 0, 0), box: [1, 3, 2] }],
                      steps: [{ parts: [0, 1], group: 0, label: "Layer 1" }], groups: [{ name: "Layers 1–1" }] };
    expect(billOfMaterials(massing).map(r => [r.name, r.n])).toEqual([["Brick 1 x 2", 1], ["Slope 45 2 x 1", 1]]);
    const { csv, missing } = rebrickableCSV(massing);
    expect(csv).toBe("Part,Color,Quantity\n3004,4,1\n");
    expect(missing).toBe(1);
    expect(buildManual(massing).pages.map(p => p.kind)).toEqual(["cover", "step", "bom"]);
  });

  it("exports the Rebrickable CSV (Part,Color,Quantity)", () => {
    const { csv, missing } = rebrickableCSV(model());
    const lines = csv.trim().split("\n");
    expect(lines[0]).toBe("Part,Color,Quantity");
    expect(lines).toContain("3004,4,3");
    expect(missing).toBe(0);
  });
});

describe("cover", () => {
  it("counts pieces, steps, sub-builds and colours, and takes the size from the parts", () => {
    const m = buildManual(model());
    const s = coverStats(m.model, m.pages);
    expect(s).toMatchObject({ pieces: 8, steps: 6, subBuilds: 1, colours: ["green", "red", "white"] });
    expect(s.size).toEqual([3, 3, 3]);     // 4 × 4 studs × 0.8 cm, 10 plates × 0.32 cm
  });

  it("uses the engine's stats and colour list when the model has them", () => {
    const withStats = { ...model(), stats: { pieces: 9, size: ["76.8", "64.0", "47.3"] }, colorList: ["red", "green"] };
    const s = coverStats(withStats, buildManual(withStats).pages);
    expect(s.size).toEqual([77, 64, 47]);
    expect(s.pieces).toBe(9);
    expect(s.colours).toEqual(["red", "green"]);
  });
});

describe("pageView", () => {
  const m = buildManual(model());
  const states = i => [...pageView(m, i).state];

  it("shows the whole model on the cover, and nothing 3D on a parts list page", () => {
    expect(states(0)).toEqual(Array(8).fill(NEW));
    expect(pageView(m, 10)).toBeNull();
  });

  it("shows the main build so far with this step's parts new and earlier ones dimmed", () => {
    expect(states(3)).toEqual([EARLIER, EARLIER, NEW, HIDDEN, HIDDEN, HIDDEN, HIDDEN, HIDDEN]);
    expect(pageView(m, 3).frame).toBeNull();
  });

  it("shows a sub-build on its own, framed on the sub-build", () => {
    expect(states(6)).toEqual([HIDDEN, HIDDEN, HIDDEN, EARLIER, NEW, HIDDEN, HIDDEN, HIDDEN]);
    expect(pageView(m, 6).frame.min[0]).toBe(0);
    expect(pageView(m, 6).frame.max[2]).toBe(4);
  });

  it("attaches every copy of the sub-build on the attach step", () => {
    expect(states(7)).toEqual([EARLIER, EARLIER, EARLIER, NEW, NEW, NEW, NEW, HIDDEN]);
    expect(states(9)).toEqual([EARLIER, EARLIER, EARLIER, EARLIER, EARLIER, EARLIER, EARLIER, NEW]);
  });

  it("highlights a chapter's parts on its divider", () => {
    expect(states(4)).toEqual([EARLIER, EARLIER, EARLIER, NEW, NEW, NEW, NEW, EARLIER]);
  });

  it("frames the focus of a step on a big model and hides earlier parts outside the frame", () => {
    const big = model();
    big.parts.push(part("brick 1x2", "red", 100, 100, 0, 1));                 // 8: far away
    big.steps[0] = { ...big.steps[0], parts: [0, 1, 8] };
    big.steps[1] = { ...big.steps[1], focus: [2] };
    const bm = buildManual(big);
    const view = pageView(bm, 3);
    expect(view.frame.min[0]).toBeLessThan(0);
    expect(view.frame.max[0]).toBeGreaterThan(1);
    expect(view.frame.max[0]).toBeLessThan(100);
    expect(view.state[8]).toBe(HIDDEN);
    expect(view.state[0]).toBe(EARLIER);
    expect(view.state[2]).toBe(NEW);
  });
});
