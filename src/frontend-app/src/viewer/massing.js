// Massing models (Model 0, compiler --engine massing; also what the fine-tuned Track A model's BrickSpec compiles to)
// converted into the studio model shape, so one renderer and one build player serve both engines.
//
// A massing brick: {partId, x, y, z, w, d, h, color (LDraw code), slope?}, where (x, z) is the corner of its footprint
// in studs, y its bottom in plates, w × d its footprint as placed, h its height in plates. Pins have w = 0.
//
// - Parts with a Brick Studio shape of the same BrickLink id and footprint (bricks, plates, tiles: all but ~5% of a
//   model) are drawn with that shape, turned a quarter if the footprint is the catalogue's swapped.
// - Slopes and Technic bricks are drawn as plain boxes of the right size: massing records slope direction in its
//   own LDraw-rotation convention, and a box is honest where a wrong-way slope would not be.
// - Massing has no build steps: it is built layer by layer, so each plate layer becomes one step, in sections of
//   ten layers.
import { Parts } from "./parts.js";

const LAYERS_PER_SECTION = 10;

let lookups = null;
function catalogue() {
  if (!lookups) {
    const byId = {}, byLd = {};
    for (const [key, T] of Object.entries(Parts.TYPES)) if (T.id && !(T.id in byId)) byId[T.id] = key;
    for (const [key, c] of Object.entries(Parts.COLORS)) if (!(c.ld in byLd)) byLd[c.ld] = key;
    lookups = { byId, byLd };
  }
  return lookups;
}

// The studio-shaped part for one massing brick, or null for a pin (no footprint).
export function massingPart(b) {
  if (!b.w || !b.d) return null;
  const { byId, byLd } = catalogue();
  const common = { c: byLd[b.color] ?? "lightgray", x0: b.x, z0: b.z, rw: b.w, rd: b.d, x: b.x + b.w / 2, z: b.z + b.d / 2, y: b.y };
  const key = byId[b.partId];
  const T = key && Parts.TYPES[key];
  if (T && !b.slope) {
    if (T.w === b.w && T.d === b.d) return { t: key, r: 0, ...common };
    if (T.w === b.d && T.d === b.w) return { t: key, r: 1, ...common };
  }
  return { t: b.partName || b.partId, box: [b.w, b.h, b.d], r: 0, ...common };
}

export function massingToStudio(model) {
  const parts = model.bricks.map(massingPart).filter(Boolean);
  const layers = [...new Set(parts.map(p => p.y))].sort((a, b) => a - b);
  const stepOfLayer = new Map(layers.map((y, i) => [y, i]));
  const steps = layers.map((y, i) => ({ parts: [], label: `Layer ${i + 1}`, group: Math.floor(i / LAYERS_PER_SECTION), y }));
  parts.forEach((p, i) => steps[stepOfLayer.get(p.y)].parts.push(i));
  const groups = Array.from({ length: Math.ceil(layers.length / LAYERS_PER_SECTION) }, (_, g) => ({
    name: `Layers ${g * LAYERS_PER_SECTION + 1}–${Math.min(layers.length, (g + 1) * LAYERS_PER_SECTION)}`,
  }));
  return { name: model.name, engine: "massing", parts, steps, groups };
}
