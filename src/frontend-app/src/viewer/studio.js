// Turns a studio model.json (compiler --engine studio) into three.js objects with the real part shapes.
//
// A landmark has thousands of parts but only a few dozen distinct (part type, colour) pairs, so each pair becomes
// one InstancedMesh: the GPU draws one shape many times, at each placement. Washington: 4,030 parts → 51 types.
//
// Each part in model.json: t (part type), c (colour), x/z (centre of its footprint, studs), y (bottom, plates),
// r (quarter turns about +y), rw/rd (its footprint after rotation). See src/viewer/parts.js for the conventions.
import * as THREE from "three";
import { Parts, PLATE, colourOf } from "./parts.js";
import { countDone, orderByStep, stepOfParts } from "./steps.js";

const UP = new THREE.Vector3(0, 1, 0);
const ONE = new THREE.Vector3(1, 1, 1);

// One material per colour, shared by every mesh in that colour.
function makeMaterial(colour) {
  const m = new THREE.MeshStandardMaterial({ color: colour.hex, roughness: 0.42, metalness: colour.metal });
  if (colour.trans) Object.assign(m, { transparent: true, opacity: colour.trans, depthWrite: false });
  return m;
}

// Where each part sits: position and rotation as one matrix.
export function partMatrix(p, out = new THREE.Matrix4()) {
  const q = new THREE.Quaternion().setFromAxisAngle(UP, ((p.r || 0) * Math.PI) / 2);
  return out.compose(new THREE.Vector3(p.x, p.y * PLATE, p.z), q, ONE);
}

// Group the parts that can share one InstancedMesh. Returns [{type, w, d, colour, parts: [index, ...]}].
export function groupParts(parts) {
  const groups = new Map();
  parts.forEach((p, i) => {
    // A part is drawn with its catalogue shape, or as a plain box when it carries `box: [w, h, d]` (massing slopes,
    // Technic bricks). Unknown types without a box are skipped: the compiler would have refused them.
    if (!Parts.TYPES[p.t] && !p.box) return;
    const colour = colourOf(p.c);
    const key = p.box ? `box|${p.box.join("x")}|${colour.key}` : `${p.t}|${p.w ?? ""}x${p.d ?? ""}|${colour.key}`;
    if (!groups.has(key)) groups.set(key, { type: p.t, w: p.w, d: p.d, box: p.box, colour, parts: [] });
    groups.get(key).parts.push(i);
  });
  return [...groups.values()];
}

// A part's height in plates: from the catalogue, or from its box.
function heightOf(p) {
  return p.box ? p.box[1] : Parts.TYPES[p.t]?.h;
}

// The model's extent in world units: footprints in studs, heights in plates × 0.4.
export function partsBox(parts) {
  const box = new THREE.Box3();
  for (const p of parts) {
    const h = heightOf(p);
    if (h == null) continue;
    box.expandByPoint(new THREE.Vector3(p.x0, p.y * PLATE, p.z0));
    box.expandByPoint(new THREE.Vector3(p.x0 + p.rw, (p.y + h) * PLATE, p.z0 + p.rd));
  }
  return box;
}

// A plain box of w × d studs and h plates, origin at the centre of its bottom face (as parts.js shapes are), with
// the same small gap between neighbours.
function boxGeometry([w, h, d]) {
  const H = h * PLATE;
  return new THREE.BoxGeometry(w - 0.02, H - 0.012, d - 0.02).translate(0, H / 2, 0);
}

// While a model is being built step by step, parts from earlier steps are drawn darker so the step just placed
// stands out; the finished model is drawn in full colour.
const EARLIER = new THREE.Color(0.55, 0.55, 0.55);
const CURRENT = new THREE.Color(1, 1, 1);
// On a manual page, darker still, so a section's new bricks stand out on paper. Linear values: 0.1 shows as about a
// third of full brightness once converted to sRGB.
const BEFORE_PAGE = new THREE.Color(0.1, 0.1, 0.1);
// The step just placed drops in from 2.4 units (two bricks) above over a quarter second.
const DROP_HEIGHT = 2.4;
const DROP_MS = 250;

// Builds the scene and returns a small controller for the step player:
//   { object, box, total, setStep(k), tick(now) }
// total = number of steps; setStep(k) shows the model after k steps (k = total: finished); tick() runs each frame.
// setStep(k, {newFrom: j}) shows the parts of steps j..k-1 in full colour and earlier ones dimmed (a manual page).
export function buildStudio(model) {
  const root = new THREE.Group();
  const materials = new Map();
  const material = colour => {
    if (!materials.has(colour.key)) materials.set(colour.key, makeMaterial(colour));
    return materials.get(colour.key);
  };
  const glass = makeMaterial(colourOf("transclear"));
  const m4 = new THREE.Matrix4();
  const stepOf = stepOfParts(model);
  const total = model.steps.length;
  const meshes = [];        // every InstancedMesh, with its parts ordered by step

  for (const g of groupParts(model.parts)) {
    // Instances in step order: "placed after k steps" is then the first countDone(...) instances of each mesh.
    const ordered = orderByStep(g.parts, stepOf);
    const geometry = g.box ? boxGeometry(g.box) : Parts.geometry(g.type, g.w, g.d);
    const mesh = new THREE.InstancedMesh(geometry, material(g.colour), ordered.length);
    // Window glass and door leaves are separate shapes in parts.js, always transparent.
    const insert = g.box ? null : Parts.insertGeometry(g.type);
    const pane = insert ? new THREE.InstancedMesh(insert, glass, ordered.length) : null;
    ordered.forEach((pi, k) => {
      partMatrix(model.parts[pi], m4);
      mesh.setMatrixAt(k, m4);
      pane?.setMatrixAt(k, m4);
      mesh.setColorAt(k, CURRENT);
    });
    for (const m of [mesh, pane].filter(Boolean)) {
      // parts.js geometries are a shared cache (kept on clear()); our own boxes belong to this mesh.
      m.userData = { sharedGeometry: !g.box, parts: ordered, type: g.type, colour: g.colour.key };
      m.computeBoundingSphere();
      // Keep each part's resting position, for the drop-in animation to return to.
      m.userData.rest = m.instanceMatrix.array.slice();
      root.add(m);
      meshes.push(m);
    }
  }

  let shown = total;
  let drop = null;          // the running drop-in animation: {start, items: [{mesh, from, to}]}

  // Put every animated part back at rest (the end state of the animation).
  function settle() {
    if (!drop) return;
    for (const { mesh, from, to } of drop.items) {
      const a = mesh.instanceMatrix.array, rest = mesh.userData.rest;
      for (let i = from; i < to; i++) a[i * 16 + 13] = rest[i * 16 + 13];
      mesh.instanceMatrix.needsUpdate = true;
    }
    drop = null;
  }

  // Show the model after k steps. Stepping forward by exactly one animates that step's parts dropping into place;
  // any other move (back, a jump, the scrubber) just shows the result.
  function setStep(k, { animate = true, newFrom = null } = {}) {
    k = Math.max(0, Math.min(total, Math.round(k)));
    settle();
    // Dim what came before the new parts: while building (the step just placed), or always on a manual page.
    const building = k < total || newFrom != null;
    const items = [];
    for (const m of meshes) {
      const { parts } = m.userData;
      const done = countDone(parts, stepOf, k);
      const before = countDone(parts, stepOf, newFrom ?? k - 1);     // done before the new parts
      m.count = done;
      if (m.instanceColor) {
        const dim = newFrom != null ? BEFORE_PAGE : EARLIER;
        for (let i = 0; i < done; i++) m.setColorAt(i, building && i < before ? dim : CURRENT);
        m.instanceColor.needsUpdate = true;
      }
      if (done > before) items.push({ mesh: m, from: before, to: done });
    }
    if (animate && k === shown + 1 && items.length) drop = { start: performance.now(), items };
    shown = k;
  }

  // Called every frame by the stage: moves the dropping parts down from DROP_HEIGHT to rest, easing out.
  function tick(now) {
    if (!drop) return;
    const t = Math.min(1, (now - drop.start) / DROP_MS);
    if (t >= 1) { settle(); return; }
    const lift = DROP_HEIGHT * (1 - t) ** 3;
    for (const { mesh, from, to } of drop.items) {
      const a = mesh.instanceMatrix.array, rest = mesh.userData.rest;
      for (let i = from; i < to; i++) a[i * 16 + 13] = rest[i * 16 + 13] + lift;    // element 13 = y translation
      mesh.instanceMatrix.needsUpdate = true;
    }
  }

  return { object: root, box: partsBox(model.parts), total, setStep, tick, get step() { return shown; } };
}
