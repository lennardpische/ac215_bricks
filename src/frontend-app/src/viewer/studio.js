// Turns a studio model.json (compiler --engine studio) into three.js objects with the real part shapes.
//
// A landmark has thousands of parts but only a few dozen distinct (part type, colour) pairs, so each pair becomes
// one InstancedMesh: the GPU draws one shape many times, at each placement. Washington: 4,030 parts → 51 types.
//
// Each part in model.json: t (part type), c (colour), x/z (centre of its footprint, studs), y (bottom, plates),
// r (quarter turns about +y), rw/rd (its footprint after rotation). See src/viewer/parts.js for the conventions.
import * as THREE from "three";
import { Parts, PLATE, colourOf } from "./parts.js";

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
    if (!Parts.TYPES[p.t]) return;              // unknown type: nothing to draw (the compiler would have refused it)
    const colour = colourOf(p.c);
    const key = `${p.t}|${p.w ?? ""}x${p.d ?? ""}|${colour.key}`;
    if (!groups.has(key)) groups.set(key, { type: p.t, w: p.w, d: p.d, colour, parts: [] });
    groups.get(key).parts.push(i);
  });
  return [...groups.values()];
}

// The model's extent in world units: footprints in studs, heights in plates × 0.4.
export function partsBox(parts) {
  const box = new THREE.Box3();
  for (const p of parts) {
    const T = Parts.TYPES[p.t];
    if (!T) continue;
    box.expandByPoint(new THREE.Vector3(p.x0, p.y * PLATE, p.z0));
    box.expandByPoint(new THREE.Vector3(p.x0 + p.rw, (p.y + T.h) * PLATE, p.z0 + p.rd));
  }
  return box;
}

export function buildStudio(model) {
  const root = new THREE.Group();
  const materials = new Map();
  const material = colour => {
    if (!materials.has(colour.key)) materials.set(colour.key, makeMaterial(colour));
    return materials.get(colour.key);
  };
  const glass = makeMaterial(colourOf("transclear"));
  const m4 = new THREE.Matrix4();

  for (const g of groupParts(model.parts)) {
    const mesh = new THREE.InstancedMesh(Parts.geometry(g.type, g.w, g.d), material(g.colour), g.parts.length);
    // Window glass and door leaves are separate shapes in parts.js, always transparent.
    const insert = Parts.insertGeometry(g.type);
    const pane = insert ? new THREE.InstancedMesh(insert, glass, g.parts.length) : null;
    g.parts.forEach((pi, k) => {
      partMatrix(model.parts[pi], m4);
      mesh.setMatrixAt(k, m4);
      pane?.setMatrixAt(k, m4);
    });
    for (const m of [mesh, pane].filter(Boolean)) {
      m.userData = { sharedGeometry: true, parts: g.parts, type: g.type, colour: g.colour.key };
      m.computeBoundingSphere();
      root.add(m);
    }
  }
  return { object: root, box: partsBox(model.parts) };
}
