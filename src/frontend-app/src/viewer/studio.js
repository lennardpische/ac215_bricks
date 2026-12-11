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
// The step just placed drops in from 2.4 units (two bricks) above over a quarter second.
const DROP_HEIGHT = 2.4;
const DROP_MS = 250;

// One InstancedMesh per (part type, colour) group, plus window glass, added to `root`. `order` sorts each group's
// part indices (the build player wants them by step). Each mesh keeps its parts and their resting matrices.
function instancedMeshes(model, root, order = list => list) {
  const materials = new Map();
  const material = colour => {
    if (!materials.has(colour.key)) materials.set(colour.key, makeMaterial(colour));
    return materials.get(colour.key);
  };
  const glass = makeMaterial(colourOf("transclear"));
  const m4 = new THREE.Matrix4();
  const meshes = [];
  for (const g of groupParts(model.parts)) {
    const ordered = order(g.parts);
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
  return meshes;
}

// Builds the scene and returns a small controller for the step player:
//   { object, box, total, setStep(k), tick(now) }
// total = number of steps; setStep(k) shows the model after k steps (k = total: finished); tick() runs each frame.
export function buildStudio(model) {
  const root = new THREE.Group();
  const stepOf = stepOfParts(model);
  const total = model.steps.length;
  // Instances in step order: "placed after k steps" is then the first countDone(...) instances of each mesh.
  const meshes = instancedMeshes(model, root, list => orderByStep(list, stepOf));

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
  function setStep(k, { animate = true } = {}) {
    k = Math.max(0, Math.min(total, Math.round(k)));
    settle();
    const building = k < total;
    const items = [];
    for (const m of meshes) {
      const { parts } = m.userData;
      const done = countDone(parts, stepOf, k);
      const before = countDone(parts, stepOf, k - 1);     // done before the step just placed
      m.count = done;
      if (m.instanceColor) {
        for (let i = 0; i < done; i++) m.setColorAt(i, building && i < before ? EARLIER : CURRENT);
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

// The building manual's scene (components/Manual.jsx): every part, each shown, faded or hidden per page.
//   { object, box, apply(state, {animate}), tick(now) }
// state[part] = 0 hidden, 1 earlier (faded), 2 new (full colour); see manual.js. Earlier steps are faded toward a
// pale grey, as in a printed manual, rather than darkened as in the build player, so this step's parts stand out;
// with `animate` they also drop into place (tick() runs the drop each frame), which shows them even when their
// colour is close to the faded model's. Each part mesh's material is white and its instances carry the colour (full
// or faded), which a material's colour alone could not lighten.
const FADE_TO = new THREE.Color(0xd9dde3);
const FADE = 0.55;
export function buildManualScene(model) {
  const root = new THREE.Group();
  const meshes = instancedMeshes(model, root);
  const tints = meshes.map(m => {
    if (!m.instanceColor) return null;               // window glass: no per-part colour, always as it is
    const full = m.material.color.clone();
    m.material = m.material.clone();                  // its own, since the shared one is per colour
    m.material.color.set(0xffffff);
    return { full, faded: full.clone().lerp(FADE_TO, FADE) };
  });
  let drop = null;                                    // {start, items: [{mesh, ks: [instance, ...]}]}

  function settle() {
    if (!drop) return;
    for (const { mesh, ks } of drop.items) {
      const a = mesh.instanceMatrix.array, rest = mesh.userData.rest;
      for (const k of ks) a[k * 16 + 13] = rest[k * 16 + 13];
      mesh.instanceMatrix.needsUpdate = true;
    }
    drop = null;
  }

  function apply(state, { animate = false } = {}) {
    settle();
    const items = [];
    meshes.forEach((m, j) => {
      const { parts, rest } = m.userData;
      const a = m.instanceMatrix.array;
      const ks = [];
      parts.forEach((pi, k) => {
        const s = state[pi];
        // a hidden part gets an all-zero matrix: it collapses to a point and draws nothing
        if (s) a.set(rest.subarray(k * 16, k * 16 + 16), k * 16); else a.fill(0, k * 16, k * 16 + 16);
        if (tints[j] && s) m.setColorAt(k, s === 1 ? tints[j].faded : tints[j].full);
        if (s === 2) ks.push(k);
      });
      m.instanceMatrix.needsUpdate = true;
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
      if (ks.length) items.push({ mesh: m, ks });
    });
    if (animate && items.length) drop = { start: performance.now(), items };
  }

  function tick(now) {
    if (!drop) return;
    const t = Math.min(1, (now - drop.start) / DROP_MS);
    if (t >= 1) { settle(); return; }
    const lift = DROP_HEIGHT * (1 - t) ** 3;
    for (const { mesh, ks } of drop.items) {
      const a = mesh.instanceMatrix.array, rest = mesh.userData.rest;
      for (const k of ks) a[k * 16 + 13] = rest[k * 16 + 13] + lift;
      mesh.instanceMatrix.needsUpdate = true;
    }
  }

  apply(new Uint8Array(model.parts.length).fill(2));    // until a page says otherwise: everything, in full colour
  return { object: root, box: partsBox(model.parts), apply, tick };
}
