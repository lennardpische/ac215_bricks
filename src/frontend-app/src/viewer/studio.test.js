// The renderer's bookkeeping, without a GPU: three.js builds meshes and matrices fine in Node.
import { describe, expect, it } from "vitest";
import { buildManualScene, buildStudio, groupParts, partMatrix, partsBox } from "./studio.js";
import { PLATE } from "./parts.js";

const part = (t, c, x0, z0, y, r = 0, rw = 2, rd = 4) => ({ t, c, x0, z0, y, r, rw, rd, x: x0 + rw / 2, z: z0 + rd / 2 });

// 5 parts in 3 steps: two red 2x4 bricks, a white 2x4 brick, a tile, and one boxed slope.
const model = {
  parts: [
    part("brick 2x4", "red", 0, 0, 0),
    part("brick 2x4", "red", 2, 0, 0),
    part("brick 2x4", "white", 0, 0, 3),
    part("tile 1x1", "white", 0, 0, 6, 0, 1, 1),
    { ...part("Slope 45 2 x 1", "tan", 1, 0, 6, 0, 1, 2), box: [1, 3, 2] },
  ],
  steps: [{ parts: [0, 1], group: 0 }, { parts: [2], group: 0 }, { parts: [3, 4], group: 0 }],
  groups: [{ name: "Build" }],
};

const meshes = scene => scene.object.children.filter(m => m.isInstancedMesh);

describe("groupParts", () => {
  it("puts parts of the same type and colour in one group, and boxes by size", () => {
    const groups = groupParts(model.parts);
    expect(groups.map(g => [g.type, g.colour.key, g.parts])).toEqual([
      ["brick 2x4", "red", [0, 1]],
      ["brick 2x4", "white", [2]],
      ["tile 1x1", "white", [3]],
      ["Slope 45 2 x 1", "tan", [4]],
    ]);
    expect(groups[3].box).toEqual([1, 3, 2]);
  });

  it("skips unknown part types that have no box", () => {
    expect(groupParts([part("no such part", "red", 0, 0, 0)])).toEqual([]);
  });
});

describe("partMatrix and partsBox", () => {
  it("places a part at its footprint centre, its bottom in plates", () => {
    const e = partMatrix(part("brick 2x4", "red", 4, 6, 3)).elements;
    expect([e[12], e[13], e[14]]).toEqual([5, 3 * PLATE, 8]);
  });

  it("turns a part a quarter about +y for r = 1", () => {
    const e = partMatrix(part("brick 2x4", "red", 0, 0, 0, 1)).elements;
    expect(e[0]).toBeCloseTo(0);       // local +x no longer points along world +x
    expect(e[2]).toBeCloseTo(-1);      // local +x -> world -z
  });

  it("bounds the model, catalogue heights and box heights alike", () => {
    const box = partsBox(model.parts);
    expect(box.min.toArray()).toEqual([0, 0, 0]);
    expect(box.max.x).toBe(4);
    expect(box.max.y).toBeCloseTo(9 * PLATE);   // the box slope: bottom at 6 plates, 3 plates tall
  });
});

describe("buildStudio step player", () => {
  it("opens on the finished model", () => {
    const scene = buildStudio(model);
    expect(scene.total).toBe(3);
    expect(meshes(scene).map(m => m.count)).toEqual([2, 1, 1, 1]);
  });

  it("shows exactly the parts placed after k steps", () => {
    const scene = buildStudio(model);
    const counts = k => { scene.setStep(k, { animate: false }); return meshes(scene).map(m => m.count); };
    expect(counts(0)).toEqual([0, 0, 0, 0]);
    expect(counts(1)).toEqual([2, 0, 0, 0]);
    expect(counts(2)).toEqual([2, 1, 0, 0]);
    expect(counts(3)).toEqual([2, 1, 1, 1]);
    expect(counts(99)).toEqual([2, 1, 1, 1]);      // clamped to the model
  });

  it("darkens earlier steps while building, full colour when finished", () => {
    const scene = buildStudio(model);
    const red = meshes(scene)[0];
    const shade = i => red.instanceColor.getX(i);
    scene.setStep(2, { animate: false });
    expect(shade(0)).toBeLessThan(1);               // step 1, earlier: dimmed
    scene.setStep(1, { animate: false });
    expect(shade(0)).toBe(1);                       // step 1 is the one just placed
    scene.setStep(3, { animate: false });
    expect(shade(0)).toBe(1);                       // finished: everything in full colour
  });

  it("drops the step just placed in from above, and settles it", () => {
    const scene = buildStudio(model);
    scene.setStep(1, { animate: false });
    const white = meshes(scene)[1];
    const y = () => white.instanceMatrix.array[13];
    scene.setStep(2);                               // forward by one: animated
    const t0 = performance.now();
    scene.tick(t0);
    expect(y()).toBeGreaterThan(3 * PLATE);         // above its resting height
    scene.tick(t0 + 1000);
    expect(y()).toBeCloseTo(3 * PLATE);             // back at rest
  });
});

describe("buildManualScene", () => {
  it("shows, fades or hides each part as a manual page asks", () => {
    const scene = buildManualScene(model);
    const red = meshes(scene)[0];                   // parts 0 and 1
    const full = red.instanceColor.getX(0);
    expect(red.material.color.getHex()).toBe(0xffffff);   // the instances carry the colour
    scene.apply(Uint8Array.from([1, 0, 2, 2, 2])); // part 0 earlier, part 1 hidden
    expect(red.instanceColor.getY(0)).toBeGreaterThan(0.3);   // faded toward pale grey: red gains green
    expect(red.instanceMatrix.array.slice(16, 32).every(v => v === 0)).toBe(true);
    scene.apply(Uint8Array.from([2, 2, 2, 2, 2])); // everything back, in full colour
    expect(red.instanceColor.getX(0)).toBe(full);
    expect(red.instanceColor.getY(0)).toBeLessThan(0.1);
    expect(red.instanceMatrix.array[16 + 12]).toBe(model.parts[1].x);
  });

  it("drops a page's new parts into place when asked to", () => {
    const scene = buildManualScene(model);
    const white = meshes(scene)[1];                 // part 2, resting at y = 3 plates
    const y = () => white.instanceMatrix.array[13];
    scene.apply(Uint8Array.from([1, 1, 2, 0, 0]), { animate: true });
    const t0 = performance.now();
    scene.tick(t0);
    expect(y()).toBeGreaterThan(3 * PLATE);
    scene.tick(t0 + 1000);
    expect(y()).toBeCloseTo(3 * PLATE);
  });
});
