// Liveliness metrics for a compiled Brick Studio model, ported from studio/tools/test.js (--lively) on 2026-11-01.
// The body of lively() is copied unchanged; only the wrapping changed: Parts is passed in (it was window.Parts), and
// the function is exported with the targets and the formatter so run_studio.js, the generator and evaluation share it.
//
//   const { lively, fmt, TARGETS } = require("./lively.js");
//   const L = lively(model, Parts);   // null for imported piece lists
//
// Works on the in-memory model from Compiler.compile and on the same model read back from model.json.
"use strict";

// ---------- Liveliness metrics (see docs/set-study/SYNTHESIS.md §13) ----------
// occ     hero building footprint: cells whose structure stands >= 6 plates above the ground reference, as % of the base
// hero    bounding box of the largest building cluster, as % of the base
// col/6   facade colour changes per 6 studs (rays cast inward from all four sides of the hero box, every plate)
// dep/4   facade depth changes per 4 studs (same rays; depth = studs from the box side to the first solid cell)
// props   discrete props (trees, lamps, lanterns, figures, flags, posts, benches...) per 40 stud² of open ground
// plants  % of open-ground cells topped by a flower, grass, leaf plate or lily pad
// studs   % of open-ground top surfaces that show studs (cells topped by plants/props are ignored)
// figs    micro-figures
// (Pp is bound per call by lively(m, Parts) below.)
const PROP_KINDS = new Set(['lamp', 'lantern', 'figure', 'flag', 'post', 'pine', 'bush', 'clip', 'bar', 'dish']);
const PLANT_KINDS = new Set(['flower', 'flower2', 'leafplate', 'grass', 'lily', 'leaves']);
const VEG_KINDS = new Set([...PLANT_KINDS, 'foliage', 'pine', 'bush']);
const GRASS = new Set(['green', 'brightgreen', 'darkgreen', 'lime', 'olivegreen']);
let Pp = null;
function livelyImpl(m) {
  if (m.imported) return null;
  const OX = m.base ? 0 : m.bounds.minX, OZ = m.base ? 0 : m.bounds.minZ;
  const W = m.base ? m.base.w : m.bounds.maxX - OX, D = m.base ? m.base.d : m.bounds.maxZ - OZ, K = (x, y, z) => x + ',' + y + ',' + z;
  // B.backdrop (engine9): cells of backdrop rectangles are left out of every ratio (area, ring, building cells, open ground)
  const BD = m.backdrop || [], back = (x, z) => BD.some(([a, b, c, d]) => x >= a && x <= c && z >= b && z <= d);
  let AREA = W * D; if (BD.length) for (let x = OX; x < OX + W; x++) for (let z = OZ; z < OZ + D; z++) if (back(x, z)) AREA--;
  const grid = new Map(), colTop = new Map(), anyTop = new Map(), solidTop = new Map();
  let props = 0, figs = 0;
  for (const p of m.parts) {
    const T = Pp.TYPES[p.t], veg = VEG_KINDS.has(T.kind) || p.tag === 'veg' || p.tag === 'trunk0', prop = PROP_KINDS.has(T.kind) || T.kind === 'chain';
    if (T.kind === 'figure') figs++;
    const inBack = BD.length && back(p.x0, p.z0);      // props standing on a B.backdrop are not the site's
    if (PROP_KINDS.has(T.kind) && p.tag !== 'veg' && !inBack) props++;
    if (p.tag === 'trunk0' && !inBack) props++;         // one per feature or lollipop tree
    const h = Math.max(1, Math.ceil(T.h)), solid = !veg && !prop && p.tag !== 'ground';
    for (const c of Pp.placedCells(p)) {
      const xz = c.x + ',' + c.z, top = p.y + h;
      if (solid) { for (let k = 0; k < h; k++) grid.set(K(c.x, p.y + k, c.z), { c: p.c }); if (top > (colTop.get(xz) || 0)) { colTop.set(xz, top); solidTop.set(xz, { p, T }); } }
      const a = anyTop.get(xz);
      if (!a || top > a.top) anyTop.set(xz, { top, p, T, cell: c });
    }
  }
  // ground reference: median column top over the 2-stud border ring
  const ring = [];
  for (let x = OX; x < OX + W; x++) for (let z = OZ; z < OZ + D; z++) if ((x < OX + 2 || z < OZ + 2 || x >= OX + W - 2 || z >= OZ + D - 2) && !(BD.length && back(x, z))) {
    const a = anyTop.get(x + ',' + z); ring.push(a && a.T.kind !== 'flower' ? Math.min(a.top, colTop.get(x + ',' + z) || a.top) : 0);
  }
  ring.sort((a, b) => a - b);
  const gref = ring[Math.floor(ring.length / 2)] || 0;
  const bld = new Set();
  for (const [xz, t] of colTop) { const [x, z] = xz.split(',').map(Number); if (x >= OX && z >= OZ && x < OX + W && z < OZ + D && t >= gref + 6 && !(BD.length && back(x, z))) bld.add(xz); }
  // raised plazas (engine10): a 4-connected run of more than 100 cells whose solid top is one flat level 4 to 12 plates
  // above the ground reference, paved (a plain brick, plate or tile top that is not grass-green) and open to the sky
  // (only props, plants or figures above it) is a temple court, tank terrace or piazza: it counts as ground, not building.
  // Not when it is a building's podium: if the cells 6+ plates above it inside its bounding box outnumber half its own
  // cells, the building stands on it and it stays building. Metric only; B.hero still decides inside its box.
  const PLAZA_MIN = 100, pave = xz => {
    const t = colTop.get(xz), s = solidTop.get(xz); if (!s || t < gref + 4 || t > gref + 12 || s.T.kind !== 'block' || GRASS.has(s.p.c)) return false;
    const a = anyTop.get(xz); return !a || a.p === s.p || !(a.top > t && a.T.kind === 'block' && a.p.tag !== 'veg' && a.p.tag !== 'trunk0');
  };
  let plaza = 0, plazaN = 0; const pseen = new Set();
  for (const s of colTop.keys()) {
    if (pseen.has(s) || !pave(s)) continue;
    const t = colTop.get(s), comp = [s]; pseen.add(s);
    for (let i = 0; i < comp.length; i++) {
      const [x, z] = comp[i].split(',').map(Number);
      for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = (x + a) + ',' + (z + b); if (!pseen.has(k) && colTop.get(k) === t && pave(k)) { pseen.add(k); comp.push(k); } }
    }
    if (comp.length <= PLAZA_MIN) continue;
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9, st = 0;
    for (const k of comp) { const [x, z] = k.split(',').map(Number); x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z); }
    for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) if ((colTop.get(x + ',' + z) || 0) >= t + 6) st++;
    if (st > comp.length / 2) continue;
    plazaN++; for (const k of comp) if (bld.delete(k)) plaza++;
  }
  // largest 4-connected building cluster
  let best = null; const seen = new Set();
  for (const s of bld) {
    if (seen.has(s)) continue;
    const comp = [s]; seen.add(s);
    for (let i = 0; i < comp.length; i++) {
      const [x, z] = comp[i].split(',').map(Number);
      for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = (x + a) + ',' + (z + b); if (bld.has(k) && !seen.has(k)) { seen.add(k); comp.push(k); } }
    }
    if (!best || comp.length > best.length) best = comp;
  }
  // B.hero(x, z, w, d) marks the hero box: its ground is the lowest column top in the box and a 2-stud ring round it (the
  // pit floor or valley bottom), its building cells stand >= 6 plates above that, and the facade rays start at its sides
  let heroGref = null;
  if (m.hero) {
    const h = m.hero; heroGref = 1e9;
    for (let x = h.x - 2; x < h.x + h.w + 2; x++) for (let z = h.z - 2; z < h.z + h.d + 2; z++) heroGref = Math.min(heroGref, colTop.get(x + ',' + z) || 0);
    for (let x = h.x; x < h.x + h.w; x++) for (let z = h.z; z < h.z + h.d; z++) { const xz = x + ',' + z; if ((colTop.get(xz) || 0) >= heroGref + 6) bld.add(xz); else bld.delete(xz); }
    best = []; for (let x = h.x; x < h.x + h.w; x++) for (let z = h.z; z < h.z + h.d; z++) if (bld.has(x + ',' + z)) best.push(x + ',' + z);
    if (!best.length) best = null;
  }
  const out = { occ: 100 * bld.size / AREA, hero: 0, col6: 0, dep4: 0, props: 0, plants: 0, studs: 0, figs, marked: !!m.hero, plaza, plazaN };
  if (best) {
    let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
    for (const s of best) { const [x, z] = s.split(',').map(Number); x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z); }
    if (m.hero) { x0 = m.hero.x; z0 = m.hero.z; x1 = m.hero.x + m.hero.w - 1; z1 = m.hero.z + m.hero.d - 1; }
    out.hero = 100 * (x1 - x0 + 1) * (z1 - z0 + 1) / AREA;
    let maxY = 0; for (const s of best) maxY = Math.max(maxY, colTop.get(s));
    const y0 = heroGref !== null ? heroGref : gref;
    let cc = 0, dc = 0, pairs = 0;
    const scan = (len, depth, at) => {       // at(t, dd, y) → cell key
      for (let y = y0; y < maxY; y++) {
        let prev = null;
        for (let t = 0; t < len; t++) {
          let hit = null;
          for (let dd = 0; dd < depth; dd++) { const v = grid.get(at(t, dd, y)); if (v) { hit = { c: v.c, d: dd }; break; } }
          if (hit && prev) { pairs++; if (hit.c !== prev.c) cc++; if (hit.d !== prev.d) dc++; }
          prev = hit;
        }
      }
    };
    const w = x1 - x0 + 1, d = z1 - z0 + 1, dz = Math.ceil(d / 2), dx = Math.ceil(w / 2);
    scan(w, dz, (t, dd, y) => K(x0 + t, y, z1 - dd));       // south face
    scan(w, dz, (t, dd, y) => K(x0 + t, y, z0 + dd));       // north
    scan(d, dx, (t, dd, y) => K(x1 - dd, y, z0 + t));       // east
    scan(d, dx, (t, dd, y) => K(x0 + dd, y, z0 + t));       // west
    if (pairs) { out.col6 = cc / pairs * 6; out.dep4 = dc / pairs * 4; }
  }
  // open ground
  let ground = 0, plant = 0, studTop = 0, flatTop = 0;
  for (let x = OX; x < OX + W; x++) for (let z = OZ; z < OZ + D; z++) {
    const xz = x + ',' + z; if (bld.has(xz) || (BD.length && back(x, z))) continue;
    ground++;
    const a = anyTop.get(xz);
    if (!a) { studTop++; flatTop++; continue; }
    if (PLANT_KINDS.has(a.T.kind)) { plant++; continue; }
    if (VEG_KINDS.has(a.T.kind) || PROP_KINDS.has(a.T.kind) || a.p.tag === 'veg' || a.T.kind === 'chain') continue;
    flatTop++; if (a.cell.top) studTop++;
  }
  // untagged terrain (engine6): building cells (>= 6 plates up) topped by grass-green solid parts or by plants. Terrain
  // boxes that are not tagged {tag: 'ground'} count as the hero building, so the plants on them do not count as plants
  // and occ/hero read the hill as the building. Trees are not solid, so a tree canopy never counts here.
  let planted = 0, grassy = 0;
  for (const xz of bld) {
    const a = anyTop.get(xz); if (!a || a.p.tag === 'ground') continue;
    if (PLANT_KINDS.has(a.T.kind)) planted++;
    else if (GRASS.has(a.p.c) && a.cell.top && a.T.kind === 'block' && a.p.tag !== 'veg' && a.p.tag !== 'trunk0') grassy++;
  }
  out.planted = planted; out.grassy = grassy; out.raised = planted + grassy; out.raisedPct = 100 * (planted + grassy) / AREA;
  out.props = ground ? props / (ground / 40) : 0;
  out.plants = ground ? 100 * plant / ground : 0;
  out.studs = flatTop ? 100 * studTop / flatTop : 0;
  out.figs = figs;
  return out;
}
function lively(m, Parts) { Pp = Parts || globalThis.Parts; return livelyImpl(m); }

const fmt = L => L ? `occ ${L.occ.toFixed(0)}% hero ${L.hero.toFixed(0)}%${L.marked ? ' (B.hero)' : ''}  col/6 ${L.col6.toFixed(2)}  dep/4 ${L.dep4.toFixed(2)}  props/40 ${L.props.toFixed(2)}  plants ${L.plants.toFixed(0)}%  studs ${L.studs.toFixed(0)}%  figs ${L.figs}${L.plaza ? `  plaza ${L.plaza} cells (${L.plazaN})` : ''}` : 'n/a';

// Targets printed by test.js --lively (docs/set-study/SYNTHESIS.md). `occ` accepts the scene band through the landmark
// band (30-90%): the metric cannot tell a landmark from a scene. figs has no target here (scenes only).
const TARGETS = {
  occ: { min: 30, max: 90 },
  col6: { min: 1.0 },
  dep4: { min: 1.0 },
  props: { min: 1.0 },
  plants: { min: 10, max: 45 },
  studs: { min: 40, max: 70 },
};
const TARGET_TEXT = 'lively targets: landmark occ 55-90% (hero box 75-90%) or scene occ 30-50%; col/6 >= 1.0; dep/4 >= 1.0; props/40 >= 1; plants 10-45%; studs 40-70%; figs 1 per 100-150 stud² of pavement (scenes)';

module.exports = { lively, fmt, TARGETS, TARGET_TEXT };
