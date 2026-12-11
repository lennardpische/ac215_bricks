import { describe, expect, it } from "vitest";
import { countDone, inventory, manualPages, nextBoundary, orderByStep, partsInRange, partsOfStep, prevBoundary, sectionAt,
         sections, stepOfParts } from "./steps.js";

// A small model in the studio shape: 6 parts, 4 steps, 2 sections.
const model = {
  parts: [
    { t: "plate 2x4", c: "green" },     // 0
    { t: "brick 1x2", c: "red" },       // 1
    { t: "brick 1x2", c: "red" },       // 2
    { t: "tile 1x1", c: "white" },      // 3
    { t: "brick 1x2", c: "red" },       // 4
    { t: "plate 2x4", c: "green" },     // 5
  ],
  steps: [
    { parts: [0, 5], group: 1 },        // step 1: base
    { parts: [1, 2], group: 1 },        // step 2: base
    { parts: [4], group: 2 },           // step 3: walls
    { parts: [3], group: 2 },           // step 4: walls
  ],
  groups: [{ name: "Main build" }, { name: "Base" }, { name: "Walls" }],
};

describe("stepOfParts", () => {
  it("maps every part to the step that places it", () => {
    expect([...stepOfParts(model)]).toEqual([0, 1, 1, 3, 2, 0]);
  });

  it("leaves parts no step places at -1", () => {
    const m = { ...model, parts: [...model.parts, { t: "tile 1x1", c: "white" }] };
    expect(stepOfParts(m)[6]).toBe(-1);
  });
});

describe("orderByStep and countDone", () => {
  const stepOf = stepOfParts(model);
  const ordered = orderByStep([0, 1, 2, 3, 4, 5], stepOf);

  it("sorts parts by step, keeping the order within a step", () => {
    expect(ordered).toEqual([0, 5, 1, 2, 4, 3]);
  });

  it("counts the parts placed after k steps as a prefix", () => {
    expect([0, 1, 2, 3, 4].map(k => countDone(ordered, stepOf, k))).toEqual([0, 2, 4, 5, 6]);
  });

  it("always counts parts that no step places", () => {
    const withLoose = orderByStep([0, 1, 9], Int32Array.from([0, 1, 0, 0, 0, 0, 0, 0, 0, -1]));
    expect(countDone(withLoose, Int32Array.from([0, 1, 0, 0, 0, 0, 0, 0, 0, -1]), 0)).toBe(1);
  });
});

describe("sections", () => {
  const secs = sections(model);

  it("lists the manual's sections where they start", () => {
    expect(secs).toEqual([{ name: "Base", group: 1, start: 0 }, { name: "Walls", group: 2, start: 2 }]);
  });

  it("knows which section the step just placed belongs to", () => {
    expect(sectionAt(secs, 0)).toBeNull();
    expect(sectionAt(secs, 2).name).toBe("Base");
    expect(sectionAt(secs, 3).name).toBe("Walls");
  });

  it("jumps forward and back by whole sections, clamped to the model", () => {
    expect(nextBoundary(secs, 0, 4)).toBe(2);
    expect(nextBoundary(secs, 2, 4)).toBe(4);
    expect(nextBoundary(secs, 4, 4)).toBe(4);
    expect(prevBoundary(secs, 4)).toBe(2);
    expect(prevBoundary(secs, 2)).toBe(0);
    expect(prevBoundary(secs, 0)).toBe(0);
  });
});

describe("partsOfStep", () => {
  it("counts a step's parts by type and colour, most numerous first", () => {
    expect(partsOfStep(model, 1)).toEqual([{ type: "plate 2x4", colour: "green", count: 2 }]);
    expect(partsOfStep(model, 2)).toEqual([{ type: "brick 1x2", colour: "red", count: 2 }]);
  });

  it("is empty before the first step and after the last", () => {
    expect(partsOfStep(model, 0)).toEqual([]);
    expect(partsOfStep(model, 5)).toEqual([]);
  });
});

describe("the instruction manual", () => {
  it("has one page per section, each covering that section's steps", () => {
    expect(manualPages(model)).toEqual([
      { n: 1, name: "Base", start: 0, end: 2 },
      { n: 2, name: "Walls", start: 2, end: 4 },
    ]);
  });

  it("lists the parts a page's steps place", () => {
    expect(partsInRange(model, 0, 2)).toEqual([
      { type: "brick 1x2", colour: "red", count: 2 },
      { type: "plate 2x4", colour: "green", count: 2 },
    ]);
    expect(partsInRange(model, 2, 4)).toEqual([
      { type: "brick 1x2", colour: "red", count: 1 },
      { type: "tile 1x1", colour: "white", count: 1 },
    ]);
  });

  it("inventories every part, even one no step places", () => {
    const m = { ...model, parts: [...model.parts, { t: "tile 1x1", c: "white" }] };
    expect(inventory(m)).toEqual([
      { type: "brick 1x2", colour: "red", count: 3 },
      { type: "plate 2x4", colour: "green", count: 2 },
      { type: "tile 1x1", colour: "white", count: 2 },
    ]);
  });
});
