// BrickSpec v1 expander (docs/milestone3/structured/SPEC.md).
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
  while (changed && Q.length > 3) {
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
const SPEC_FIELDS = ["tiers", "roof", "twist_deg", "taper_top", "courtyard_inset_m", "towers", "colours", "bands_every_m"];
const TIER_FIELDS = ["top_m", "inset_m", "scale"];
const ROOF_FIELDS = ["type", "height_m", "scale"];
const ROOF_TYPES = ["flat", "pyramid", "hip", "dome", "spire", "cone"];
const TOWER_FIELDS = ["u", "v", "r_m", "height_m", "roof", "roof_height_m"];
const TOWER_ROOFS = ["spire", "dome", "cone", "flat"];
const SUGGEST = { colors: "colours", color: "colours", tier: "tiers", levels: "tiers", twist: "twist_deg", taper: "taper_top",
  courtyard: "courtyard_inset_m", bands: "bands_every_m", top: "top_m", height: "height_m", inset: "inset_m", radius: "r_m", r: "r_m" };
const MAX_TIERS = 12, MAX_TOWERS = 8, MAX_POINTS = 256;

const isNum = v => typeof v === "number" && Number.isFinite(v);
const isObj = v => v !== null && typeof v === "object" && !Array.isArray(v);
function unknownFields(obj, allowed, where, errors) {
  for (const k of Object.keys(obj)) if (!allowed.includes(k))
    errors.push(`${where}: unknown field "${k}"${SUGGEST[k] && allowed.includes(SUGGEST[k]) ? ` (did you mean "${SUGGEST[k]}"?)` : ""}; allowed: ${allowed.join(", ")}`);
}
function numField(obj, k, where, errors, { min, max, minExcl, required } = {}) {
  if (!(k in obj)) { if (required) errors.push(`${where}.${k} is required`); return undefined; }
  const v = obj[k];
  if (!isNum(v)) { errors.push(`${where}.${k} must be a number, got ${JSON.stringify(v)}`); return undefined; }
  if (minExcl !== undefined && !(v > minExcl)) errors.push(`${where}.${k} must be > ${minExcl}, got ${v}`);
  if (min !== undefined && v < min) errors.push(`${where}.${k} must be >= ${min}, got ${v}`);
  if (max !== undefined && v > max) errors.push(`${where}.${k} must be <= ${max}, got ${v}`);
  return v;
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
  const out = { tiers: [], roof: { type: "flat", height_m: 0, scale: 1 }, twist_deg: 0, taper_top: 0, courtyard_inset_m: 0, towers: [], colours: {}, bands_every_m: 0 };

  if (!("tiers" in s)) errors.push("spec.tiers is required (a list of {top_m, inset_m | scale}, from the ground up)");
  else if (!Array.isArray(s.tiers) || s.tiers.length === 0) errors.push("spec.tiers must be a non-empty list");
  else if (s.tiers.length > MAX_TIERS) errors.push(`spec.tiers has ${s.tiers.length} tiers; at most ${MAX_TIERS}`);
  else {
    let prev = 0;
    s.tiers.forEach((t, i) => {
      const w = `tiers[${i}]`;
      if (!isObj(t)) { errors.push(`${w} must be an object {top_m, inset_m | scale}`); return; }
      unknownFields(t, TIER_FIELDS, w, errors);
      const top = numField(t, "top_m", w, errors, { minExcl: 0, required: true });
      const inset = numField(t, "inset_m", w, errors, { min: 0 });
      const scale = numField(t, "scale", w, errors, { minExcl: 0, max: 1 });
      if ("inset_m" in t && "scale" in t) errors.push(`${w}: give inset_m or scale, not both`);
      if (top !== undefined) {
        if (i > 0 && !(top > prev)) errors.push(`${w}.top_m must be greater than tiers[${i - 1}].top_m (${top} <= ${prev}); top_m is strictly increasing`);
        prev = Math.max(prev, top);
      }
      out.tiers.push({ top_m: top, inset_m: inset !== undefined ? inset : undefined, scale: scale !== undefined ? scale : undefined });
    });
  }

  if ("roof" in s) {
    const r = s.roof;
    if (!isObj(r)) errors.push("spec.roof must be an object {type, height_m, scale}");
    else {
      unknownFields(r, ROOF_FIELDS, "roof", errors);
      if (!("type" in r)) errors.push(`roof.type is required: one of ${ROOF_TYPES.join(", ")}`);
      else if (!ROOF_TYPES.includes(r.type)) errors.push(`roof.type must be one of ${ROOF_TYPES.join(", ")}, got ${JSON.stringify(r.type)}`);
      const h = numField(r, "height_m", "roof", errors, { min: 0 });
      const sc = numField(r, "scale", "roof", errors, { minExcl: 0, max: 1 });
      out.roof = { type: ROOF_TYPES.includes(r.type) ? r.type : "flat", height_m: h, scale: sc };
    }
  }
  const tw = numField(s, "twist_deg", "spec", errors, { min: -360, max: 360 }); if (tw !== undefined) out.twist_deg = tw;
  const tp = numField(s, "taper_top", "spec", errors, { min: 0, max: 0.9 }); if (tp !== undefined) out.taper_top = tp;
  const ci = numField(s, "courtyard_inset_m", "spec", errors, { min: 0 }); if (ci !== undefined) out.courtyard_inset_m = ci;
  const be = numField(s, "bands_every_m", "spec", errors, { min: 0 }); if (be !== undefined) out.bands_every_m = be;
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
  const FB = bbox(F), C = centroid(F), fpMin = Math.min(FB.w, FB.d);

  // tiers: footprint shrunk by inset (polygon offset) or scale (about the footprint centroid)
  let bottom = 0;
  const tiers = spec.tiers.map((t, i) => {
    let poly = F, method = "full";
    if (t.inset_m !== undefined && t.inset_m > 0) {
      const Q = insetPolygon(F, t.inset_m);
      if (Q) { poly = Q; method = "inset"; }
      else {
        const s = Math.max(0.05, 1 - 2 * t.inset_m / fpMin);
        poly = scaleAbout(F, C, s); method = `inset collapsed -> scale ${s.toFixed(3)}`;
        warnings.push(`tiers[${i}]: inset ${t.inset_m} m collapses the footprint; used centroid scale ${s.toFixed(3)} instead`);
      }
    } else if (t.scale !== undefined && t.scale < 1) { poly = scaleAbout(F, C, t.scale); method = "scale"; }
    const tier = { y0: bottom, y1: t.top_m, poly, method, court: null };
    bottom = t.top_m;
    return tier;
  });
  const T = bottom;   // top of the tiers
  const last = tiers[tiers.length - 1];

  // courtyard: every tier keeps a ring of courtyard_inset_m inside its own outline
  if (spec.courtyard_inset_m > 0) {
    for (const [i, t] of tiers.entries()) {
      const Q = insetPolygon(t.poly, spec.courtyard_inset_m);
      if (Q && area(Q) > 0.01 * area(t.poly)) t.court = Q;
      else warnings.push(`tiers[${i}]: courtyard ring ${spec.courtyard_inset_m} m is wider than the tier; tier left solid`);
    }
  }

  // taper: the top tier shrinks linearly to (1 - taper_top) of its size at its top, about the centroid
  const taper = spec.taper_top;
  const taperScale = y => (taper > 0 && y >= last.y0) ? 1 - taper * Math.min(1, (y - last.y0) / Math.max(EPS, last.y1 - last.y0)) : 1;

  // roof on the last tier (after taper), its base scaled by roof.scale about the centroid
  const R = spec.roof;
  const rScale = R.scale !== undefined ? R.scale : (R.type === "spire" ? 0.1 : 1);
  const roofBase = scaleAbout(last.poly, C, (1 - taper) * rScale), rbMin = minDim(roofBase);
  const defaultRoofH = { flat: 0, pyramid: 0.4 * rbMin, hip: 0.35 * rbMin, dome: 0.5 * rbMin, spire: 0.15 * T, cone: rbMin };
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
  const roofCourt = (spec.courtyard_inset_m > 0 && ["flat", "pyramid", "hip"].includes(R.type)) ? last.court : null;

  // towers: round shafts at bbox-relative (u, v), with an optional roof
  const towers = spec.towers.map(t => {
    const rh = t.roof_height_m !== undefined ? t.roof_height_m : { flat: 0, dome: t.r_m, cone: 2 * t.r_m, spire: 4 * t.r_m }[t.roof];
    return { cx: FB.x0 + t.u * FB.w, cz: FB.z0 + t.v * FB.d, r: t.r_m, h: t.height_m, roof: t.roof, rh };
  });

  // site: the bounding box of the footprint and the towers, shifted so the minimum corner is (0, 0)
  let sx0 = 0, sz0 = 0, sx1 = FB.w, sz1 = FB.d;
  for (const t of towers) { sx0 = Math.min(sx0, t.cx - t.r); sz0 = Math.min(sz0, t.cz - t.r); sx1 = Math.max(sx1, t.cx + t.r); sz1 = Math.max(sz1, t.cz + t.r); }
  const shift = [-sx0, -sz0];
  const topAll = Math.max(T + RH, ...towers.map(t => t.h + t.rh));
  const site = { width: +(sx1 - sx0).toFixed(3), depth: +(sz1 - sz0).toFixed(3), height: +topAll.toFixed(3) };
  if (Math.abs(T + RH - H) > 0.25 * H) warnings.push(`tiers top (${T} m) + roof (${+RH.toFixed(1)} m) = ${+(T + RH).toFixed(1)} m, far from height_m ${H} m`);
  const twist = spec.twist_deg;
  const angleAt = y => twist * Math.min(1, Math.max(0, y) / T) * DEG;

  // The solid: (x, z, y) in site metres -> inside?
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
  function inMass(x, z, y) {   // footprint frame (towers excluded)
    if (y < 0) return false;
    let qx = x, qz = z;
    if (twist) { const a = -angleAt(y), dx = x - C[0], dz = z - C[1]; qx = C[0] + dx * Math.cos(a) - dz * Math.sin(a); qz = C[1] + dx * Math.sin(a) + dz * Math.cos(a); }
    if (y < T) {
      for (const t of tiers) {
        if (y < t.y0 || y >= t.y1) continue;
        let px = qx, pz = qz;
        if (t === last && taper > 0) { const s = taperScale(y); px = C[0] + (qx - C[0]) / s; pz = C[1] + (qz - C[1]) / s; }
        return inPoly(px, pz, t.poly) && !(t.court && inPoly(px, pz, t.court));
      }
      return false;
    }
    if (RH <= 0 || y >= T + RH) return false;
    const u = (y - T) / RH;
    const inScaled = s => s > EPS && inPoly(C[0] + (qx - C[0]) / s, C[1] + (qz - C[1]) / s, roofBase);
    const court = roofCourt ? inPoly(qx, qz, scaleAbout(roofCourt, C, (1 - taper))) : false;
    switch (R.type) {
      case "flat": return inPoly(qx, qz, roofBase) && !court;
      case "pyramid": case "spire": return inScaled(1 - u) && !court;
      case "dome": return inScaled(Math.sqrt(Math.max(0, 1 - u * u)));
      case "cone": { const r0 = 0.5 * rbMin * (1 - u); return (qx - C[0]) ** 2 + (qz - C[1]) ** 2 < r0 * r0; }
      case "hip": { const Q = hipLevels[Math.min(hipLevels.length - 1, Math.floor(u * hipLevels.length))]; return inPoly(qx, qz, Q) && !court; }
    }
    return false;
  }
  // Pointed roofs (pyramid, spire, cone) and tower spires/cones end in a one-stud mast up to their tip, so a thin
  // spire still reaches its height at coarse scales instead of vanishing between stud centres.
  const pointed = ["pyramid", "spire", "cone"].includes(R.type) && RH > 0;
  // half-open with a small tolerance: when the centre falls exactly between two stud centres, exactly one is taken
  const inCell = (dx, dz, half) => dx >= -half - 1e-7 && dx < half - 1e-7 && dz >= -half - 1e-7 && dz < half - 1e-7;
  const solidFor = mps => (x, z, y) => {
    const fx = x - shift[0], fz = z - shift[1];
    if (inMass(fx, fz, y) || inTowers(fx, fz, y)) return true;
    if (!(mps > 0)) return false;
    if (pointed && y >= T && y < T + RH && inCell(fx - C[0], fz - C[1], mps / 2)) return true;
    for (const t of towers) if ((t.roof === "spire" || t.roof === "cone") && y >= t.h && y < t.h + t.rh && inCell(fx - t.cx, fz - t.cz, mps / 2)) return true;
    return false;
  };
  // roof colour region: the roof above the tiers, and tower roofs
  const isRoof = (x, z, y) => {
    const fx = x - shift[0], fz = z - shift[1];
    if (y >= T && inMass(fx, fz, y)) return true;
    for (const t of towers) if (y >= t.h && (fx - t.cx) ** 2 + (fz - t.cz) ** 2 < t.r * t.r) return true;
    return false;
  };

  // colours
  const col = Object.assign({}, DEFAULT_COLOURS, spec.colours);
  const tierTops = tiers.map(t => t.y1);
  const bandEvery = spec.bands_every_m;
  const onBand = (h, step) => bandEvery > 0 && h > step && Math.floor(h / bandEvery) !== Math.floor((h + step) / bandEvery);
  const nearTierTop = (h, step) => tierTops.some(top => top < T + 1e-9 && h < top && h >= top - step && top !== T);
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

  const entry = {
    name: input.name, city: input.city || "", site, scheme, facade,
    rounded: spec.roof.type === "dome" || spec.roof.type === "cone" || towers.length > 0,
    build(gridInfo) { return solidFor(gridInfo && gridInfo.metersPerStud); },
    brickspec: spec,
  };
  const info = {
    site, shift, centroid: C.map(v => +v.toFixed(3)), tiers_top_m: T, roof_height_m: +RH.toFixed(3), height_m: H,
    footprint_local: F.map(p => [+p[0].toFixed(3), +p[1].toFixed(3)]),
    tiers: tiers.map(t => ({ y0: t.y0, y1: t.y1, method: t.method, area_m2: +area(t.poly).toFixed(1), court_area_m2: t.court ? +area(t.court).toFixed(1) : 0 })),
    towers: towers.map(t => ({ cx: +t.cx.toFixed(2), cz: +t.cz.toFixed(2), r: t.r, h: t.h, roof: t.roof, roof_h: t.rh })),
    spec,
  };
  return { entry, errors: [], warnings, info };
}

module.exports = { expand, validateSpec, validateInput, insetPolygon, maxInset, cleanPolygon, signedArea, area, centroid, bbox,
  inPoly, colourCode, COLOURS, ROOF_TYPES, SPEC_FIELDS, stripFences };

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
