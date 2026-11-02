// BrickSpec v2 expander (v1 specs expand unchanged) (docs/milestone3/structured/SPEC.md).
//
// The small model writes a short BrickSpec JSON (tiers, roof, twist, courtyard, towers, colours, bands); the REAL
// footprint polygon and height come from the buildings dataset. This module validates the spec strictly and turns
// {name, city?, height_m, footprint_m, spec} into a massing program entry (the same shape as a BUILDINGS entry in
// massing.js: name, city, site, scheme, facade, build), which the usual compiler then voxelises, tiles and validates.
//
//   const S = require("./spec.js");
//   const { entry, errors, warnings, info } = S.expand(input);   // errors: [] when the spec is valid
//   node js/spec.js FILE.json        # validate + print the expansion summary (no compile)
//
// Units are metres; x east, z south (as footprint_m in buildings.jsonl). Geometry is deterministic.
"use strict";

const DEG = Math.PI / 180;
const EPS = 1e-9;

// ---------------------------------------------------------------- colours
// Colour names -> LDraw codes. The codes are the ones the massing compiler and the app already draw
// (src/api-service/api_service/static/colors.js, massing.js schemes/palettes). Names are matched after lower-casing
// and dropping spaces, '-', '_' (so "Light Gray", "light_grey", "lightbluishgray" all work).
const COLOURS = {
  black: 0, blue: 1, green: 2, red: 4, yellow: 14, white: 15, tan: 19, orange: 25, darktan: 28,
  transblack: 40, transclear: 47, reddishbrown: 70, lightgray: 71, darkgray: 72, mediumblue: 73,
  darkblue: 272, darkgreen: 288, pearlgold: 297, darkred: 320, sandgreen: 378,
};
const COLOUR_ALIASES = {
  lightgrey: "lightgray", lightbluishgray: "lightgray", lightbluishgrey: "lightgray", gray: "lightgray", grey: "lightgray",
  darkgrey: "darkgray", darkbluishgray: "darkgray", darkbluishgrey: "darkgray", brown: "reddishbrown",
  gold: "pearlgold", beige: "tan", glass: "transblack", smoke: "transblack", clear: "transclear", navy: "darkblue",
  maroon: "darkred", stone: "tan", sand: "tan", limestone: "tan", concrete: "lightgray", steel: "lightgray", silver: "lightgray",
};
const COLOUR_ROLES = ["wall", "trim", "roof", "base", "glass"];
const DEFAULT_COLOURS = { wall: 71, trim: 15, roof: 72, base: 72, glass: null };
const CODES = new Set(Object.values(COLOURS));

function colourCode(v) {
  if (typeof v === "number" && Number.isInteger(v) && CODES.has(v)) return v;
  if (typeof v !== "string") return undefined;
  let k = v.toLowerCase().replace(/[\s_\-]+/g, "");
  if (COLOUR_ALIASES[k]) k = COLOUR_ALIASES[k];
  return COLOURS[k];
}

// ---------------------------------------------------------------- polygon helpers
function inPoly(px, pz, poly) {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
  }
  return c;
}
function signedArea(P) {
  let a = 0;
  for (let i = 0; i < P.length; i++) { const [x0, z0] = P[i], [x1, z1] = P[(i + 1) % P.length]; a += x0 * z1 - x1 * z0; }
  return a / 2;
}
const area = P => Math.abs(signedArea(P));
function centroid(P) {
  let a = 0, cx = 0, cz = 0;
  for (let i = 0; i < P.length; i++) {
    const [x0, z0] = P[i], [x1, z1] = P[(i + 1) % P.length], k = x0 * z1 - x1 * z0;
    a += k; cx += (x0 + x1) * k; cz += (z0 + z1) * k;
  }
  if (Math.abs(a) < EPS) { const n = P.length; return [P.reduce((s, p) => s + p[0], 0) / n, P.reduce((s, p) => s + p[1], 0) / n]; }
  return [cx / (3 * a), cz / (3 * a)];
}
function bbox(P) {
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
  for (const [x, z] of P) { x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z); }
  return { x0, z0, x1, z1, w: x1 - x0, d: z1 - z0 };
}
const minDim = P => { const b = bbox(P); return Math.min(b.w, b.d); };
const scaleAbout = (P, c, s) => P.map(([x, z]) => [c[0] + (x - c[0]) * s, c[1] + (z - c[1]) * s]);

// Drop repeated points, the closing duplicate and collinear vertices; orient counter-clockwise (positive area).
function cleanPolygon(P) {
  let Q = [];
  for (const p of P) { const q = Q[Q.length - 1]; if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-6) Q.push([p[0], p[1]]); }
  while (Q.length > 1 && Math.hypot(Q[0][0] - Q[Q.length - 1][0], Q[0][1] - Q[Q.length - 1][1]) <= 1e-6) Q.pop();
  let changed = true;
  for (let guard = Q.length; changed && Q.length > 3 && guard > 0; guard--) {   // each pass drops a vertex: at most n passes
    changed = false;
    for (let i = 0; i < Q.length; i++) {
      const a = Q[(i - 1 + Q.length) % Q.length], b = Q[i], c = Q[(i + 1) % Q.length];
      const cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
      const scale = Math.hypot(b[0] - a[0], b[1] - a[1]) * Math.hypot(c[0] - b[0], c[1] - b[1]);
      if (Math.abs(cross) <= 1e-9 * Math.max(1, scale)) { Q.splice(i, 1); changed = true; break; }
    }
  }
  if (signedArea(Q) < 0) Q.reverse();
  return Q;
}

function segDist(px, pz, a, b) {
  const dx = b[0] - a[0], dz = b[1] - a[1], L = dx * dx + dz * dz;
  const t = L > 0 ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (pz - a[1]) * dz) / L)) : 0;
  return Math.hypot(px - a[0] - t * dx, pz - a[1] - t * dz);
}
function boundaryDist(px, pz, P) {
  let d = Infinity;
  for (let i = 0; i < P.length; i++) d = Math.min(d, segDist(px, pz, P[i], P[(i + 1) % P.length]));
  return d;
}
function segmentsCross(a, b, c, d) {
  const o = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  const d1 = o(c, d, a), d2 = o(c, d, b), d3 = o(a, b, c), d4 = o(a, b, d);
  return ((d1 > 1e-12 && d2 < -1e-12) || (d1 < -1e-12 && d2 > 1e-12)) && ((d3 > 1e-12 && d4 < -1e-12) || (d3 < -1e-12 && d4 > 1e-12));
}
function selfIntersects(P) {
  const n = P.length;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    if (j === i + 1 || (i === 0 && j === n - 1)) continue;   // adjacent edges share a vertex
    if (segmentsCross(P[i], P[(i + 1) % n], P[j], P[(j + 1) % n])) return true;
  }
  return false;
}

// Inward offset of a simple polygon by d metres (mitered corners). Each edge's line is moved inward by d and
// consecutive lines are intersected. When an edge shrinks to nothing (its new direction flips), it is removed and
// its neighbours are intersected directly, which is the edge event of a straight skeleton; the shortest-flipping
// edge goes first, one per pass. The result is checked (positive area, no self-intersection, every vertex inside
// the original and at least d from its boundary); null means the inset collapsed or could not be made cleanly.
function insetPolygon(P0, d) {
  const P = cleanPolygon(P0);
  if (P.length < 3) return null;
  if (!(d > 0)) return P;
  let lines = P.map((p, i) => {
    const q = P[(i + 1) % P.length], L = Math.hypot(q[0] - p[0], q[1] - p[1]);
    const dir = [(q[0] - p[0]) / L, (q[1] - p[1]) / L], nrm = [-dir[1], dir[0]];   // CCW: left normal points inward
    return { p: [p[0] + nrm[0] * d, p[1] + nrm[1] * d], dir };
  });
  const meet = (A, B) => {   // intersection of line A and line B
    const cr = A.dir[0] * B.dir[1] - A.dir[1] * B.dir[0];
    if (Math.abs(cr) < 1e-9) {
      if (A.dir[0] * B.dir[0] + A.dir[1] * B.dir[1] < 0) return null;   // antiparallel neighbours: the polygon pinched off
      return B.p.slice();
    }
    const t = ((B.p[0] - A.p[0]) * B.dir[1] - (B.p[1] - A.p[1]) * B.dir[0]) / cr;
    return [A.p[0] + A.dir[0] * t, A.p[1] + A.dir[1] * t];
  };
  let verts = null;
  for (let pass = 0; pass <= P.length; pass++) {
    const m = lines.length;
    if (m < 3) return null;
    verts = [];
    for (let i = 0; i < m; i++) { const v = meet(lines[(i - 1 + m) % m], lines[i]); if (!v) return null; verts.push(v); }
    let worst = -1, worstLen = 1e-9;
    for (let i = 0; i < m; i++) {
      const a = verts[i], b = verts[(i + 1) % m];
      const len = (b[0] - a[0]) * lines[i].dir[0] + (b[1] - a[1]) * lines[i].dir[1];
      if (len < worstLen) { worstLen = len; worst = i; }
    }
    if (worst < 0) break;
    lines.splice(worst, 1);
    verts = null;
  }
  if (!verts || verts.length < 3) return null;
  const Q = cleanPolygon(verts);
  if (Q.length < 3 || signedArea(Q) <= 1e-3 * area(P)) return null;
  if (selfIntersects(Q)) return null;
  for (const [x, z] of Q) if (!(inPoly(x, z, P) || boundaryDist(x, z, P) < 1e-6) || boundaryDist(x, z, P) < d * (1 - 1e-3) - 1e-6) return null;
  return Q;
}

// Largest inset before collapse (bisection), for hip roofs.
function maxInset(P) {
  let lo = 0, hi = minDim(P) / 2;
  for (let i = 0; i < 24; i++) { const mid = (lo + hi) / 2; const Q = insetPolygon(P, mid); if (Q && area(Q) > 0.002 * area(P)) lo = mid; else hi = mid; }
  return lo;
}

// ---------------------------------------------------------------- schema
// v1 fields, then the v2 additions (masses, bridges, lean, openings; shell / ogive roofs), then the v3 style fields
// (facade, setting, crown: read only by spec_studio.js; the massing expander ignores them). Every v1 spec is a v2 spec
// and expands identically; every v2 spec is a v3 spec.
const SPEC_FIELDS = ["tiers", "roof", "twist_deg", "taper_top", "courtyard_inset_m", "towers", "colours", "bands_every_m",
  "lean_deg", "lean_dir_deg", "openings", "masses", "bridges", "facade", "setting", "crown"];
const FACADE_FIELDS = ["windows", "bays_m", "material"];
const FACADE_WINDOWS = ["grid", "tall", "arched", "ribbon", "none"];
const FACADE_MATERIALS = ["brick", "stone", "glass", "concrete", "metal"];
const SETTINGS = ["plaza", "park", "street", "none"];
const CROWNS = ["none", "lantern", "clock", "finial", "crenellation"];
const TIER_FIELDS = ["top_m", "inset_m", "scale"];
const ROOF_FIELDS = ["type", "height_m", "scale", "count", "dir_deg"];
const ROOF_TYPES = ["flat", "pyramid", "hip", "dome", "spire", "cone", "shell", "ogive"];
const TOWER_FIELDS = ["u", "v", "r_m", "height_m", "roof", "roof_height_m"];
const TOWER_ROOFS = ["spire", "dome", "cone", "flat"];
const MASS_SHAPES = ["part", "rect", "circle", "poly"];
const MASS_FIELDS = [...MASS_SHAPES, "tiers", "roof", "twist_deg", "taper_top", "courtyard_inset_m", "lean_deg", "lean_dir_deg", "openings"];
const OPENING_FIELDS = ["face", "count", "width_m", "height_m", "kind"];
const FACES = ["n", "s", "e", "w", "ne", "nw", "se", "sw"];
const OPENING_KINDS = ["arch", "rect"];
const BRIDGE_FIELDS = ["from", "to", "at_m", "height_m", "width_m", "extend_m"];
const SUGGEST = { colors: "colours", color: "colours", tier: "tiers", levels: "tiers", twist: "twist_deg", taper: "taper_top",
  courtyard: "courtyard_inset_m", bands: "bands_every_m", style: "facade", windows: "facade", material: "facade", site: "setting", top: "top_m", height: "height_m", inset: "inset_m", radius: "r_m", r: "r_m",
  lean: "lean_deg", tilt: "lean_deg", lean_dir: "lean_dir_deg", arches: "openings", mass: "masses", towers_: "masses",
  bridge: "bridges", skybridge: "bridges", width: "width_m", shape: "type", n: "count", dir: "dir_deg" };
const MAX_TIERS = 12, MAX_TOWERS = 8, MAX_POINTS = 256, MAX_MASSES = 6, MAX_BRIDGES = 4, MAX_OPENINGS = 4, MAX_OPENING_COUNT = 12;

const isNum = v => typeof v === "number" && Number.isFinite(v);
const isObj = v => v !== null && typeof v === "object" && !Array.isArray(v);
function unknownFields(obj, allowed, where, errors) {
  for (const k of Object.keys(obj)) if (!allowed.includes(k))
    errors.push(`${where}: unknown field "${k}"${SUGGEST[k] && allowed.includes(SUGGEST[k]) ? ` (did you mean "${SUGGEST[k]}"?)` : ""}; allowed: ${allowed.join(", ")}`);
}
function numField(obj, k, where, errors, { min, max, minExcl, required, integer } = {}) {
  if (!(k in obj)) { if (required) errors.push(`${where}.${k} is required`); return undefined; }
  const v = obj[k];
  if (!isNum(v)) { errors.push(`${where}.${k} must be a number, got ${JSON.stringify(v)}`); return undefined; }
  if (integer && !Number.isInteger(v)) errors.push(`${where}.${k} must be an integer, got ${v}`);
  if (minExcl !== undefined && !(v > minExcl)) errors.push(`${where}.${k} must be > ${minExcl}, got ${v}`);
  if (min !== undefined && v < min) errors.push(`${where}.${k} must be >= ${min}, got ${v}`);
  if (max !== undefined && v > max) errors.push(`${where}.${k} must be <= ${max}, got ${v}`);
  return v;
}

// tiers, roof, twist, taper, courtyard, lean, openings: shared by the spec's main body and every mass.
function validateBody(s, where, errors, out, tiersRequired) {
  const p = where ? `${where}.` : "spec.";
  const w0 = where ? `${where}.` : "";
  if (!("tiers" in s)) { if (tiersRequired) errors.push(`${p}tiers is required (a list of {top_m, inset_m | scale}, from the ground up)`); }
  else if (!Array.isArray(s.tiers) || s.tiers.length === 0) errors.push(`${p}tiers must be a non-empty list`);
  else if (s.tiers.length > MAX_TIERS) errors.push(`${p}tiers has ${s.tiers.length} tiers; at most ${MAX_TIERS}`);
  else {
    let prev = 0;
    s.tiers.forEach((t, i) => {
      const w = `${w0}tiers[${i}]`;
      if (!isObj(t)) { errors.push(`${w} must be an object {top_m, inset_m | scale}`); return; }
      unknownFields(t, TIER_FIELDS, w, errors);
      const top = numField(t, "top_m", w, errors, { minExcl: 0, required: true });
      const inset = numField(t, "inset_m", w, errors, { min: 0 });
      const scale = numField(t, "scale", w, errors, { minExcl: 0, max: 1 });
      if ("inset_m" in t && "scale" in t) errors.push(`${w}: give inset_m or scale, not both`);
      if (top !== undefined) {
        if (i > 0 && !(top > prev)) errors.push(`${w}.top_m must be greater than ${w0}tiers[${i - 1}].top_m (${top} <= ${prev}); top_m is strictly increasing`);
        prev = Math.max(prev, top);
      }
      out.tiers.push({ top_m: top, inset_m: inset !== undefined ? inset : undefined, scale: scale !== undefined ? scale : undefined });
    });
  }
  if ("roof" in s) {
    const r = s.roof, wr = `${w0}roof`;
    if (!isObj(r)) errors.push(`${p}roof must be an object {type, height_m, scale}`);
    else {
      unknownFields(r, ROOF_FIELDS, wr, errors);
      if (!("type" in r)) errors.push(`${wr}.type is required: one of ${ROOF_TYPES.join(", ")}`);
      else if (!ROOF_TYPES.includes(r.type)) errors.push(`${wr}.type must be one of ${ROOF_TYPES.join(", ")}, got ${JSON.stringify(r.type)}`);
      const h = numField(r, "height_m", wr, errors, { min: 0 });
      const sc = numField(r, "scale", wr, errors, { minExcl: 0, max: 1 });
      const cnt = numField(r, "count", wr, errors, { min: 1, max: 6, integer: true });
      const dir = numField(r, "dir_deg", wr, errors, { min: -360, max: 360 });
      if ((cnt !== undefined || dir !== undefined) && r.type !== "shell") errors.push(`${wr}: count and dir_deg are only for type "shell"`);
      out.roof = { type: ROOF_TYPES.includes(r.type) ? r.type : "flat", height_m: h, scale: sc };
      if (r.type === "shell") { out.roof.count = cnt !== undefined ? cnt : 3; out.roof.dir_deg = dir !== undefined ? dir : 0; }
    }
  }
  const tw = numField(s, "twist_deg", p.slice(0, -1), errors, { min: -360, max: 360 }); if (tw !== undefined) out.twist_deg = tw;
  const tp = numField(s, "taper_top", p.slice(0, -1), errors, { min: 0, max: 0.9 }); if (tp !== undefined) out.taper_top = tp;
  const ci = numField(s, "courtyard_inset_m", p.slice(0, -1), errors, { min: 0 }); if (ci !== undefined) out.courtyard_inset_m = ci;
  const ld = numField(s, "lean_deg", p.slice(0, -1), errors, { min: 0, max: 30 }); if (ld !== undefined) out.lean_deg = ld;
  const lr = numField(s, "lean_dir_deg", p.slice(0, -1), errors, { min: -360, max: 360 }); if (lr !== undefined) out.lean_dir_deg = lr;
  if ("openings" in s) {
    if (!Array.isArray(s.openings)) errors.push(`${p}openings must be a list of {face, count, width_m, height_m, kind}`);
    else if (s.openings.length > MAX_OPENINGS) errors.push(`${p}openings has ${s.openings.length} entries; at most ${MAX_OPENINGS}`);
    else s.openings.forEach((o, i) => {
      const w = `${w0}openings[${i}]`;
      if (!isObj(o)) { errors.push(`${w} must be an object {face, count, width_m, height_m, kind}`); return; }
      unknownFields(o, OPENING_FIELDS, w, errors);
      if (!FACES.includes(o.face)) errors.push(`${w}.face must be one of ${FACES.join(", ")}, got ${JSON.stringify(o.face)}`);
      const n = numField(o, "count", w, errors, { min: 1, max: MAX_OPENING_COUNT, integer: true });
      const wd = numField(o, "width_m", w, errors, { minExcl: 0, required: true });
      const ht = numField(o, "height_m", w, errors, { minExcl: 0, required: true });
      const kind = o.kind === undefined ? "arch" : o.kind;
      if (!OPENING_KINDS.includes(kind)) errors.push(`${w}.kind must be one of ${OPENING_KINDS.join(", ")}, got ${JSON.stringify(o.kind)}`);
      out.openings.push({ face: o.face, count: n !== undefined ? n : 1, width_m: wd, height_m: ht, kind });
    });
  }
}

function bodyDefaults() {
  return { tiers: [], roof: { type: "flat", height_m: 0, scale: 1 }, twist_deg: 0, taper_top: 0, courtyard_inset_m: 0, lean_deg: 0, lean_dir_deg: 0, openings: [] };
}

// Validates and normalises a BrickSpec (an object, or the JSON text of one). Returns {spec, errors}; the
// normalised spec has every optional field filled with its default.
function validateSpec(raw) {
  const errors = [];
  let s = raw;
  if (typeof raw === "string") {
    const text = stripFences(raw);
    try { s = JSON.parse(text); } catch (e) { return { spec: null, errors: [`spec is not valid JSON: ${e.message}`] }; }
  }
  if (!isObj(s)) return { spec: null, errors: ["spec must be a JSON object"] };
  unknownFields(s, SPEC_FIELDS, "spec", errors);
  const out = Object.assign(bodyDefaults(), { towers: [], colours: {}, bands_every_m: 0, masses: [], bridges: [] });
  const hasMasses = Array.isArray(s.masses) && s.masses.length > 0;
  validateBody(s, "", errors, out, !hasMasses);
  const be = numField(s, "bands_every_m", "spec", errors, { min: 0 }); if (be !== undefined) out.bands_every_m = be;
  // v3 style fields (optional; null = let the studio converter choose)
  out.style = { facade: { windows: null, bays_m: null, material: null }, setting: null, crown: null };
  if ("facade" in s) {
    const f = s.facade;
    if (!isObj(f)) errors.push(`spec.facade must be an object {windows: ${FACADE_WINDOWS.join("|")}, bays_m, material: ${FACADE_MATERIALS.join("|")}}`);
    else {
      unknownFields(f, FACADE_FIELDS, "facade", errors);
      if ("windows" in f) { if (!FACADE_WINDOWS.includes(f.windows)) errors.push(`facade.windows must be one of ${FACADE_WINDOWS.join(", ")}, got ${JSON.stringify(f.windows)}`); else out.style.facade.windows = f.windows; }
      if ("material" in f) { if (!FACADE_MATERIALS.includes(f.material)) errors.push(`facade.material must be one of ${FACADE_MATERIALS.join(", ")}, got ${JSON.stringify(f.material)}`); else out.style.facade.material = f.material; }
      const bm = numField(f, "bays_m", "facade", errors, { min: 1, max: 60 }); if (bm !== undefined) out.style.facade.bays_m = bm;
    }
  }
  if ("setting" in s) { if (!SETTINGS.includes(s.setting)) errors.push(`spec.setting must be one of ${SETTINGS.join(", ")}, got ${JSON.stringify(s.setting)}`); else out.style.setting = s.setting; }
  if ("crown" in s) { if (!CROWNS.includes(s.crown)) errors.push(`spec.crown must be one of ${CROWNS.join(", ")}, got ${JSON.stringify(s.crown)}`); else out.style.crown = s.crown; }
  if (be !== undefined && be > 0 && be < 1) errors.push(`spec.bands_every_m must be 0 (none) or >= 1 m, got ${be}`);

  if ("towers" in s) {
    if (!Array.isArray(s.towers)) errors.push("spec.towers must be a list of {u, v, r_m, height_m, roof}");
    else if (s.towers.length > MAX_TOWERS) errors.push(`spec.towers has ${s.towers.length} towers; at most ${MAX_TOWERS}`);
    else s.towers.forEach((t, i) => {
      const w = `towers[${i}]`;
      if (!isObj(t)) { errors.push(`${w} must be an object {u, v, r_m, height_m, roof}`); return; }
      unknownFields(t, TOWER_FIELDS, w, errors);
      const u = numField(t, "u", w, errors, { min: 0, max: 1, required: true });
      const v = numField(t, "v", w, errors, { min: 0, max: 1, required: true });
      const r = numField(t, "r_m", w, errors, { minExcl: 0, required: true });
      const h = numField(t, "height_m", w, errors, { minExcl: 0, required: true });
      const rh = numField(t, "roof_height_m", w, errors, { min: 0 });
      const roof = t.roof === undefined ? "flat" : t.roof;
      if (!TOWER_ROOFS.includes(roof)) errors.push(`${w}.roof must be one of ${TOWER_ROOFS.join(", ")}, got ${JSON.stringify(t.roof)}`);
      out.towers.push({ u, v, r_m: r, height_m: h, roof, roof_height_m: rh });
    });
  }
  if ("masses" in s) {
    if (!Array.isArray(s.masses)) errors.push("spec.masses must be a list of {part | rect | circle | poly, tiers, roof, ...}");
    else if (s.masses.length > MAX_MASSES) errors.push(`spec.masses has ${s.masses.length} masses; at most ${MAX_MASSES}`);
    else s.masses.forEach((m, i) => {
      const w = `masses[${i}]`;
      if (!isObj(m)) { errors.push(`${w} must be an object {part | rect | circle | poly, tiers, roof}`); return; }
      unknownFields(m, MASS_FIELDS, w, errors);
      const o = bodyDefaults();
      const shapes = MASS_SHAPES.filter(k => k in m);
      if (shapes.length !== 1) errors.push(`${w} needs exactly one of ${MASS_SHAPES.join(", ")} (its sub-footprint), got ${shapes.length ? shapes.join(" + ") : "none"}`);
      const nums = (v, n) => Array.isArray(v) && v.length === n && v.every(isNum);
      if ("part" in m) {
        if (!nums(m.part, 2) || !(m.part[0] >= 0 && m.part[1] <= 1 && m.part[1] > m.part[0])) errors.push(`${w}.part must be [f0, f1] with 0 <= f0 < f1 <= 1 (a strip along the footprint's long axis), got ${JSON.stringify(m.part)}`);
        else o.part = m.part.slice();
      }
      if ("rect" in m) {
        if (!nums(m.rect, 4) || !(m.rect[0] < m.rect[2] && m.rect[1] < m.rect[3]) || m.rect.some(v => v < -1 || v > 2)) errors.push(`${w}.rect must be [u0, v0, u1, v1] (fractions of the footprint's bounding box, u0 < u1, v0 < v1, each in -1..2), got ${JSON.stringify(m.rect)}`);
        else o.rect = m.rect.slice();
      }
      if ("circle" in m) {
        if (!nums(m.circle, 3) || !(m.circle[2] > 0) || m.circle[0] < -1 || m.circle[0] > 2 || m.circle[1] < -1 || m.circle[1] > 2) errors.push(`${w}.circle must be [u, v, r_m] (centre as bbox fractions in -1..2, radius in metres > 0), got ${JSON.stringify(m.circle)}`);
        else o.circle = m.circle.slice();
      }
      if ("poly" in m) {
        if (!Array.isArray(m.poly) || m.poly.length < 3 || m.poly.length > 32 || !m.poly.every(p => nums(p, 2))) errors.push(`${w}.poly must be [[x, z], ...] (3..32 points, metres in the footprint's local frame)`);
        else { const q = cleanPolygon(m.poly); if (q.length < 3 || area(q) < 1 || selfIntersects(q)) errors.push(`${w}.poly must be a simple polygon with area >= 1 m2`); else o.poly = m.poly.map(p => p.slice()); }
      }
      validateBody(m, w, errors, o, true);
      out.masses.push(o);
    });
  }
  if ("bridges" in s) {
    const nm = Array.isArray(s.masses) ? s.masses.length : 0;
    if (!Array.isArray(s.bridges)) errors.push("spec.bridges must be a list of {from, to, at_m, height_m, width_m}");
    else if (s.bridges.length > MAX_BRIDGES) errors.push(`spec.bridges has ${s.bridges.length} bridges; at most ${MAX_BRIDGES}`);
    else s.bridges.forEach((b, i) => {
      const w = `bridges[${i}]`;
      if (!isObj(b)) { errors.push(`${w} must be an object {from, to, at_m, height_m, width_m}`); return; }
      unknownFields(b, BRIDGE_FIELDS, w, errors);
      const f = numField(b, "from", w, errors, { min: 0, integer: true, required: true });
      const t = numField(b, "to", w, errors, { min: 0, integer: true, required: true });
      for (const [k, v] of [["from", f], ["to", t]]) if (v !== undefined && v >= nm) errors.push(`${w}.${k} = ${v} but there ${nm === 1 ? "is 1 mass" : `are ${nm} masses`} (0-based index into spec.masses)`);
      if (f !== undefined && f === t) errors.push(`${w}: from and to must be different masses`);
      const at = numField(b, "at_m", w, errors, { min: 0, required: true });
      const h = numField(b, "height_m", w, errors, { minExcl: 0, required: true });
      const wd = numField(b, "width_m", w, errors, { minExcl: 0, required: true });
      const ex = numField(b, "extend_m", w, errors, { min: 0 });
      out.bridges.push({ from: f, to: t, at_m: at, height_m: h, width_m: wd, extend_m: ex !== undefined ? ex : 0 });
    });
  }
  if ("colours" in s) {
    if (!isObj(s.colours)) errors.push(`spec.colours must be an object {${COLOUR_ROLES.join(", ")}}`);
    else {
      unknownFields(s.colours, COLOUR_ROLES, "colours", errors);
      for (const role of COLOUR_ROLES) if (role in s.colours) {
        const c = colourCode(s.colours[role]);
        if (c === undefined) errors.push(`colours.${role}: unknown colour ${JSON.stringify(s.colours[role])}; known: ${Object.keys(COLOURS).join(", ")}`);
        else out.colours[role] = c;
      }
    }
  }
  return { spec: errors.length ? null : out, errors };
}

function stripFences(text) {
  const m = /```(?:json)?\s*\n([\s\S]*?)```/.exec(text);
  let t = (m ? m[1] : text).trim();
  if (!m) { const i = t.indexOf("{"), j = t.lastIndexOf("}"); if (i > 0 && j > i) t = t.slice(i, j + 1); }
  return t;
}

function validateInput(input) {
  const errors = [];
  if (!isObj(input)) return { errors: ["input must be a JSON object {name, height_m, footprint_m, spec}"] };
  if (typeof input.name !== "string" || !input.name.trim()) errors.push("input.name is required (a string)");
  if (!isNum(input.height_m) || input.height_m <= 0) errors.push(`input.height_m must be a positive number, got ${JSON.stringify(input.height_m)}`);
  const fp = input.footprint_m;
  let poly = null;
  if (!Array.isArray(fp) || fp.length < 3) errors.push("input.footprint_m must be a polygon [[x,z],...] with at least 3 points");
  else if (fp.length > MAX_POINTS) errors.push(`input.footprint_m has ${fp.length} points; at most ${MAX_POINTS}`);
  else if (!fp.every(p => Array.isArray(p) && p.length >= 2 && isNum(p[0]) && isNum(p[1]))) errors.push("input.footprint_m: every point must be [x, z] (numbers, metres)");
  else {
    poly = cleanPolygon(fp);
    if (poly.length < 3 || area(poly) < 1) { errors.push("input.footprint_m has (almost) zero area"); poly = null; }
    else if (selfIntersects(poly)) { errors.push("input.footprint_m is self-intersecting; give a simple polygon"); poly = null; }
  }
  if (!("spec" in input)) errors.push("input.spec is required (the BrickSpec object or its JSON text)");
  return { errors, poly };
}

// ---------------------------------------------------------------- expansion
// Principal (long) axis of a polygon: unit vector of the largest second moment of area, from a raster.
function principalAxis(P) {
  const b = bbox(P), n = 48, pts = [];
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    const x = b.x0 + (i + 0.5) * b.w / n, z = b.z0 + (j + 0.5) * b.d / n;
    if (inPoly(x, z, P)) pts.push([x, z]);
  }
  if (pts.length < 3) return b.w >= b.d ? [1, 0] : [0, 1];
  const mx = pts.reduce((s, p) => s + p[0], 0) / pts.length, mz = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  let sxx = 0, szz = 0, sxz = 0;
  for (const [x, z] of pts) { sxx += (x - mx) ** 2; szz += (z - mz) ** 2; sxz += (x - mx) * (z - mz); }
  const th = 0.5 * Math.atan2(2 * sxz, sxx - szz);
  let a = [Math.cos(th), Math.sin(th)];
  if (a[0] < -1e-9 || (Math.abs(a[0]) <= 1e-9 && a[1] < 0)) a = [-a[0], -a[1]];   // west -> east (or north -> south)
  return a;
}
// Sutherland-Hodgman clip of P by the half-plane {p : (p - o) . n >= 0}.
function clipHalf(P, o, n) {
  const out = [], f = p => (p[0] - o[0]) * n[0] + (p[1] - o[1]) * n[1];
  for (let i = 0; i < P.length; i++) {
    const a = P[i], b = P[(i + 1) % P.length], fa = f(a), fb = f(b);
    if (fa >= 0) out.push(a);
    if ((fa >= 0) !== (fb >= 0)) { const t = fa / (fa - fb); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
  }
  return out;
}
// A mass's sub-footprint in the footprint's local frame.
function massPolygon(m, F, FB) {
  if (m.poly) return cleanPolygon(m.poly);
  if (m.rect) { const [u0, v0, u1, v1] = m.rect, X = u => FB.x0 + u * FB.w, Z = v => FB.z0 + v * FB.d; return [[X(u0), Z(v0)], [X(u1), Z(v0)], [X(u1), Z(v1)], [X(u0), Z(v1)]]; }
  if (m.circle) { const [u, v, r] = m.circle, cx = FB.x0 + u * FB.w, cz = FB.z0 + v * FB.d; return Array.from({ length: 32 }, (_, k) => [cx + r * Math.cos(2 * Math.PI * k / 32), cz + r * Math.sin(2 * Math.PI * k / 32)]); }
  // part: the strip f0..f1 of the footprint along its long axis
  const a = principalAxis(F), proj = F.map(p => p[0] * a[0] + p[1] * a[1]);
  const lo = Math.min(...proj), hi = Math.max(...proj), L = hi - lo;
  const o0 = [a[0] * (lo + m.part[0] * L), a[1] * (lo + m.part[0] * L)], o1 = [a[0] * (lo + m.part[1] * L), a[1] * (lo + m.part[1] * L)];
  return cleanPolygon(clipHalf(clipHalf(F, o0, a), o1, [-a[0], -a[1]]));
}

// One body: a footprint polygon F (local metres) with tiers, roof, twist, taper, courtyard, lean and openings.
// Returns the solid (inside, roof region, mast) in F's frame, plus its extents. The v1 spec is one body on the
// whole footprint; every mass is another body.
function makeBody(F, s, warnings, label) {
  const FB = bbox(F), C = centroid(F), fpMin = Math.min(FB.w, FB.d), pre = label ? `${label}.` : "";
  let bottom = 0;
  const tiers = s.tiers.map((t, i) => {
    let poly = F, method = "full";
    if (t.inset_m !== undefined && t.inset_m > 0) {
      const Q = insetPolygon(F, t.inset_m);
      if (Q) { poly = Q; method = "inset"; }
      else {
        const sc = Math.max(0.05, 1 - 2 * t.inset_m / fpMin);
        poly = scaleAbout(F, C, sc); method = `inset collapsed -> scale ${sc.toFixed(3)}`;
        warnings.push(`${pre}tiers[${i}]: inset ${t.inset_m} m collapses the footprint; used centroid scale ${sc.toFixed(3)} instead`);
      }
    } else if (t.scale !== undefined && t.scale < 1) { poly = scaleAbout(F, C, t.scale); method = "scale"; }
    const tier = { y0: bottom, y1: t.top_m, poly, method, court: null };
    bottom = t.top_m;
    return tier;
  });
  const T = bottom, last = tiers[tiers.length - 1];
  if (s.courtyard_inset_m > 0) {
    for (const [i, t] of tiers.entries()) {
      const Q = insetPolygon(t.poly, s.courtyard_inset_m);
      if (Q && area(Q) > 0.01 * area(t.poly)) t.court = Q;
      else warnings.push(`${pre}tiers[${i}]: courtyard ring ${s.courtyard_inset_m} m is wider than the tier; tier left solid`);
    }
  }
  const taper = s.taper_top;
  const taperScale = y => (taper > 0 && y >= last.y0) ? 1 - taper * Math.min(1, (y - last.y0) / Math.max(EPS, last.y1 - last.y0)) : 1;
  const R = s.roof;
  const rScale = R.scale !== undefined ? R.scale : (R.type === "spire" ? 0.1 : 1);
  const roofBase = scaleAbout(last.poly, C, (1 - taper) * rScale), rbMin = minDim(roofBase);
  const defaultRoofH = { flat: 0, pyramid: 0.4 * rbMin, hip: 0.35 * rbMin, dome: 0.5 * rbMin, spire: 0.15 * T, cone: rbMin, shell: 0.6 * rbMin, ogive: 1.5 * rbMin };
  const RH = R.height_m !== undefined ? R.height_m : defaultRoofH[R.type];
  let hipLevels = null;
  if (R.type === "hip" && RH > 0) {
    const dmax = maxInset(roofBase), N = 24;
    hipLevels = [];
    for (let k = 0; k < N; k++) {
      const d = dmax * (k + 0.5) / N, Q = d > 0 ? insetPolygon(roofBase, d) : roofBase;
      hipLevels.push(Q || scaleAbout(roofBase, C, Math.max(0.02, 1 - (k + 0.5) / N)));
    }
  }
  // ogive: tangent-ogive profile (radius 1 at the base, 0 at the tip) with a small rounded cap; a squat ogive
  // (height < base radius) is a dome
  const ogiveScale = u => {
    const k = RH / Math.max(EPS, 0.5 * rbMin);
    let sc;
    if (k <= 1) sc = Math.sqrt(Math.max(0, 1 - u * u));
    else { const rho = (1 + k * k) / 2; sc = Math.sqrt(Math.max(0, rho * rho - (u * k) ** 2)) - (rho - 1); }
    return Math.max(sc, 0.3 * Math.sqrt(Math.max(0, 1 - u * u)) * (u > 0.85 ? 1 : 0));
  };
  // shell: `count` sail shells along the bearing dir_deg (the direction their tall mouths face), overlapping,
  // each a sail whose ridge falls from the tall mouth to the back, with a pointed-arch section; the first (front)
  // shell is the tallest.
  let shells = null;
  if (R.type === "shell" && RH > 0) {
    const b = R.dir_deg * DEG, ax = [Math.sin(b), -Math.cos(b)], lat = [-ax[1], ax[0]];
    const pa = roofBase.map(p => p[0] * ax[0] + p[1] * ax[1]), pl = roofBase.map(p => p[0] * lat[0] + p[1] * lat[1]);
    const a0 = Math.min(...pa), a1 = Math.max(...pa), l0 = Math.min(...pl), l1 = Math.max(...pl);
    const n = R.count, step = 0.75, L = (a1 - a0) / (1 + step * (n - 1));
    shells = { ax, lat, list: Array.from({ length: n }, (_, k) => ({ front: a1 - k * step * L, L, h: RH * Math.pow(0.8, k), half: 0.5 * (l1 - l0) * Math.pow(0.9, k), lc: 0.5 * (l0 + l1) })) };
  }
  const inShell = (x, z, y) => {
    const a = x * shells.ax[0] + z * shells.ax[1], l = x * shells.lat[0] + z * shells.lat[1];
    for (const sh of shells.list) {
      const t = (sh.front - a) / sh.L;
      if (t < 0 || t > 1) continue;
      const Hm = sh.h * (1 - t);   // ridge falls linearly from the mouth to the back
      if (y >= Hm) continue;
      const half = sh.half * Math.pow(1 - t * t, 0.3) * Math.pow(1 - y / Hm, 0.7);   // pointed-arch section
      if (Math.abs(l - sh.lc) < half) return true;
    }
    return false;
  };
  const roofCourt = (s.courtyard_inset_m > 0 && ["flat", "pyramid", "hip"].includes(R.type)) ? last.court : null;
  const twist = s.twist_deg;
  const angleAt = y => twist * Math.min(1, Math.max(0, y) / T) * DEG;
  // lean: the body is sheared so its top moves toward the compass bearing lean_dir_deg (0 north, 90 east)
  const lt = Math.tan((s.lean_deg || 0) * DEG), lb = (s.lean_dir_deg || 0) * DEG;
  const lean = lt > 0 ? [lt * Math.sin(lb), -lt * Math.cos(lb)] : null;
  // openings: passages cut right through the body (face n/s = north-south passages spread along x; e/w = along z;
  // ne/sw, nw/se = diagonal passages spread along the other diagonal), `count` evenly spaced with equal piers
  // between them and at both ends
  const R2 = Math.SQRT1_2, SPREAD = { n: [1, 0], s: [1, 0], e: [0, 1], w: [0, 1], ne: [R2, R2], sw: [R2, R2], nw: [R2, -R2], se: [R2, -R2] };
  const cuts = (s.openings || []).map((o, i) => {
    const q = SPREAD[o.face], pr = F.map(p => p[0] * q[0] + p[1] * q[1]), lo = Math.min(...pr), span = Math.max(...pr) - lo;
    let w = o.width_m;
    if (o.count * w > 0.95 * span) { w = 0.95 * span / o.count; warnings.push(`${pre}openings[${i}]: ${o.count} x ${o.width_m} m does not fit the ${+span.toFixed(1)} m face; width ${+w.toFixed(1)} m used`); }
    const pier = (span - o.count * w) / (o.count + 1);
    return { q, w, h: o.height_m, arch: o.kind === "arch", centres: Array.from({ length: o.count }, (_, k) => lo + pier * (k + 1) + w * (k + 0.5)) };
  });
  const inCut = (x, z, y) => {
    for (const c of cuts) {
      const q = x * c.q[0] + z * c.q[1];
      for (const m of c.centres) {
        const d = Math.abs(q - m), r = c.w / 2;
        if (d >= r) continue;
        if (!c.arch) { if (y < c.h) return true; continue; }
        const spring = Math.max(0, c.h - r);
        if (y < spring || (y - spring) ** 2 + d * d < r * r) return true;
      }
    }
    return false;
  };
  const top = T + RH;

  function inBody(x0, z0, y) {   // the body's own frame, before lean
    if (y < 0) return false;
    if (cuts.length && inCut(x0, z0, y)) return false;
    let qx = x0, qz = z0;
    if (twist) { const a = -angleAt(y), dx = x0 - C[0], dz = z0 - C[1]; qx = C[0] + dx * Math.cos(a) - dz * Math.sin(a); qz = C[1] + dx * Math.sin(a) + dz * Math.cos(a); }
    if (y < T) {
      for (const t of tiers) {
        if (y < t.y0 || y >= t.y1) continue;
        let px = qx, pz = qz;
        if (t === last && taper > 0) { const sc = taperScale(y); px = C[0] + (qx - C[0]) / sc; pz = C[1] + (qz - C[1]) / sc; }
        return inPoly(px, pz, t.poly) && !(t.court && inPoly(px, pz, t.court));
      }
      return false;
    }
    if (RH <= 0 || y >= T + RH) return false;
    const u = (y - T) / RH;
    const inScaled = sc => sc > EPS && inPoly(C[0] + (qx - C[0]) / sc, C[1] + (qz - C[1]) / sc, roofBase);
    const court = roofCourt ? inPoly(qx, qz, scaleAbout(roofCourt, C, (1 - taper))) : false;
    switch (R.type) {
      case "flat": return inPoly(qx, qz, roofBase) && !court;
      case "pyramid": case "spire": return inScaled(1 - u) && !court;
      case "dome": return inScaled(Math.sqrt(Math.max(0, 1 - u * u)));
      case "ogive": return inScaled(ogiveScale(u));
      case "shell": return inShell(qx, qz, y - T);
      case "cone": { const r0 = 0.5 * rbMin * (1 - u); return (qx - C[0]) ** 2 + (qz - C[1]) ** 2 < r0 * r0; }
      case "hip": { const Q = hipLevels[Math.min(hipLevels.length - 1, Math.floor(u * hipLevels.length))]; return inPoly(qx, qz, Q) && !court; }
    }
    return false;
  }
  const unlean = (x, z, y) => lean ? [x - lean[0] * y, z - lean[1] * y] : [x, z];
  const pointed = ["pyramid", "spire", "cone"].includes(R.type) && RH > 0;
  // extents in F's frame: the footprint bbox (v1), widened by the lean at the top
  const ext = { x0: FB.x0, z0: FB.z0, x1: FB.x1, z1: FB.z1 };
  if (lean) { const dx = lean[0] * top, dz = lean[1] * top; ext.x0 += Math.min(0, dx); ext.x1 += Math.max(0, dx); ext.z0 += Math.min(0, dz); ext.z1 += Math.max(0, dz); }
  return {
    F, C, T, RH, top, tiers, rbMin, pointed, ext, roofType: R.type,
    inside(x, z, y) { const [a, b] = unlean(x, z, y); return inBody(a, b, y); },
    isRoof(x, z, y) { if (y < T) return false; const [a, b] = unlean(x, z, y); return inBody(a, b, y); },
    inMast(x, z, y, half, inCell) { if (!pointed || y < T || y >= T + RH) return false; const [a, b] = unlean(x, z, y); return !inCut(a, b, y) && inCell(a - C[0], b - C[1], half); },
  };
}

// input: {name, city?, height_m, footprint_m: [[x,z],...], spec: {...} | "json text"}
// returns {entry, errors, warnings, info}; entry is null when errors is non-empty.
function expand(input) {
  const iv = validateInput(input);
  const sv = isObj(input) && "spec" in input ? validateSpec(input.spec) : { spec: null, errors: [] };
  const errors = [...iv.errors, ...sv.errors];
  if (errors.length) return { entry: null, errors, warnings: [], info: null };
  const spec = sv.spec, warnings = [];
  const H = input.height_m;

  // footprint to the local origin (min corner at 0,0)
  const b0 = bbox(iv.poly);
  const F = iv.poly.map(([x, z]) => [x - b0.x0, z - b0.z0]);
  const FB = bbox(F), C = centroid(F);

  // bodies: the main one on the whole footprint (when the spec has tiers), then one per mass
  const bodies = [];
  const main = spec.tiers.length ? makeBody(F, spec, warnings, "") : null;
  if (main) bodies.push(main);
  const masses = spec.masses.map((m, i) => {
    const P = massPolygon(m, F, FB);
    if (P.length < 3 || area(P) < 1 || selfIntersects(P)) { warnings.push(`masses[${i}]: empty sub-footprint, skipped`); return null; }
    const b = makeBody(P, m, warnings, `masses[${i}]`);
    bodies.push(b);
    return b;
  });
  // bridges: boxes between two masses' centroids, from at_m up by height_m, width_m wide, extend_m past both ends
  const bridges = spec.bridges.map(b => {
    const A = masses[b.from], B = masses[b.to];
    if (!A || !B) return null;
    let d = [B.C[0] - A.C[0], B.C[1] - A.C[1]];
    const L = Math.hypot(d[0], d[1]) || 1; d = [d[0] / L, d[1] / L];
    return { o: [A.C[0] - d[0] * b.extend_m, A.C[1] - d[1] * b.extend_m], d, n: [-d[1], d[0]], len: L + 2 * b.extend_m, half: b.width_m / 2, y0: b.at_m, y1: b.at_m + b.height_m };
  }).filter(Boolean);
  const inBridge = (x, z, y) => {
    for (const b of bridges) {
      if (y < b.y0 || y >= b.y1) continue;
      const px = x - b.o[0], pz = z - b.o[1], a = px * b.d[0] + pz * b.d[1], l = px * b.n[0] + pz * b.n[1];
      if (a >= 0 && a <= b.len && Math.abs(l) < b.half) return true;
    }
    return false;
  };
  const T = main ? main.T : Math.max(...bodies.map(b => b.T));
  const RH = main ? main.RH : 0;

  // towers: round shafts at bbox-relative (u, v), with an optional roof
  const towers = spec.towers.map(t => {
    const rh = t.roof_height_m !== undefined ? t.roof_height_m : { flat: 0, dome: t.r_m, cone: 2 * t.r_m, spire: 4 * t.r_m }[t.roof];
    return { cx: FB.x0 + t.u * FB.w, cz: FB.z0 + t.v * FB.d, r: t.r_m, h: t.height_m, roof: t.roof, rh };
  });

  // site: the bounding box of the footprint, the bodies (with lean), bridges and towers, min corner at (0, 0)
  let sx0 = 0, sz0 = 0, sx1 = FB.w, sz1 = FB.d;
  for (const b of bodies) { sx0 = Math.min(sx0, b.ext.x0); sz0 = Math.min(sz0, b.ext.z0); sx1 = Math.max(sx1, b.ext.x1); sz1 = Math.max(sz1, b.ext.z1); }
  for (const b of bridges) for (const s of [0, b.len]) for (const l of [-b.half, b.half]) {
    const x = b.o[0] + b.d[0] * s + b.n[0] * l, z = b.o[1] + b.d[1] * s + b.n[1] * l;
    sx0 = Math.min(sx0, x); sz0 = Math.min(sz0, z); sx1 = Math.max(sx1, x); sz1 = Math.max(sz1, z);
  }
  for (const t of towers) { sx0 = Math.min(sx0, t.cx - t.r); sz0 = Math.min(sz0, t.cz - t.r); sx1 = Math.max(sx1, t.cx + t.r); sz1 = Math.max(sz1, t.cz + t.r); }
  const shift = [-sx0, -sz0];
  const topBodies = Math.max(...bodies.map(b => b.top), ...bridges.map(b => b.y1));
  const topAll = Math.max(topBodies, ...towers.map(t => t.h + t.rh));
  const site = { width: +(sx1 - sx0).toFixed(3), depth: +(sz1 - sz0).toFixed(3), height: +topAll.toFixed(3) };
  if (main && !spec.masses.length) { if (Math.abs(T + RH - H) > 0.25 * H) warnings.push(`tiers top (${T} m) + roof (${+RH.toFixed(1)} m) = ${+(T + RH).toFixed(1)} m, far from height_m ${H} m`); }
  else if (Math.abs(topBodies - H) > 0.25 * H) warnings.push(`tallest mass / bridge top ${+topBodies.toFixed(1)} m is far from height_m ${H} m`);

  function inTowers(x, z, y) {
    for (const t of towers) {
      const dx = x - t.cx, dz = z - t.cz, r2 = dx * dx + dz * dz;
      if (y < t.h) { if (r2 < t.r * t.r) return true; continue; }
      if (t.rh <= 0 || y >= t.h + t.rh) continue;
      const u = (y - t.h) / t.rh;
      if (t.roof === "flat" && r2 < t.r * t.r) return true;
      if (t.roof === "dome" && r2 < t.r * t.r * (1 - u * u)) return true;
      if (t.roof === "cone" && r2 < (t.r * (1 - u)) ** 2) return true;
      if (t.roof === "spire" && r2 < (0.5 * t.r * (1 - u)) ** 2) return true;
    }
    return false;
  }
  const inBodies = (x, z, y) => { for (const b of bodies) if (b.inside(x, z, y)) return true; return false; };
  // Pointed roofs (pyramid, spire, cone) and tower spires/cones end in a one-stud mast up to their tip, so a thin
  // spire still reaches its height at coarse scales instead of vanishing between stud centres.
  // half-open with a small tolerance: when the centre falls exactly between two stud centres, exactly one is taken
  const inCell = (dx, dz, half) => dx >= -half - 1e-7 && dx < half - 1e-7 && dz >= -half - 1e-7 && dz < half - 1e-7;
  const solidFor = mps => (x, z, y) => {
    const fx = x - shift[0], fz = z - shift[1];
    if (inBodies(fx, fz, y) || inTowers(fx, fz, y) || (bridges.length && inBridge(fx, fz, y))) return true;
    if (!(mps > 0)) return false;
    for (const b of bodies) if (b.inMast(fx, fz, y, mps / 2, inCell)) return true;
    for (const t of towers) if ((t.roof === "spire" || t.roof === "cone") && y >= t.h && y < t.h + t.rh && inCell(fx - t.cx, fz - t.cz, mps / 2)) return true;
    return false;
  };
  // Ground support: openings can cut away every bit of the base (e.g. two diagonal arches on a star whose arms lie
  // on the diagonals), leaving the whole building floating. The compiler then drops every brick as unsupported, at
  // every scale, and its scale search used to grind on to the finest grid (an apparent hang). Reject that here.
  if (spec.openings.length || spec.masses.some(m => m.openings && m.openings.length)) {
    const step = Math.max(0.1, Math.min(site.width, site.depth) / 160), cellA = step * step;
    let ground = 0;
    for (let x = step / 2; x < site.width; x += step) for (let z = step / 2; z < site.depth; z += step) {
      if (solidFor(0)(x, z, 0.05)) ground += cellA;
    }
    if (ground < Math.max(1, 0.002 * area(F)))
      errors.push(`openings cut away the whole base (${+ground.toFixed(2)} m² left standing at ground level of a ${+area(F).toFixed(1)} m² footprint): ` +
        `the building has no legs to stand on; use narrower or fewer openings, or faces that leave piers on the footprint`);
  }
  if (errors.length) return { entry: null, errors, warnings, info: null };

  // roof colour region: each body's roof above its tiers, and tower roofs
  const isRoof = (x, z, y) => {
    const fx = x - shift[0], fz = z - shift[1];
    for (const b of bodies) if (b.isRoof(fx, fz, y)) return true;
    for (const t of towers) if (y >= t.h && (fx - t.cx) ** 2 + (fz - t.cz) ** 2 < t.r * t.r) return true;
    return false;
  };

  // colours
  const col = Object.assign({}, DEFAULT_COLOURS, spec.colours);
  const tierTops = [];
  for (const b of bodies) for (const t of b.tiers) if (t.y1 < b.T + 1e-9 && t.y1 !== b.T) tierTops.push(t.y1);
  const bandEvery = spec.bands_every_m;
  const onBand = (h, step) => bandEvery > 0 && h > step && Math.floor(h / bandEvery) !== Math.floor((h + step) / bandEvery);
  const nearTierTop = (h, step) => tierTops.some(top => h < top && h >= top - step);
  const scheme = {
    wall: col.wall, trim: col.trim, roof: col.roof, base: col.base, glass: col.glass, storeyM: 3.6, glassRatio: 0.5,
    // compiler versions >= 0.1: roof region in the roof colour, horizontal bands in the trim colour
    override(mx, mz, h, color, i) {
      if (i.isTop) return undefined;
      if (isRoof(mx, mz, h + 0.01)) return col.roof;
      if (i.side && (i.role === "wall" || i.role === "glass") && onBand(h, 1.2)) return col.trim;
      return undefined;
    },
  };
  // compiler version 0: one colour per brick from its course and position
  function facade(b, ctx) {
    if (b.layer === 0) return col.base;
    if (b.interior) return col.wall;
    const h = b.layer * ctx.metersPerBrick, [mx, mz] = ctx.toM(b.x, b.z);
    if (isRoof(mx, mz, h + 0.5 * ctx.metersPerBrick)) return col.roof;
    if (onBand(h, ctx.metersPerBrick) || nearTierTop(h + ctx.metersPerBrick, ctx.metersPerBrick)) return col.trim;
    if (col.glass !== null && b.layer % 3 === 1) return col.glass;
    return col.wall;
  }

  const roundRoofs = ["dome", "cone", "ogive", "shell"];
  const entry = {
    name: input.name, city: input.city || "", site, scheme, facade,
    rounded: bodies.some(b => roundRoofs.includes(b.roofType)) || towers.length > 0 || spec.masses.some(m => m.circle),
    build(gridInfo) { return solidFor(gridInfo && gridInfo.metersPerStud); },
    brickspec: spec,
  };
  const bodyInfo = b => ({ tiers: b.tiers.map(t => ({ y0: t.y0, y1: t.y1, method: t.method, area_m2: +area(t.poly).toFixed(1), court_area_m2: t.court ? +area(t.court).toFixed(1) : 0 })) });
  const info = {
    site, shift, centroid: C.map(v => +v.toFixed(3)), tiers_top_m: T, roof_height_m: +RH.toFixed(3), height_m: H,
    footprint_local: F.map(p => [+p[0].toFixed(3), +p[1].toFixed(3)]),
    tiers: main ? bodyInfo(main).tiers : [],
    towers: towers.map(t => ({ cx: +t.cx.toFixed(2), cz: +t.cz.toFixed(2), r: t.r, h: t.h, roof: t.roof, roof_h: t.rh })),
    spec,
  };
  if (spec.masses.length) info.masses = masses.map(b => b && { ...bodyInfo(b), top_m: +b.top.toFixed(2), footprint_local: b.F.map(p => [+p[0].toFixed(2), +p[1].toFixed(2)]) });
  return { entry, errors: [], warnings, info };
}

module.exports = { expand, validateSpec, validateInput, insetPolygon, maxInset, cleanPolygon, signedArea, area, centroid, bbox,
  inPoly, colourCode, COLOURS, ROOF_TYPES, SPEC_FIELDS, stripFences, principalAxis,
  FACADE_WINDOWS, FACADE_MATERIALS, SETTINGS, CROWNS };

if (require.main === module) {
  const fs = require("node:fs");
  const file = process.argv[2];
  if (!file) { console.error("usage: node js/spec.js FILE.json   (input {name, height_m, footprint_m, spec})"); process.exit(2); }
  let input;
  try { input = JSON.parse(fs.readFileSync(file, "utf8")); } catch (e) { console.error(`spec: cannot read ${file}: ${e.message}`); process.exit(1); }
  const r = expand(input);
  if (r.errors.length) { console.error("spec errors:\n  " + r.errors.join("\n  ")); process.exit(1); }
  console.log(JSON.stringify({ warnings: r.warnings, ...r.info }, null, 2));
}
