// BrickSpec (v1/v2/v3) -> a Brick Studio design program (src/compiler/studio/programs module format), so the student's
// JSON is built by the Brick Studio engine instead of the crude massing engine.
//
//   compiler pipeline --engine studio --spec-input esb.json --run-id R        (run_studio.js calls convert())
//   node src/compiler/js/spec_studio.js esb.json [--out program.js] [--pieces 2000,4000]
//
// How (docs/milestone3/studio-conv/README.md):
//  1. spec.js validates and expands the spec into its solid in metres (tiers, masses, bridges, towers, lean, twist,
//     openings, roofs): the same geometry the massing engine builds, so nothing the JSON says is lost.
//  2. A scale is chosen per building (metres per stud; 1 plate = 0.4 stud, true LEGO proportion) and searched with the
//     studio compiler so the model lands in the piece window (default 2,000-4,000 incl. the setting).
//  3. The solid is voxelised on the stud x plate grid and given a Brick Studio skin, cell by cell, after the gallery
//     programs (programs/esb.js stage(), petronas.js tower()): stone / brick / concrete piers every bay standing
//     proud of recessed glass strips with spandrels every storey and a dark core, ribbon glazing on curved and diagonal
//     faces, lit lobby and an entrance, cornice ledges at every setback and on the top, trim bands, masonry bricks and
//     weathering on stone and brick, roof regions in the roof colour.
//  4. Real roof builders where the shape allows (B.hip on rectangular hip / pyramid roofs), finials on domes and
//     spires, the v3 crown (lantern, clock, finial, crenellation).
//  5. A modest setting in the gallery style (skirted base, plaza / park / street, lamps, trees, flowers, figures, cars).
// The output is a self-contained studio program (no require): its design() replays a list of B.* calls, so it runs in
// the Brick Studio app as well as in the compiler.
"use strict";
const S = require("./spec.js");

const STUDIO_COLOURS = ["white", "lightgray", "darkgray", "black", "red", "darkred", "orange", "darkorange", "yellow",
  "brightlightyellow", "tan", "darktan", "nougat", "mediumnougat", "reddishbrown", "darkbrown", "green", "brightgreen",
  "darkgreen", "lime", "olivegreen", "sandgreen", "blue", "darkblue", "mediumblue", "azure", "mediumazure", "sandblue",
  "lavender", "darkpurple", "mediumlavender", "pink", "magenta", "coral", "pearlgold", "silver", "transclear",
  "transblack", "translightblue", "transblue", "transred", "transyellow", "transorange", "transgreen", "darkturquoise",
  "brightlightorange", "blossompink", "lightnougat", "warmcream", "warmtan"];
const CODE_NAME = Object.fromEntries(Object.entries(S.COLOURS).map(([k, v]) => [v, k]));
const ALIAS = { gold: "pearlgold", steel: "silver", glass: "transclear", grey: "lightgray", gray: "lightgray", concrete: "lightgray",
  stone: "warmtan", limestone: "warmtan", sand: "tan", beige: "tan", brown: "reddishbrown", navy: "darkblue", maroon: "darkred",
  lightgrey: "lightgray", darkgrey: "darkgray", lightbluishgray: "lightgray", darkbluishgray: "darkgray", smoke: "transblack", clear: "transclear" };
const norm = s => String(s).toLowerCase().replace(/[\s_-]+/g, "");

// a spec colour (raw name or LDraw code) -> a studio colour name
function studioColour(raw, fallback) {
  if (raw === undefined || raw === null) return fallback;
  if (typeof raw === "number") return CODE_NAME[raw] && STUDIO_COLOURS.includes(CODE_NAME[raw]) ? CODE_NAME[raw] : fallback;
  const n = norm(raw);
  if (STUDIO_COLOURS.includes(n)) return n;
  if (ALIAS[n]) return ALIAS[n];
  const c = S.colourCode(raw);
  return c !== undefined && CODE_NAME[c] ? CODE_NAME[c] : fallback;
}
const isTrans = c => c.startsWith("trans");
const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 1442695041) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967296; };
const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]];

// ---------------------------------------------------------------- style (v3 fields, else inferred)
function chooseStyle(spec, rawColours, H, opts) {
  const st = spec.style || { facade: {} };
  const f = st.facade || {};
  const wallRaw = studioColour(rawColours.wall, "lightgray");
  let material = f.material;
  if (!material) {
    if (isTrans(wallRaw) || ["mediumblue", "darkblue", "sandblue", "azure", "mediumazure", "blue", "darkturquoise", "sandgreen"].includes(wallRaw)) material = "glass";
    else if (["reddishbrown", "darkred", "red", "darkbrown", "nougat", "mediumnougat", "darkorange"].includes(wallRaw)) material = "brick";
    else if (["tan", "warmtan", "white", "darktan", "brightlightyellow", "warmcream", "lightnougat"].includes(wallRaw)) material = "stone";
    else if (wallRaw === "silver") material = "metal";
    else material = H >= 120 ? "metal" : "concrete";
  }
  let windows = f.windows;
  // solid stone monuments (low, or a slender shaft under ~25 m across: obelisks, columns) get no windows
  const slender = opts && opts.minDim !== undefined && opts.minDim < 25;
  if (!windows) windows = material === "glass" ? "ribbon" : (material === "stone" && (H < 80 || slender)) ? "none" : H >= 100 ? "tall" : "grid";
  const glassRaw = studioColour(rawColours.glass, null);
  const C = {
    wall: wallRaw, trim: studioColour(rawColours.trim, "white"), roof: studioColour(rawColours.roof, "darkgray"),
    base: studioColour(rawColours.base, "darkgray"),
  };
  // stone reads warmer in the gallery (warmtan: "plain tan reads pale cream")
  if (material === "stone" && C.wall === "tan") C.wall = "warmtan";
  if (C.trim === C.wall) C.trim = C.wall === "white" ? "lightgray" : "white";
  if (material === "glass") {
    C.glass = isTrans(C.wall) ? C.wall : (glassRaw || "transclear");
    C.pier = isTrans(C.wall) ? (C.trim === "white" ? "silver" : C.trim) : C.wall;
    C.spandrel = isTrans(C.wall) ? "silver" : C.wall;
    if (isTrans(C.wall)) C.wall = C.pier;
  } else {
    C.glass = glassRaw && glassRaw !== "transblack" ? glassRaw : "transclear";
    C.pier = C.wall;
    C.spandrel = material === "metal" ? "silver" : material === "brick" ? C.trim : material === "concrete" ? "lightgray" : C.wall === "warmtan" ? "tan" : C.trim;
  }
  if (material === "metal" && C.wall === "lightgray") C.pier = "lightgray";
  C.core = "black"; C.lit = "transyellow"; C.gold = "pearlgold";
  C.shade = { warmtan: "darktan", tan: "darktan", white: "lightgray", reddishbrown: "darkbrown", darkred: "reddishbrown", red: "darkred",
    lightgray: "white", darkgray: "black", darktan: "tan", nougat: "mediumnougat" }[C.wall] || null;
  const setting = st.setting || null, crown = st.crown || null;
  return { material, windows, bays_m: f.bays_m || null, C, setting, crown };
}

// ---------------------------------------------------------------- voxels
// Builds the op list for one scale. mps = metres per stud; one plate = 0.4 stud.
function buildOps(r, input, style, mps, opts) {
  const site = r.info.site, spec = r.info.spec;
  const mpp = 0.4 * mps;
  const solid = r.entry.build({ metersPerStud: mps });
  const roofAt = (x, z, y) => r.entry.scheme.override(x, z, y - 0.01, 0, { isTop: false, side: false }) !== undefined;
  const H = input.height_m;
  const C = style.C;
  // the grid is turned by theta (the footprint's own axes, see gridAngle) so its faces run along stud rows
  const th = opts.theta || 0, ct = Math.cos(th), st0 = Math.sin(th);
  const corners = [[0, 0], [site.width, 0], [0, site.depth], [site.width, site.depth]].map(([x, z]) => [x * ct + z * st0, -x * st0 + z * ct]);
  const u0 = Math.min(...corners.map(c => c[0])), v0 = Math.min(...corners.map(c => c[1]));
  const fw = Math.max(1, Math.ceil((Math.max(...corners.map(c => c[0])) - u0) / mps - 1e-6));
  const fd = Math.max(1, Math.ceil((Math.max(...corners.map(c => c[1])) - v0) / mps - 1e-6));
  const hp = Math.max(1, Math.ceil(site.height / mpp - 1e-6));
  const fid = (i, j, k) => (k * fd + j) * fw + i;
  const focc = new Uint8Array(fw * fd * hp), froof = new Uint8Array(fw * fd * hp);
  let i0 = fw, i1 = -1, j0 = fd, j1 = -1;
  for (let k = 0; k < hp; k++) {
    const y = (k + 0.5) * mpp;
    for (let j = 0; j < fd; j++) for (let i = 0; i < fw; i++) {
      const u = u0 + (i + 0.5) * mps, v = v0 + (j + 0.5) * mps, x = u * ct - v * st0, z = u * st0 + v * ct;
      if (solid(x, z, y)) {
        focc[fid(i, j, k)] = 1; if (roofAt(x, z, y)) froof[fid(i, j, k)] = 1;
        i0 = Math.min(i0, i); i1 = Math.max(i1, i); j0 = Math.min(j0, j); j1 = Math.max(j1, j);
      }
    }
  }
  if (i1 < 0) { i0 = 0; i1 = 0; j0 = 0; j1 = 0; }
  const bw = i1 - i0 + 1, bd = j1 - j0 + 1;

  // occupancy of the building, in its own (cropped) grid (i, j, k)
  const N = bw * bd * hp, occ = new Uint8Array(N), roof = new Uint8Array(N);
  const id = (i, j, k) => (k * bd + j) * bw + i;
  const inG = (i, j, k) => i >= 0 && j >= 0 && k >= 0 && i < bw && j < bd && k < hp;
  const O = (i, j, k) => inG(i, j, k) && occ[id(i, j, k)] === 1;
  const drop = opts.drop || new Set();
  for (let k = 0; k < hp; k++) for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
    const f = fid(i + i0, j + j0, k);
    if (focc[f] && !drop.has(`${i},${j},${k}`)) { occ[id(i, j, k)] = 1; roof[id(i, j, k)] = froof[f]; }
  }
  // keep only what is connected to the ground (6-neighbour flood fill from level 0)
  {
    const seen = new Uint8Array(N), stack = [];
    for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) if (occ[id(i, j, 0)]) { seen[id(i, j, 0)] = 1; stack.push(id(i, j, 0)); }
    while (stack.length) {
      const n = stack.pop(), k = Math.floor(n / (bw * bd)), j = Math.floor((n % (bw * bd)) / bw), i = n % bw;
      for (const [a, b, c] of [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) {
        if (!O(i + a, j + b, k + c)) continue;
        const m = id(i + a, j + b, k + c);
        if (!seen[m]) { seen[m] = 1; stack.push(m); }
      }
    }
    for (let n = 0; n < N; n++) if (occ[n] && !seen[n]) occ[n] = 0;
  }
  let topK = 0; for (let n = 0; n < N; n++) if (occ[n]) topK = Math.max(topK, Math.floor(n / (bw * bd)));

  // ---- setting geometry
  const setting = style.setting || (H >= 100 && Math.max(site.width, site.depth) < 200 ? "street" : (H < 60 || site.width * site.depth > 6000) ? "park" : "plaza");
  const M = setting === "none" ? 2 : Math.max(4, Math.min(9, Math.round(0.16 * Math.max(bw, bd)) + 3));
  const streetW = setting === "street" ? 6 : 0;
  let W = bw + 2 * M, D = bd + 2 * M + streetW;
  W += W % 2; D += D % 2;
  const ox = Math.floor((W - bw) / 2), oz = M;          // building offset on the base
  const G = 3;                                          // ground: 2 plates of base + 1 plate of paving / grass
  const sx = i => i + ox, sz = j => j + oz, sy = k => k + G;

  // ---- colours of every building voxel
  const P = [];  const pidx = c => { let n = P.indexOf(c); if (n < 0) { P.push(c); n = P.length - 1; } return n; };
  const col = new Int16Array(N).fill(-1);               // -1 empty
  const flags = new Uint8Array(N);                      // 1 masonry style
  const facadeAt = (i, j, k) => O(i, j, k) && !roof[id(i, j, k)] && DIRS.some(([a, b]) => !O(i + a, j + b, k));
  const normals = (i, j, k) => DIRS.filter(([a, b]) => !O(i + a, j + b, k));
  const bay = style.bays_m ? Math.max(3, Math.min(8, Math.round(style.bays_m / mps))) : 3;
  const STOREY = style.windows === "arched" ? 6 : 4;
  const GF = Math.min(8, Math.max(4, Math.round(5 / mpp)));     // lobby storey, plates
  const masonry = style.material === "brick" || style.material === "stone";
  const windows = style.windows;
  const lit = 0.05;
  // top-of-tier cells (a setback or the roof deck above) and their cornice level
  const topCell = (i, j, k) => O(i, j, k) && !O(i, j, k + 1) && !roof[id(i, j, k)];
  // a deck: a top cell of a real setback or roof (its inward neighbour is a top cell too), not a one-stud step of a
  // lean, taper or curve; decks get the trim head course and the cornice ledge
  const deckCell = (i, j, k) => {
    if (!topCell(i, j, k)) return false;
    const ns = normals(i, j, k);
    if (!ns.length) return true;
    return ns.every(([a, b]) => topCell(i - a, j - b, k));
  };
  const bandEvery = spec.bands_every_m > 0 ? Math.max(4, Math.round(spec.bands_every_m / mpp)) : 0;

  for (let k = 0; k < hp; k++) for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
    const n = id(i, j, k);
    if (!occ[n]) continue;
    if (roof[n]) { col[n] = pidx(C.roof); continue; }
    if (deckCell(i, j, k)) { col[n] = pidx(facadeAt(i, j, k) ? C.trim : C.roof); continue; }
    if (topCell(i, j, k) && !facadeAt(i, j, k)) { col[n] = pidx(C.roof); continue; }
    col[n] = pidx(C.core);
  }

  // facade skin, face cell by face cell (after esb.js stage(): runs along each face, piers at the ends and every bay)
  const cleared = [];
  for (let k = 0; k < hp; k++) for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
    const n = id(i, j, k);
    if (!occ[n] || roof[n] || deckCell(i, j, k)) continue;
    const ns = normals(i, j, k);
    if (!ns.length) continue;
    // storey position: plates above the floor of this run (k counts from the ground), and the height left below the next top
    let up = 0; while (O(i, j, k + up + 1) && up < 400) up++;
    const underDeck = deckCell(i, j, k + up);
    const lobby = k < GF;
    const sp = k % STOREY === 0;                        // spandrel / floor band plate
    const nearTop = up <= 1 && underDeck;               // the head course under a cornice
    const banded = bandEvery && k % bandEvery === bandEvery - 1;
    const setC = (a, b, c, colour, m) => { if (O(a, b, c)) { col[id(a, b, c)] = pidx(colour); if (m) flags[id(a, b, c)] = 1; } };
    let kind = "ribbon", runI = 0, runL = 1, nx = 0, nz = 0;
    if (ns.length === 1) {
      [nx, nz] = ns[0];
      const tx = Math.abs(nz), tz = Math.abs(nx);
      const same = (a, b) => { if (!facadeAt(a, b, k)) return false; const m = normals(a, b, k); return m.length === 1 && m[0][0] === nx && m[0][1] === nz; };
      let s = 0; while (same(i - tx * (s + 1), j - tz * (s + 1))) s++;
      let e = 0; while (same(i + tx * (e + 1), j + tz * (e + 1))) e++;
      runI = s; runL = s + e + 1;
      kind = runL >= 3 ? "run" : "ribbon";
    } else {
      // a real corner (one of its faces continues as a straight run) is a pier; a diagonal / curved step is glazing
      const corner = ns.some(([a, b]) => { const o = ns.find(q => q !== ns.find(z => z[0] === a && z[1] === b)); return o && facadeAt(i - o[0], j - o[1], k) && normals(i - o[0], j - o[1], k).length === 1; });
      kind = corner ? "corner" : "ribbon";
      [nx, nz] = ns[0];
    }
    let pier = kind === "corner";
    if (kind === "run") {
      const L = runL, nb = Math.max(1, Math.round((L - 1) / bay)), piers = new Set();
      for (let q = 0; q <= nb; q++) piers.add(Math.round(q * (L - 1) / nb));
      pier = piers.has(runI) || (piers.has(runI - 1) && piers.has(runI + 1));
    }
    const bi = i - nx, bj = j - nz;                     // the cell behind the face
    const deep = O(bi, bj, k) && !facadeAt(bi, bj, k) && !topCell(bi, bj, k);
    const wallC = masonry ? C.wall : C.pier;
    if (windows === "none" || (kind === "ribbon" && masonry && windows !== "ribbon")) {
      // plain masonry (and the stepped edges of masonry buildings): wall with a trim band every storey
      setC(i, j, k, nearTop || banded ? C.trim : (sp && !masonry ? C.spandrel : wallC), masonry);
      if (deep) setC(bi, bj, k, wallC, masonry);
      continue;
    }
    if (pier || nearTop || banded) {
      const c = nearTop || banded ? C.trim : (kind === "corner" || (kind === "run" && (runI === 0 || runI === runL - 1)) ? wallC : (masonry ? wallC : C.pier));
      setC(i, j, k, c, masonry && !nearTop && !banded);
      if (deep) setC(bi, bj, k, c, masonry && !nearTop && !banded);
      continue;
    }
    const bay3 = Math.floor(runI / bay) + 97 * (nx + 3 * nz + 5);
    const glass = lobby ? (k >= GF - 1 ? C.trim : C.lit) : (hash(bay3, Math.floor(k / STOREY), i * 7 + j) < lit ? C.lit : C.glass);
    if (windows === "ribbon" || kind === "ribbon" || !deep) {
      // flush glazing: spandrel band every storey, glass between, dark core behind (petronas.js)
      setC(i, j, k, lobby ? (k >= GF - 1 ? C.trim : glass) : sp ? C.spandrel : glass);
      if (deep) setC(bi, bj, k, C.core);
      continue;
    }
    // recessed windows: the face cell is cut back and the glass sits one stud in
    if (windows === "tall") {
      cleared.push(n);
      setC(bi, bj, k, lobby ? glass : sp ? C.spandrel : glass);
    } else if (windows === "grid") {
      const m = k % STOREY;
      if (lobby || m === 1 || m === 2) { cleared.push(n); setC(bi, bj, k, glass); }
      else { setC(i, j, k, m === 0 && style.material === "brick" ? C.trim : wallC, masonry && m !== 0); setC(bi, bj, k, wallC); }
    } else { // arched: tall narrow windows, a lighter keystone course over each, a sill under it
      const m = k % STOREY;
      if (lobby || (m >= 1 && m <= 4)) { cleared.push(n); setC(bi, bj, k, glass); }
      else { setC(i, j, k, m === 5 ? C.trim : wallC, masonry && m !== 5); setC(bi, bj, k, wallC); }
    }
  }
  for (const n of cleared) col[n] = -2;                 // cut back (empty)

  // entrance: the middle of the longest south-facing run on the ground floor, two studs deep, lit, gold lintel
  {
    let best = null;
    for (let j = bd - 1; j >= 0 && !best; j--) {
      let run = [];
      const flushRun = () => { if (run.length >= 5 && (!best || run.length > best.run.length)) best = { j, run: run.slice() }; run = []; };
      for (let i = 0; i < bw; i++) { if (O(i, j, 0) && !O(i, j + 1, 0) && O(i, j - 1, 0) && O(i, j - 2, 0)) run.push(i); else flushRun(); }
      flushRun();
    }
    if (best) {
      const w = best.run.length >= 9 ? 4 : 2, i0 = best.run[Math.floor((best.run.length - w) / 2)];
      const hgt = Math.min(GF - 1, 7);
      for (let i = i0; i < i0 + w; i++) for (let k = 0; k < hgt; k++) {
        col[id(i, best.j, k)] = -2;
        if (O(i, best.j - 1, k)) col[id(i, best.j - 1, k)] = pidx(k < hgt - 1 ? C.lit : C.gold);
      }
      for (let i = i0 - 1; i < i0 + w + 1; i++) if (O(i, best.j, hgt)) col[id(i, best.j, hgt)] = pidx(C.gold);
    }
  }

  // repair fills (from convert's repair loop): props under parts the packer left unconnected
  if (opts.fill) for (const [key, c] of opts.fill) { const [i, j, k] = key.split(",").map(Number); if (inG(i, j, k)) col[id(i, j, k)] = pidx(c); }

  // overhangs: a cell with nothing under it holds only if the packer can merge it into a part with a held
  // neighbour, so it takes that neighbour's colour (diagonal legs, lean, arch heads, window heads)
  // (chained up to 6 studs out from a held cell: a plate up to 1x8 can carry the span)
  for (let k = 1; k < hp; k++) {
    const held = new Uint8Array(bw * bd);
    let front = [];
    for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) if (col[id(i, j, k)] >= 0 && col[id(i, j, k - 1)] >= 0) { held[j * bw + i] = 1; front.push([i, j]); }
    for (let step = 0; step < 6 && front.length; step++) {
      const next = [];
      for (const [i, j] of front) for (const [a, b] of DIRS) {
        const x = i + a, z = j + b;
        if (!inG(x, z, k) || held[z * bw + x] || col[id(x, z, k)] < 0) continue;
        held[z * bw + x] = 1; col[id(x, z, k)] = col[id(i, j, k)]; flags[id(x, z, k)] = flags[id(i, j, k)]; next.push([x, z]);
      }
      front = next;
    }
  }

  // cornice ledges: one plate projecting one stud out at every top-of-tier face cell (setbacks and the roof edge)
  const extra = [];   // [i, j, k, colour] cells outside the solid
  for (let k = 1; k < hp; k++) for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
    if (!deckCell(i, j, k) || !facadeAt(i, j, k)) continue;
    for (const [a, b] of DIRS) {
      const x = i + a, z = j + b;
      if (O(x, z, k) || O(x, z, k + 1)) continue;
      if (inG(x, z, k) && O(x, z, k - 1)) continue;
      if (drop.has(`${x},${z},${k}`) || extra.some(e => e[0] === x && e[1] === z && e[2] === k)) continue;
      extra.push([x, z, k]);
    }
  }
  // ---- ops
  const ops = [];
  const sub = name => ops.push(["@sub", name]);
  // site
  sub("Base and setting");
  ops.push(["skirt", 0, 0, W, D, { colour: "darkgray", fill: false }]);
  ops.push(["box", 1, 1, W - 2, D - 2, 0, G - 1, "darkgray", { tag: "ground" }]);
  const fpCell = (x, z) => { const i = x - ox, j = z - oz; return O(i, j, 0); };
  const near = (x, z, r) => { for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) if (fpCell(x + a, z + b)) return true; return false; };
  // anything overhead (cantilevers, bridges) within the first ~18 plates
  const covered = (x, z) => { const i = x - ox, j = z - oz; for (let k = 0; k < hp; k++) if (O(i, j, k)) return true; return false; };
  const clearAround = (x, z, r) => { for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) if (x + a < 2 || z + b < 2 || x + a >= W - 2 || z + b >= D - 2 || covered(x + a, z + b)) return false; return true; };
  const streetZ0 = D - 1 - streetW, inStreet = (x, z) => streetW && z >= streetZ0 && z < D - 1;
  const groundC = setting === "park" ? "green" : "lightgray";
  if (setting === "park") {
    ops.push(["box", 1, 1, W - 2, D - 2, G - 1, 1, "green", { tag: "ground" }]);
    // a paved apron two studs round the building and a path to the south edge
    for (let z = 1; z < D - 1; z++) for (let x = 1; x < W - 1; x++) if (near(x, z, 2) && !fpCell(x, z)) ops.push(["path", x, z, 1, 1, G - 1, "tan"]);
  } else if (setting !== "none") {
    ops.push(["box", 1, 1, W - 2, D - 2, G - 1, 1, "lightgray", { tag: "ground" }]);
    for (let z = 1; z < D - 1; z++) for (let x = 1; x < W - 1; x++) {
      if (inStreet(x, z) || fpCell(x, z)) continue;
      if (x === 1 || z === 1 || x === W - 2 || z === D - 2 || (setting === "plaza" && (x + z) % 6 === 0 && !near(x, z, 1))) ops.push(["path", x, z, 1, 1, G - 1, setting === "plaza" && (x + z) % 6 === 0 ? "white" : "lightgray"]);
    }
    if (streetW) {
      ops.push(["box", 1, streetZ0, W - 2, streetW, G - 1, 1, "darkgray", { tag: "ground" }]);
      for (let x = 2; x < W - 3; x += 5) ops.push(["path", x, streetZ0 + Math.floor(streetW / 2), 2, 1, G - 1, "white"]);
      ops.push(["path", 1, streetZ0, W - 2, 1, G - 1, "lightgray"]);         // kerb
    }
  } else ops.push(["box", 1, 1, W - 2, D - 2, G - 1, 1, "darkgray", { tag: "ground" }]);

  // building voxels as runs: each column's runs of one colour, merged along x
  sub("Building");
  const runs = new Map();
  for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
    let k = 0;
    while (k < hp) {
      const c = col[id(i, j, k)];
      if (c < 0) { k++; continue; }
      const f = flags[id(i, j, k)];
      let h = 1; while (k + h < hp && col[id(i, j, k + h)] === c && flags[id(i, j, k + h)] === f) h++;
      const key = `${j},${k},${h},${c},${f}`;
      const last = runs.get(key);
      if (last && last[0] + last[2] === i) last[2]++; else { const r0 = [i, j, 1, k, h, c, f]; runs.set(key, r0); ops.push(["vox", r0]); }
      k += h;
    }
  }
  // the ledge ring (outside the solid; trim colour)
  for (const [x, z, k] of extra) ops.push(["vox", [x, z, 1, k, 1, pidx(C.trim), 0]]);

  // ---- roofs: real slope roofs where the roof base is a rectangle
  sub("Roof and crown");
  let hipLaid = false;
  const roofTypes = [spec.roof.type, ...spec.masses.map(m => m.roof.type)];
  if (roofTypes.some(t => t === "hip" || t === "pyramid")) {
    // roof components: connected roof cells at their lowest level
    const seen = new Set();
    for (let k = 0; k < hp; k++) for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
      const n = id(i, j, k);
      if (!roof[n] || !occ[n] || seen.has(n) || (k > 0 && roof[id(i, j, k - 1)] && occ[id(i, j, k - 1)])) continue;
      // flood the base layer
      const cells = [], st = [[i, j]]; seen.add(n);
      while (st.length) {
        const [a, b] = st.pop(); cells.push([a, b]);
        for (const [dx, dz] of DIRS) { const m = inG(a + dx, b + dz, k) ? id(a + dx, b + dz, k) : -1; if (m >= 0 && roof[m] && occ[m] && !seen.has(m)) { seen.add(m); st.push([a + dx, b + dz]); } }
      }
      const x0 = Math.min(...cells.map(c => c[0])), x1 = Math.max(...cells.map(c => c[0])), z0 = Math.min(...cells.map(c => c[1])), z1 = Math.max(...cells.map(c => c[1]));
      let w = x1 - x0 + 1, d = z1 - z0 + 1;
      if (cells.length !== w * d || w < 4 || d < 4) continue;
      // the voxel roof's height vs a 45-degree hip on this rectangle
      let hv = 0; while (k + hv < hp && O(Math.floor((x0 + x1) / 2), Math.floor((z0 + z1) / 2), k + hv)) hv++;
      const hipH = 1.5 * Math.min(w, d);
      if (hv < 0.45 * hipH || hv > 2.2 * hipH) continue;
      // drop the voxel roof over the rectangle, lay the hip (even sizes; an odd row stays a flat roof strip)
      for (let kk = k; kk < hp; kk++) for (let b = z0; b <= z1; b++) for (let a = x0; a <= x1; a++) { const m = id(a, b, kk); if (roof[m]) { col[m] = -3; } }
      const ww = w - (w % 2), dd = d - (d % 2);
      ops.push(["hip", sx(x0), sz(z0), ww, dd, sy(k), C.roof, { fill: C.roof }]);
      if (w % 2) ops.push(["box", sx(x0 + ww), sz(z0), 1, d, sy(k), 1, C.trim]);
      if (d % 2) ops.push(["box", sx(x0), sz(z0 + dd), ww, 1, sy(k), 1, C.trim]);
      hipLaid = true;
    }
    // remove the dropped voxels from the runs (they were emitted above): rebuild runs that contain them
    rebuildRuns();
  }
  function rebuildRuns() {
    const start = ops.findIndex(o => o[0] === "@sub" && o[1] === "Building"), end = ops.findIndex(o => o[0] === "@sub" && o[1] === "Roof and crown");
    const keep = ops.slice(end);
    ops.length = start + 1;
    const rr = new Map();
    for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) {
      let k = 0;
      while (k < hp) {
        const c = col[id(i, j, k)];
        if (c < 0) { k++; continue; }
        const f = flags[id(i, j, k)];
        let h = 1; while (k + h < hp && col[id(i, j, k + h)] === c && flags[id(i, j, k + h)] === f) h++;
        const key = `${j},${k},${h},${c},${f}`, last = rr.get(key);
        if (last && last[0] + last[2] === i) last[2]++; else { const r0 = [i, j, 1, k, h, c, f]; rr.set(key, r0); ops.push(["vox", r0]); }
        k += h;
      }
    }
    for (const [x, z, k] of extra) ops.push(["vox", [x, z, 1, k, 1, pidx(C.trim), 0]]);
    ops.push(...keep.filter(o => o[0] !== "vox" || false));
  }

  // highest point of the building (for finials and the crown)
  const colTop = (i, j) => { for (let k = hp - 1; k >= 0; k--) if (col[id(i, j, k)] >= 0) return k; return -1; };
  let peak = null;
  for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) { const t = colTop(i, j); if (t >= 0 && (!peak || t > peak.k)) peak = { i, j, k: t }; }
  const pointed = roofTypes.some(t => ["spire", "pyramid", "cone", "dome", "ogive"].includes(t)) || spec.towers.some(t => t.roof !== "flat");
  const crown = style.crown || (pointed ? "finial" : "none");
  if (peak && crown === "finial" && !hipLaid) ops.push(["part", "finial", sx(peak.i), sz(peak.j), sy(peak.k + 1), C.gold, 0]);
  // the top deck: the largest flat region at the top of the tiers
  const deck = () => {
    let best = null;
    for (let k = hp - 1; k >= 0 && !best; k--) {
      const cells = [];
      for (let j = 0; j < bd; j++) for (let i = 0; i < bw; i++) if (O(i, j, k) && !O(i, j, k + 1) && !roof[id(i, j, k)] && col[id(i, j, k)] >= 0) cells.push([i, j]);
      if (cells.length >= 9) best = { k, cells };
    }
    return best;
  };
  if (crown === "lantern" || crown === "clock" || crown === "crenellation") {
    const dk = deck();
    if (dk) {
      const xs = dk.cells.map(c => c[0]), zs = dk.cells.map(c => c[1]);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
      const cx = (x0 + x1 + 1) / 2, cz = (z0 + z1 + 1) / 2, y = sy(dk.k + 1);
      if (crown === "lantern") {
        const rr = Math.max(1, Math.min(4, Math.floor(Math.min(x1 - x0 + 1, z1 - z0 + 1) / 2) - 1));
        ops.push(["cylinder", sx(0) + cx, sz(0) + cz, rr + 0.5, y, 1, C.trim, {}]);
        ops.push(["cylinder", sx(0) + cx, sz(0) + cz, rr, y + 1, 6, C.lit, {}]);
        ops.push(["cylinder", sx(0) + cx, sz(0) + cz, rr + 0.5, y + 7, 1, C.trim, {}]);
        ops.push(["dome", sx(0) + cx, sz(0) + cz, rr, y + 8, C.roof, {}]);
      } else if (crown === "crenellation") {
        for (const [i, j] of dk.cells) if (DIRS.some(([a, b]) => !O(i + a, j + b, dk.k)) && (i + j) % 2 === 0) ops.push(["box", sx(i), sz(j), 1, 1, y, 3, C.wall]);
      } else {
        // clock: a clock face on each side of the top tier, set in its wall a few plates under the deck
        const kk = dk.k - 7;
        if (kk > 2) {
          const mx = Math.floor(cx) - 1, mz = Math.floor(cz) - 1;
          const faces = [[mx, z1, 0, "s"], [mx, z0, 2, "n"], [x1, mz, 1, "e"], [x0, mz, 3, "w"]];
          for (const [i, j, rot] of faces) {
            const cells = rot % 2 === 0 ? [[i, j], [i + 1, j]] : [[i, j], [i, j + 1]];
            const ok = cells.every(([a, b]) => { for (let q = 0; q < 6; q++) if (!O(a, b, kk + q)) return false; return O(a, b, kk - 1); });
            if (!ok) continue;
            for (const [a, b] of cells) for (let q = 0; q < 6; q++) col[id(a, b, kk + q)] = -2;
            ops.push(["part", "brick 1x2x2 clock", sx(cells[0][0]), sz(cells[0][1]), sy(kk), "white", rot]);
          }
          rebuildRuns();
        }
      }
    }
  }

  // (no B.weather: its ghost bricks recolour single cells, which split the overhang merges above and left parts
  // unconnected on diagonal legs and arch heads)

  // ---- street life
  sub("Trees, lamps and people");
  const props = [];
  if (setting !== "none") {
    // lamps on a ring two studs off the building, every ~7 studs
    for (let z = 2; z < D - 2; z++) for (let x = 2; x < W - 2; x++) {
      if (fpCell(x, z) || near(x, z, 1) || !near(x, z, 2) || covered(x, z) || inStreet(x, z)) continue;
      if ((x * 3 + z * 5) % 23 === 0) props.push(["part", "lamp", x, z, G, "black", 0]);
    }
    // trees in the free margin (sturdy lollipops; park: also light feature trees), not too close to the building
    const spots = [];
    const step = setting === "park" ? 5 : 7;
    for (let z = 3; z < D - 3; z += step) for (let x = 3; x < W - 3; x += step) {
      const jx = x + Math.floor(hash(x, z, 1) * 2), jz = z + Math.floor(hash(x, z, 2) * 2);
      if (inStreet(jx, jz) || inStreet(jx, jz + 2) || near(jx, jz, 3) || !clearAround(jx, jz, 2)) continue;
      if (jx >= ox - 2 && jx < ox + bw + 2 && jz >= oz - 2 && jz < oz + bd + 2) continue;    // not inside the building's box (between legs, in courts)
      spots.push([jx, jz]);
    }
    spots.forEach(([x, z], q) => {
      props.push(["lollipop", x, z, G, { tiers: setting === "park" && q % 3 === 0 ? 3 : 2, sturdy: true, colours: q % 2 ? ["green", "brightgreen"] : ["darkgreen", "green"], top: "lime", seed: q }]);
    });
    if (setting === "park" || setting === "plaza") {
      // a few flower beds in open corners
      for (const [x, z] of [[2, 2], [W - 6, 2], [2, D - 6 - streetW], [W - 6, D - 6 - streetW]]) {
        let free = true; for (let a = 0; a < 4; a++) for (let b = 0; b < 4; b++) if (near(x + a, z + b, 1) || covered(x + a, z + b) || spots.some(([sx2, sz2]) => Math.abs(sx2 - x - a) < 3 && Math.abs(sz2 - z - b) < 3)) free = false;
        if (free) props.push(["meadow", x, z, 4, 4, G, { base: setting === "park" ? null : "green", density: 0.6, colours: { red: 0.3, yellow: 0.3, white: 0.4 }, seed: x + z }]);
      }
    }
    if (streetW) {
      // two or three cars on the street
      const lanes = [streetZ0 + 1, streetZ0 + streetW - 3];
      const carColours = ["yellow", "red", "blue", "white"];
      for (let q = 0, x = 3; x < W - 6; x += 11, q++) props.push(["@car", x + (q % 2) * 3, lanes[q % 2], G, carColours[q % 4]]);
    }
    const area = W * D - bw * bd;
    props.push(["figures", 1, 1, W - 2, D - 2, G, { count: Math.max(4, Math.min(30, Math.round(area / 70))), seed: 7, sample: "valid" }]);
  }
  ops.push(...props);

  const view = hp * 0.4 > 1.4 * Math.max(W, D) ? [0.62, 0.2, 1.08, 0.45] : hp * 0.4 > 0.6 * Math.max(W, D) ? [0.62, 0.3, 1.0, 0.4] : [0.62, 0.42, 1.0, 0.3];
  let cells = 0; for (let n = 0; n < N; n++) if (col[n] >= 0) cells++;
  const solidAt = (i, j, k) => inG(i, j, k) && col[id(i, j, k)] >= 0;
  return { ops, palette: P, cells, solidAt, W, D, G, bw, bd, hp, mps, mpp, setting, crown, view, bay, ox, oz };
}

// The grid angle: the turn of the footprint's minimum-area bounding box (tried on every edge direction), so a
// footprint drawn at an angle on the map (Manhattan, Eiffel) is built square to the stud grid. 0 unless that saves
// more than 3% of the box area. The solid itself is unchanged (it is sampled on the turned grid).
function gridAngle(F) {
  const area = th => { const c = Math.cos(th), s = Math.sin(th); const u = F.map(([x, z]) => x * c + z * s), v = F.map(([x, z]) => -x * s + z * c);
    return (Math.max(...u) - Math.min(...u)) * (Math.max(...v) - Math.min(...v)); };
  let best = 0, bestA = area(0);
  for (let i = 0; i < F.length; i++) {
    const [a, b] = F[i], [c, d] = F[(i + 1) % F.length];
    if (Math.hypot(c - a, d - b) < 1e-6) continue;
    let th = Math.atan2(d - b, c - a) % (Math.PI / 2); if (th < 0) th += Math.PI / 2;
    const A = area(th);
    if (A < bestA - 1e-9) { bestA = A; best = th; }
  }
  if (bestA > 0.97 * area(0)) return 0;
  return best > Math.PI / 4 ? best - Math.PI / 2 : best;
}

// ---------------------------------------------------------------- program source
// The design() body replays the op list; "vox" ops are [i, j, w, k, h, colourIndex, masonry] in building cells.
function runtime(B, Math, D) {
  const P = D.palette, ox = D.ox, oz = D.oz, G = D.G;
  B.title(D.title); B.description(D.description); B.view(D.view); B.studs(true);
  const car = (x, z, y, c) => { B.part("plate 2x4", x, z, y, "black", 1); B.part("brick 2x4", x, z, y + 1, c, 1); B.part("brick 1x2", x, z + 1, y + 4, "transblack", 0); B.part("plate 2x2", x, z + 1, y + 7, c); };
  const run = ops => {
    for (const o of ops) {
      const f = o[0];
      if (f === "vox") { const [i, j, w, k, h, c, m] = o[1]; B.box(i + ox, j + oz, w, 1, k + G, h, P[c], m ? { style: "masonry" } : {}); }
      else if (f === "@car") car(o[1], o[2], o[3], o[4]);
      else B[f](...o.slice(1));
    }
  };
  let name = null, cur = [];
  const flush = () => { if (!cur.length && !name) return; const ops = cur; if (name) B.sub(name, () => run(ops)); else run(ops); cur = []; };
  for (const o of D.ops) { if (o[0] === "@sub") { flush(); name = o[1]; } else cur.push(o); }
  flush();
}

function programSource(key, title, description, built, header) {
  const data = { title, description, view: built.view, palette: built.palette, ox: built.ox, oz: built.oz, G: built.G, ops: built.ops };
  const ops = built.ops.map(o => JSON.stringify(o)).join(",\n");
  return `// Generated by src/compiler/js/spec_studio.js from a BrickSpec (do not edit: regenerate).\n${header.map(l => "// " + l).join("\n")}\n` +
    `module.exports = {\n  key: ${JSON.stringify(key)}, title: ${JSON.stringify(title)}, generator: "spec_studio",\n` +
    `  description: ${JSON.stringify(description)},\n` +
    `  design: function (B, Math) {\n    const D = ${JSON.stringify(Object.assign({}, data, { ops: undefined }))};\n    D.ops = [\n${ops}\n    ];\n` +
    `    (${runtime.toString()})(B, Math, D);\n  },\n};\n`;
}

// ---------------------------------------------------------------- convert
// input: {name, city?, height_m, footprint_m, spec}. opts: {key, pieces: [lo, hi], mps, compile: true}
// returns {errors, warnings, program: {key, title, design}, source, info}
function convert(input, opts = {}) {
  const r = S.expand(input);
  if (r.errors.length) return { errors: r.errors, warnings: r.warnings };
  const warnings = r.warnings.slice();
  const spec = r.info.spec;
  const raw = (S.stripFences && typeof input.spec === "string") ? JSON.parse(S.stripFences(input.spec)) : input.spec;
  const fb = S.bbox(r.info.footprint_local);
  const style = chooseStyle(spec, (raw && raw.colours) || {}, input.height_m, { minDim: Math.min(fb.w, fb.d) });
  const key = opts.key || String(input.name || "building").toLowerCase().replace(/[^a-z0-9]+/g, "-");
  const title = input.name || key;
  const [lo, hi] = opts.pieces || [2000, 4000];
  const site = r.info.site;
  const maxDim = Math.max(site.width, site.depth), minDim = Math.min(site.width, site.depth);
  // scale bounds: at most ~250 plates tall and ~64 studs across; start where the short side is ~16 studs
  const mpsMin = Math.max(site.height / (0.4 * 250), maxDim / 64, 0.25);
  let mps = opts.mps || Math.max(mpsMin, Math.min(minDim / 14, maxDim / 30, site.height / (0.4 * 170)));
  mps = Math.max(mps, mpsMin);
  const theta = opts.theta !== undefined ? opts.theta : gridAngle(r.info.footprint_local);
  const drop = new Set(), fill = new Map();
  const make = m => {
    const built = buildOps(r, input, style, m, Object.assign({}, opts, { theta, drop, fill }));
    const description = `${title}${input.city ? ", " + input.city : ""}: built from a BrickSpec (${spec.tiers.length} tiers${spec.masses.length ? ", " + spec.masses.length + " masses" : ""}, ${spec.roof.type} roof) by spec_studio.js at 1 stud = ${m.toFixed(2)} m, ${style.material} facade with ${style.windows} windows, ${built.setting} setting.`;
    const source = programSource(key, title, description, built, [
      `${title}: ${input.height_m} m, scale 1 stud = ${m.toFixed(2)} m, 1 plate = ${(0.4 * m).toFixed(2)} m, grid turned ${(theta * 180 / Math.PI).toFixed(1)} deg; base ${built.W} x ${built.D} studs.`,
      `style: material ${style.material}, windows ${style.windows}, bay ${built.bay} studs, setting ${built.setting}, crown ${built.crown}.`]);
    return { built, source, description };
  };
  let res = make(mps), pieces = null, stats = null, dropped = 0;
  if (opts.compile !== false) {
    const { Compiler, Parts } = require("../studio/engine/index.js");
    const program = src => { const mod = { exports: {} }; new Function("module", "exports", src)(mod, mod.exports); return mod.exports; };
    for (let it = 0; it < 4; it++) {
      const m = Compiler.compile(program(res.source).design);
      pieces = m.stats.pieces; stats = m.stats;
      if (opts.mps || (pieces >= lo && pieces <= hi)) break;
      const target = Math.sqrt(lo * hi);
      let next = mps * Math.pow(pieces / target, 0.5);
      next = Math.max(mpsMin, next);
      if (Math.abs(next - mps) / mps < 0.03) break;
      mps = next; res = make(mps);
    }
    // repair: parts the brick packer leaves unconnected (a ledge corner, a sliver over an arch, a diagonal leg's
    // overhang) are propped (the gap of up to 12 plates under them filled in their colour) or, with nothing under
    // them, dropped (at most 4% of the cells); the model is rebuilt up to 6 times and the round with the fewest
    // unconnected parts is kept (the packer is not monotone)
    // (a small change of scale changes the packing: when parts stay unconnected, two nearby scales are tried too)
    let best = null;
    const mps0 = mps;
    for (const f of [1, 0.96, 1.04]) {
    if (best && best.n === 0) break;
    if (f !== 1) { mps = mps0 * f; drop.clear(); fill.clear(); dropped = 0; res = make(mps); }
    for (let it = 0; it < 5; it++) {
      const m = Compiler.compile(program(res.source).design);
      const fl = m.stats.errors.filter(e => e.kind === "floating").flatMap(e => e.parts || []);
      if (!best || fl.length < best.n) best = { n: fl.length, res, pieces: m.stats.pieces, stats: m.stats, dropped, mps };
      if (!fl.length || it === 4) break;
      const b = res.built;
      let added = 0;
      for (const n of fl) {
        const p = m.parts[n], T = Parts.TYPES[p.t] || { h: 1 };
        for (let x = p.x0; x < p.x0 + p.rw; x++) for (let z = p.z0; z < p.z0 + p.rd; z++) {
          const i = x - b.ox, j = z - b.oz, k0 = p.y - b.G;
          let gap = 0; while (gap < 13 && k0 - gap - 1 >= 0 && !b.solidAt(i, j, k0 - gap - 1)) gap++;
          if (gap >= 1 && gap <= 12 && (k0 - gap - 1 < 0 || b.solidAt(i, j, k0 - gap - 1))) {
            for (let q = 1; q <= gap; q++) { const key2 = `${i},${j},${k0 - q}`; if (!fill.has(key2)) { fill.set(key2, p.c); added++; } }
            continue;
          }
          for (let y = p.y; y < p.y + (T.h || 1); y++) { const k2 = `${i},${j},${y - b.G}`; if (!drop.has(k2) && drop.size < 0.04 * b.cells) { drop.add(k2); added++; dropped++; } }
        }
      }
      if (!added) break;
      res = make(mps);
    }
    }
    res = best.res; pieces = best.pieces; stats = best.stats; dropped = best.dropped; mps = best.mps;
    if (pieces < lo || pieces > hi) warnings.push(`studio model has ${pieces} pieces, outside ${lo}-${hi} (scale limits)`);
    if (stats.errors.length) warnings.push(`studio compile errors: ${stats.errors.map(e => e.msg).join("; ").slice(0, 300)}`);
  }
  const prog = (() => { const mod = { exports: {} }; new Function("module", "exports", res.source)(mod, mod.exports); return mod.exports; })();
  prog.key = key;
  return {
    errors: [], warnings, source: res.source, program: prog,
    info: { key, mps: +mps.toFixed(3), mpp: +(0.4 * mps).toFixed(3), base: [res.built.W, res.built.D], building_cells: [res.built.bw, res.built.bd, res.built.hp],
      offset: [res.built.ox, res.built.oz], ground: res.built.G, theta_deg: +(theta * 180 / Math.PI).toFixed(2), dropped_cells: dropped,
      style: { material: style.material, windows: style.windows, bay: res.built.bay, setting: res.built.setting, crown: res.built.crown, colours: style.C },
      pieces, errors: stats ? stats.errors.length : null, brickspec: r.info },
  };
}

module.exports = { convert, chooseStyle, studioColour, STUDIO_COLOURS };

if (require.main === module) {
  const fs = require("node:fs"), path = require("node:path");
  const args = process.argv.slice(2);
  const file = args.find(a => !a.startsWith("--"));
  if (!file) { console.error("usage: node js/spec_studio.js FILE.json [--out program.js] [--pieces LO,HI] [--mps M]"); process.exit(2); }
  const get = k => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : null; };
  const input = JSON.parse(fs.readFileSync(file, "utf8"));
  const key = path.basename(file).replace(/\.json$/i, "").replace(/\.spec$/i, "");
  const res = convert(input, { key, pieces: get("--pieces") ? get("--pieces").split(",").map(Number) : undefined, mps: get("--mps") ? +get("--mps") : undefined });
  if (res.errors.length) { console.error("spec errors:\n  " + res.errors.join("\n  ")); process.exit(1); }
  const out = get("--out");
  if (out) { fs.writeFileSync(out, res.source); console.log(`wrote ${out}`); }
  const { brickspec, ...info } = res.info; void brickspec;
  console.log(JSON.stringify({ warnings: res.warnings, ...info }));
}
