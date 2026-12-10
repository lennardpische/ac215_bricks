// The building manual, as plain data: which pages it has, what each page shows in 3D, the parts each step needs, and
// the bill of materials. A port of Brick Studio's manual (studio/src/manual.js) without the DOM and the renderer, so
// it is easy to test; components/Manual.jsx draws it.
//
// Pages, in order:
//   cover    the finished model, title, description, pieces / steps / sub-builds, size, colours
//   chapter  a divider whenever a new section of the build starts (only when the model has more than one section)
//   step     a numbered main-build step: the parts it places, the model so far with those parts highlighted
//   sub      a step of a sub-build (built on its own, then attached; e.g. a column made 12 times), numbered within it
//   attach   a main-build step that attaches the sub-builds made in the sub pages before it
//   bom      the parts list (bill of materials), 40 lots a page
//
// Works for both model shapes the app draws (src/viewer/steps.js): a studio model.json (steps with sub / attach / focus,
// groups with size / count, baseplates, stats) and a massing model converted by massing.js (layer steps, plain groups,
// some parts drawn as boxes with no catalogue entry).
import { Parts, PLATE, colourOf } from "./parts.js";
// The engine's compiler, for its bill of materials and Rebrickable export. It attaches `Compiler` to window /
// globalThis and needs `Parts` there first, which the import above guarantees.
import "@engine/compile.js";

export const Compiler = globalThis.Compiler;
export const BOM_PER_PAGE = 40;
// Above this footprint (studs) a step page frames the module being built rather than the whole model.
const FOCUS_MIN_EXTENT = 40;

const typeOf = t => Parts.TYPES[t];

// "2×4" for a brick 2x4 (from the type key, else the catalogue footprint); a box part's own size.
export function sizeLabel(t, box) {
  const m = /(\d+x\d+(?:x\d+)?)/.exec(t);
  if (m) return m[1].replaceAll("x", "×");
  const T = typeOf(t);
  if (T) return `${T.w}×${T.d}`;
  return box ? `${box[0]}×${box[2]}` : "";
}

export const partName = t => typeOf(t)?.name ?? t;
export const colourName = c => Parts.COLORS[colourOf(c).key]?.name ?? c;

// Parts placed by a list of part indices, as callout lots: [{type, colour, count, name, size}], most numerous first.
export function lotsOf(model, indices) {
  const lots = new Map();
  for (const i of indices) {
    const p = model.parts[i];
    const key = `${p.t}|${p.c}`;
    if (!lots.has(key)) lots.set(key, { type: p.t, colour: p.c, count: 0, name: partName(p.t), size: sizeLabel(p.t, p.box) });
    lots.get(key).count += 1;
  }
  return [...lots.values()].sort((a, b) => b.count - a.count || a.type.localeCompare(b.type) || a.colour.localeCompare(b.colour));
}

// Catalogue parts only (massing slopes and Technic bricks are drawn as boxes and have no catalogue entry).
const catalogueModel = model => ({ baseplates: model.baseplates ?? [], parts: model.parts.filter(p => typeOf(p.t)) });

// The bill of materials: the engine's (Compiler.bom: baseplates, parts, window glass, door leaves, ...), plus one row
// per box-drawn part kind. Rows: {t, name, id, c, n}, most numerous first.
export function billOfMaterials(model) {
  const rows = Compiler.bom(catalogueModel(model));
  const boxes = new Map();
  for (const p of model.parts) {
    if (typeOf(p.t)) continue;
    const key = `${p.t}|${p.c}`;
    if (!boxes.has(key)) boxes.set(key, { t: p.t, name: p.t, id: p.t, c: p.c, n: 0, box: p.box });
    boxes.get(key).n += 1;
  }
  return [...rows, ...boxes.values()].sort((a, b) => b.n - a.n);
}

// The parts list in Rebrickable's import format (Part,Color,Quantity), for ordering the bricks from a part supplier.
// `missing` counts the parts the CSV leaves out (box-drawn parts, colours with no Rebrickable id).
export function rebrickableCSV(model) {
  const shim = catalogueModel(model);
  const { skipped } = Compiler.rebrickableLots(shim);
  const missing = model.parts.length - shim.parts.length + skipped.reduce((n, r) => n + r.n, 0);
  return { csv: Compiler.toRebrickableCSV(shim), missing };
}

// Every part each step group places (for chapter pages and their piece counts).
function partsByGroup(model) {
  const out = new Map();
  for (const s of model.steps) {
    if (!out.has(s.group)) out.set(s.group, new Set());
    for (const i of s.parts) out.get(s.group).add(i);
  }
  return out;
}

const groupName = (model, g) => model.groups?.[g]?.name ?? `Section ${g}`;

// The cover's numbers. Size in cm: a stud is 0.8 cm, a plate 0.32 cm (the engine's stats.size when it has them).
export function coverStats(model, pages) {
  const b = extent(model, model.parts.map((_, i) => i));
  const size = model.stats?.size?.map(Number) ??
    (b ? [(b.max[0] - b.min[0]) * 0.8, (b.max[2] - b.min[2]) * 0.8, (b.max[1] - b.min[1]) / PLATE * 0.32] : [0, 0, 0]);
  const colours = model.colorList ?? [...new Set(model.parts.map(p => colourOf(p.c).key))];
  return {
    pieces: model.stats?.pieces ?? model.parts.length,
    steps: pages.filter(p => p.kind === "step" || p.kind === "attach" || p.kind === "sub").length,
    subBuilds: new Set(model.steps.filter(s => s.sub).map(s => s.group)).size,
    size: size.map(v => Math.round(v)),
    colours,
  };
}

// The manual for a model: {model, pages, sections, main, subSteps, bom}. Every page has a kind and a label.
export function buildManual(model) {
  const pages = [{ kind: "cover", label: "Cover" }];
  const main = model.steps.filter(s => !s.sub);           // main-build steps, attach steps included
  const subSteps = new Map();                             // group -> its sub-build steps, in order
  model.steps.forEach(s => {
    if (!s.sub) return;
    if (!subSteps.has(s.group)) subSteps.set(s.group, []);
    subSteps.get(s.group).push(s);
  });
  const byGroup = partsByGroup(model);
  const chapters = byGroup.size > 1;
  let mainN = 0;
  const started = new Set();
  model.steps.forEach(s => {
    // A chapter divider where a section starts (attach steps belong to the sub-build that had one). Only the first
    // time: the engine's build-order pass can return to a section for a part that must wait for another section
    // (a wall's coping after the roof plate below it), and those steps just carry on with their section's label.
    if (chapters && !started.has(s.group) && !s.attach) {
      started.add(s.group);
      const g = model.groups?.[s.group] ?? {};
      pages.push({ kind: "chapter", group: s.group, sub: Boolean(s.sub), count: g.count ?? 1,
                   pieces: byGroup.get(s.group).size, label: `${groupName(model, s.group)}${s.sub ? " (sub-build)" : ""}` });
    }
    if (s.sub) {
      const list = subSteps.get(s.group);
      const k = list.indexOf(s);
      pages.push({ kind: "sub", step: s, n: k + 1, k, count: model.groups?.[s.group]?.count ?? 1,
                   label: `${groupName(model, s.group)} · step ${k + 1}` });
    } else {
      mainN += 1;
      const mi = main.indexOf(s);
      pages.push(s.attach
        ? { kind: "attach", step: s, n: mainN, mi, count: s.count ?? model.groups?.[s.group]?.count ?? 1,
            label: `Step ${mainN} · add ${groupName(model, s.group)}` }
        : { kind: "step", step: s, n: mainN, mi, label: `Step ${mainN}` });
    }
  });
  const bom = billOfMaterials(model);
  for (let i = 0; i < bom.length; i += BOM_PER_PAGE) {
    pages.push({ kind: "bom", items: bom.slice(i, i + BOM_PER_PAGE), first: i === 0, label: i ? "Parts list (cont.)" : "Parts list" });
  }
  pages.forEach((p, i) => { p.index = i; });
  const manual = { model, pages, main, subSteps, bom, chapters };
  manual.sections = manualSections(manual);
  return manual;
}

// "Go to" targets: the cover, each chapter (or, without chapters, each run of steps with one label), the parts list.
export function manualSections({ model, pages }) {
  const hasChapters = pages.some(p => p.kind === "chapter");
  const out = [{ page: 0, label: "Cover" }];
  let last = null;
  pages.forEach((p, i) => {
    if (p.kind === "chapter") { out.push({ page: i, label: p.label }); return; }
    if (!hasChapters && (p.kind === "step" || p.kind === "sub" || p.kind === "attach")) {
      const key = p.kind === "sub" ? `sub:${p.step.group}` : `main:${p.step.label ?? ""}`;
      if (key !== last) {
        last = key;
        out.push({ page: i, label: p.kind === "sub" ? `${groupName(model, p.step.group)} (sub-build)` : (p.step.label ?? p.label) });
      }
    } else if (p.kind === "bom" && p.first) out.push({ page: i, label: "Parts list" });
  });
  return out;
}

// The section a page belongs to (index into manual.sections).
export function sectionOfPage(sections, page) {
  let k = 0;
  sections.forEach((s, q) => { if (s.page <= page) k = q; });
  return k;
}

// The lots a step page calls out ("parts for this step"): none on attach pages (the sub-builds are already made).
export function calloutOf(manual, page) {
  if (page.kind !== "step" && page.kind !== "sub") return [];
  return lotsOf(manual.model, page.step.parts);
}

// A part's extent in world units: [x, y, z] min and max (studs across, plates × PLATE up).
function partExtent(p) {
  const h = p.box ? p.box[1] : typeOf(p.t)?.h ?? 1;
  const x0 = p.x0 ?? p.x - (p.rw ?? 1) / 2, z0 = p.z0 ?? p.z - (p.rd ?? 1) / 2;
  return { min: [x0, p.y * PLATE, z0], max: [x0 + (p.rw ?? 1), (p.y + h) * PLATE, z0 + (p.rd ?? 1)] };
}

// The box around some parts, or null for none.
export function extent(model, indices) {
  let min = null, max = null;
  for (const i of indices) {
    const e = partExtent(model.parts[i]);
    if (!min) { min = [...e.min]; max = [...e.max]; continue; }
    for (let a = 0; a < 3; a++) { min[a] = Math.min(min[a], e.min[a]); max[a] = Math.max(max[a], e.max[a]); }
  }
  return min && { min, max };
}

// Part states in the 3D view of a page.
export const HIDDEN = 0, EARLIER = 1, NEW = 2;

// What a page shows in 3D: state[part] = HIDDEN | EARLIER (built in earlier steps, drawn dimmer) | NEW (this step's
// parts, or everything on the cover), and `frame`, the box the camera frames (null: the whole model). Parts list
// pages show nothing (view = null).
export function pageView(manual, index) {
  const { model, pages, main, subSteps } = manual;
  const page = pages[index];
  if (!page || page.kind === "bom") return null;
  const state = new Uint8Array(model.parts.length);
  if (page.kind === "cover") return { state: state.fill(NEW), frame: null };
  if (page.kind === "chapter") {
    state.fill(EARLIER);
    for (const s of model.steps) if (s.group === page.group) for (const i of s.parts) state[i] = NEW;
    return { state, frame: null };
  }
  if (page.kind === "sub") {
    // the sub-build alone, on its own: its steps so far, framed on the whole sub-build
    const list = subSteps.get(page.step.group);
    for (let q = 0; q <= page.k; q++) for (const i of list[q].parts) state[i] = q < page.k ? EARLIER : NEW;
    return { state, frame: extent(model, list.flatMap(s => s.parts)) };
  }
  // step / attach: the main build up to this step
  for (let q = 0; q <= page.mi; q++) for (const i of main[q].parts) state[i] = q < page.mi ? EARLIER : NEW;
  const frame = focusFrame(manual, page.step);
  if (frame) {
    // a zoomed page shows only what stands inside the framed area, so the rest of the model does not hide it
    model.parts.forEach((p, i) => {
      if (state[i] === EARLIER && (p.x < frame.min[0] || p.x > frame.max[0] || p.z < frame.min[2] || p.z > frame.max[2])) state[i] = HIDDEN;
    });
  }
  return { state, frame };
}

// A big model's step frames the module being built (the step's focus cluster) with a little context around it, so
// the parts are big enough to place. Small models, and steps without a focus, keep the whole-model view (null).
function focusFrame(manual, step) {
  if (!step.focus?.length) return null;
  if (!manual.full) manual.full = extent(manual.model, manual.model.parts.map((_, i) => i));
  const full = manual.full;
  if (!full || Math.max(full.max[0] - full.min[0], full.max[2] - full.min[2]) <= FOCUS_MIN_EXTENT) return null;
  const bb = extent(manual.model, step.focus);
  if (!bb) return null;
  const cx = (bb.min[0] + bb.max[0]) / 2, cz = (bb.min[2] + bb.max[2]) / 2;
  const half = Math.max(bb.max[0] - bb.min[0], bb.max[2] - bb.min[2], 10) / 2 + 3;
  return { min: [cx - half, Math.min(bb.min[1], 0), cz - half], max: [cx + half, bb.max[1], cz + half] };
}
