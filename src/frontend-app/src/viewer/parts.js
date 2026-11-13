// Brick Studio's part catalogue in the browser: the same parts.js the compiler uses (src/compiler/studio/engine),
// so the viewer draws exactly the parts the compiler placed. It is a browser-style script that attaches `Parts`
// to window; it builds each part's geometry with three.js on first use, once we hand it our THREE.
//
// Conventions (from parts.js): 1 unit = one stud (8 mm) horizontally, one plate = 0.4 vertically. A part's origin
// is the centre of its footprint at its bottom face. `r` is quarter turns about +y.
import * as THREE from "three";
import "@engine/parts.js";

export const Parts = globalThis.Parts;   // parts.js attaches to window in a browser, globalThis elsewhere (tests)
Parts.setThree(THREE);

export const PLATE = Parts.PLATE;

// A part's colour: hex, plus how metallic or transparent it is (pearl gold, trans-clear windows, ...).
export function colourOf(name) {
  const key = Parts.colorKey(name) ?? "lightgray";
  const c = Parts.COLORS[key];
  return { key, hex: c.hex, metal: c.metal ?? 0, trans: c.trans ?? 0 };
}
