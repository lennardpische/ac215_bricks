import { describe, expect, it } from "vitest";
import { massingPart, massingToStudio } from "./massing.js";
import { Parts } from "./parts.js";

// Massing bricks as the compiler writes them (x, z: footprint corner in studs; y: bottom in plates).
const brick2x4 = { partId: "3001", partName: "Brick 2 x 4", x: 4, y: 0, z: 6, w: 2, d: 4, h: 3, color: 15 };
const brick4x2 = { ...brick2x4, w: 4, d: 2 };
const slope = { partId: "3040b", partName: "Slope 45 2 x 1", x: 2, y: 3, z: 3, w: 1, d: 2, h: 3, color: 28,
  slope: { dir: [-1, 0], rise: 3, rot: 270 } };
const pin = { partId: "2780", partName: "Technic Pin", x: 1, y: 1, z: 1, w: 0, d: 0, h: 0, color: 0 };

describe("massingPart", () => {
  it("uses the Brick Studio shape with the same BrickLink id and footprint", () => {
    const p = massingPart(brick2x4);
    expect(Parts.TYPES[p.t].id).toBe("3001");
    expect(p.box).toBeUndefined();
    expect(p).toMatchObject({ c: "white", x: 5, z: 8, y: 0, rw: 2, rd: 4 });
  });

  it("turns a quarter when the footprint is the catalogue's, swapped", () => {
    const T = Parts.TYPES[massingPart(brick2x4).t];
    const [same, swapped] = T.w === 2 ? [brick2x4, brick4x2] : [brick4x2, brick2x4];
    expect(massingPart(same).r).toBe(0);
    expect(massingPart(swapped).r).toBe(1);
  });

  it("draws slopes as boxes of their size, in their colour", () => {
    expect(massingPart(slope)).toMatchObject({ t: "Slope 45 2 x 1", box: [1, 3, 2], c: "darktan", r: 0 });
  });

  it("skips pins, which have no footprint", () => {
    expect(massingPart(pin)).toBeNull();
  });

  it("falls back to light grey for an LDraw colour Brick Studio does not have", () => {
    expect(massingPart({ ...brick2x4, color: 99999 }).c).toBe("lightgray");
  });
});

describe("massingToStudio", () => {
  const model = { name: "Test 1:100", bricks: [brick2x4, { ...brick2x4, y: 3 }, slope, pin, { ...brick2x4, y: 0, x: 10 }] };
  const shaped = massingToStudio(model);

  it("keeps every brick with a footprint and drops pins", () => {
    expect(shaped.parts).toHaveLength(4);
    expect(shaped.engine).toBe("massing");
  });

  it("makes one build step per plate layer, bottom up", () => {
    expect(shaped.steps.map(s => s.y)).toEqual([0, 3]);
    expect(shaped.steps[0].parts).toHaveLength(2);
    expect(shaped.steps[1].parts).toHaveLength(2);
    expect(shaped.steps.flatMap(s => s.parts).sort()).toEqual([0, 1, 2, 3]);
  });

  it("groups layers into sections of ten", () => {
    const tall = { name: "Tower", bricks: Array.from({ length: 25 }, (_, i) => ({ ...brick2x4, y: i * 3 })) };
    const s = massingToStudio(tall);
    expect(s.groups.map(g => g.name)).toEqual(["Layers 1–10", "Layers 11–20", "Layers 21–25"]);
    expect(s.steps[10].group).toBe(1);
  });
});
