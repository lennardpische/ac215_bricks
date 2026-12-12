// Render a compiled studio model (model.json) to a PNG, with no browser and no npm packages: a small software
// rasteriser (z-buffer, flat shading, dark seams on every face so single bricks read, studs on exposed tops).
// The generator's designer agent calls it to look at its own build (generator/render.py); it is also handy by hand:
//
//   node js/render_png.js MODEL.json OUT.png [--view 3/4|front|back|left|right|top|az,el[,zoom[,aimY[,aimX,aimZ]]]]
//                                           [--size 900x640] [--highlight-group N] [--no-studs]
//
// Camera conventions are Brick Studio's (studio/src/render.js): x east, z south, y up; 1 stud = 1 unit, 1 plate =
// 0.4; az in radians around y with 0 looking from the south (+z), el above the horizon; zoom > 1 moves in; aimY
// 0..1 = base..top of the model, aimX/aimZ 0..1 across the footprint. Approximations: every part is a box, except
// slopes (a ramp toward the way they face), inverted slopes (the ramp underneath) and thin parts (bars, lamps,
// figures, plants: a narrow box). Good enough to judge shape, proportion and colour; not a catalogue render.
"use strict";
const fs = require("node:fs");
const zlib = require("node:zlib");
const { Parts } = require("../studio/engine/index.js");

const PLATE = 0.4;
const VIEWS = { "3/4": [Math.PI / 4, 0.62], front: [0, 0.18], back: [Math.PI, 0.25], left: [-Math.PI / 2, 0.25],
  right: [Math.PI / 2, 0.25], top: [0, 1.52] };

function parseArgs(argv) {
  const a = { view: "3/4", size: [900, 640], studs: true, highlight: null };
  const pos = [];
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === "--view") a.view = argv[++i];
    else if (k === "--size") a.size = argv[++i].split("x").map(Number);
    else if (k === "--no-studs") a.studs = false;
    else if (k === "--highlight-group") a.highlight = Number(argv[++i]);
    else pos.push(k);
  }
  [a.model, a.out] = pos;
  return a;
}

function parseView(v) {
  if (Array.isArray(v)) return v;
  if (VIEWS[v]) return VIEWS[v];
  const n = String(v).split(",").map(s => (s.trim() === "" ? null : Number(s)));
  if (n.length >= 2 && Number.isFinite(n[0]) && Number.isFinite(n[1])) return n;
  throw new Error(`bad view ${JSON.stringify(v)}: use 3/4, front, back, left, right, top or az,el[,zoom[,aimY[,aimX,aimZ]]]`);
}

function hexRGB(hex) {
  const h = String(hex || "#999999").replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function colourOf(c) {
  const C = Parts.COLORS[c] || Parts.COLORS[Parts.colorKey ? Parts.colorKey(c) : c];
  return hexRGB(C ? C.hex : "#a0a0a0");
}

const THIN = new Set(["bar", "lamp", "post", "finial", "flag", "chain", "clip", "lantern", "grass"]);
const ROUNDISH = new Set(["round", "figure", "cone", "dish", "dome", "flower", "flower2", "leafplate", "lily", "foliage", "pine", "tree", "studonly", "dog"]);
const SLOPED = new Set(["slope", "slope30", "cheese", "curve", "rooftile", "eavecorner", "corner"]);

// ---------------------------------------------------------------- geometry: quads in world space
// A quad is { p: [4 points], c: [r,g,b] }, points counter-clockwise seen from outside.
function boxQuads(x0, y0, z0, x1, y1, z1, c, out) {
  const P = (x, y, z) => [x, y, z];
  out.push({ p: [P(x0, y1, z0), P(x0, y1, z1), P(x1, y1, z1), P(x1, y1, z0)], c });        // top
  out.push({ p: [P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)], c });        // bottom
  out.push({ p: [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], c });        // south (+z)
  out.push({ p: [P(x1, y0, z0), P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0)], c });        // north (-z)
  out.push({ p: [P(x1, y0, z1), P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1)], c });        // east (+x)
  out.push({ p: [P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1), P(x0, y1, z0)], c });        // west (-x)
}

// A ramp: the full-height box over the back part, sloping down to `low` over the last cell toward direction r
// (0 +z, 1 +x, 2 -z, 3 -x). inverted: the slope is on the underside instead.
function rampQuads(x0, y0, z0, x1, y1, z1, r, inverted, c, out) {
  // build in a local frame where the slope faces +z, then rotate the points about the box centre
  const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
  const W = (r & 1) ? z1 - z0 : x1 - x0, Dd = (r & 1) ? x1 - x0 : z1 - z0;
  const lx0 = -W / 2, lx1 = W / 2, lz0 = -Dd / 2, lz1 = Dd / 2, lzs = Dd > 1 ? lz1 - 1 : lz0;
  const low = y0 + (y1 - y0) * 0.15;
  const rot = ([x, y, z]) => {
    const t = [[x, z], [z, -x], [-x, -z], [-z, x]][r];
    return [cx + t[0], y, cz + t[1]];
  };
  const Q = (pts) => out.push({ p: pts.map(rot), c });
  if (!inverted) {
    if (lzs > lz0) { Q([[lx0, y1, lz0], [lx0, y1, lzs], [lx1, y1, lzs], [lx1, y1, lz0]]); }            // flat top
    Q([[lx0, y1, lzs], [lx0, low, lz1], [lx1, low, lz1], [lx1, y1, lzs]]);                            // sloped face
    Q([[lx0, y0, lz0], [lx1, y0, lz0], [lx1, y0, lz1], [lx0, y0, lz1]]);                              // bottom
    Q([[lx0, y0, lz1], [lx1, y0, lz1], [lx1, low, lz1], [lx0, low, lz1]]);                            // low front lip
    Q([[lx1, y0, lz0], [lx0, y0, lz0], [lx0, y1, lz0], [lx1, y1, lz0]]);                              // back
    Q([[lx1, y0, lz1], [lx1, y0, lz0], [lx1, y1, lz0], [lx1, y1, lzs]]); Q([[lx1, y0, lz1], [lx1, y1, lzs], [lx1, low, lz1], [lx1, low, lz1]]);
    Q([[lx0, y0, lz0], [lx0, y0, lz1], [lx0, y1, lzs], [lx0, y1, lz0]]); Q([[lx0, y0, lz1], [lx0, low, lz1], [lx0, low, lz1], [lx0, y1, lzs]]);
  } else {
    const high = y1 - (y1 - y0) * 0.15;
    Q([[lx0, y1, lz0], [lx0, y1, lz1], [lx1, y1, lz1], [lx1, y1, lz0]]);                              // top
    if (lzs > lz0) Q([[lx0, y0, lz0], [lx1, y0, lz0], [lx1, y0, lzs], [lx0, y0, lzs]]);               // flat bottom
    Q([[lx0, y0, lzs], [lx1, y0, lzs], [lx1, high, lz1], [lx0, high, lz1]]);                          // sloped underside
    Q([[lx0, high, lz1], [lx1, high, lz1], [lx1, y1, lz1], [lx0, y1, lz1]]);                          // front lip
    Q([[lx1, y0, lz0], [lx0, y0, lz0], [lx0, y1, lz0], [lx1, y1, lz0]]);                              // back
    Q([[lx1, y0, lz0], [lx1, y1, lz0], [lx1, y1, lz1], [lx1, y0, lzs]]); Q([[lx1, y0, lzs], [lx1, y1, lz1], [lx1, high, lz1], [lx1, high, lz1]]);
    Q([[lx0, y0, lz0], [lx0, y0, lzs], [lx0, y1, lz1], [lx0, y1, lz0]]); Q([[lx0, y0, lzs], [lx0, high, lz1], [lx0, high, lz1], [lx0, y1, lz1]]);
  }
}

function studQuads(cx, y, cz, c, out) {
  const r = 0.24, h = 0.17, n = 8, pts = [];
  for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2; pts.push([cx + Math.cos(a) * r, cz + Math.sin(a) * r]); }
  for (let i = 0; i < n; i++) {
    const [ax, az] = pts[i], [bx, bz] = pts[(i + 1) % n];
    out.push({ p: [[bx, y, bz], [ax, y, az], [ax, y + h, az], [bx, y + h, bz]], c, seamless: true });
  }
  for (let i = 1; i + 1 < n; i++) out.push({ p: [[pts[0][0], y + h, pts[0][1]], [pts[i + 1][0], y + h, pts[i + 1][1]], [pts[i][0], y + h, pts[i][1]], [pts[i][0], y + h, pts[i][1]]], c, seamless: true });
}

function buildScene(model, opts) {
  const quads = [];
  const covered = new Set();          // stud cells hidden by a part sitting on them: 'x,z,yTopPlates'
  const parts = model.parts || [];
  for (const p of parts) for (let i = 0; i < p.rw; i++) for (let j = 0; j < p.rd; j++) covered.add(`${p.x0 + i},${p.z0 + j},${p.y}`);
  const base = model.base || (model.baseplates && model.baseplates[0]);
  if (base && base.w) {
    const bc = colourOf(base.c || "green");
    boxQuads(0, -0.12, 0, base.w, 0, base.d, bc, quads);
    if (opts.studs && base.w * base.d <= 9216) for (let x = 0; x < base.w; x++) for (let z = 0; z < base.d; z++)
      if (!covered.has(`${x},${z},0`)) studQuads(x + 0.5, 0, z + 0.5, bc, quads);
  }
  for (const p of parts) {
    const T = Parts.TYPES[p.t]; if (!T) continue;
    let c = colourOf(p.c);
    if (opts.highlight != null && p.g !== opts.highlight) c = c.map(v => Math.round(v * 0.35 + 150));
    const h = Math.max(0.15, (T.h || 1) * PLATE);
    let x0 = p.x0, z0 = p.z0, x1 = p.x0 + p.rw, z1 = p.z0 + p.rd;
    const y0 = p.y * PLATE, y1 = y0 + h;
    const kind = T.kind || "block";
    if (THIN.has(kind)) { const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2; x0 = cx - 0.12; x1 = cx + 0.12; z0 = cz - 0.12; z1 = cz + 0.12; boxQuads(x0, y0, z0, x1, y1, z1, c, quads); continue; }
    if (ROUNDISH.has(kind)) { const s = 0.1; boxQuads(x0 + s, y0, z0 + s, x1 - s, y1, z1 - s, c, quads); }
    else if (SLOPED.has(kind) || /slope/.test(p.t)) rampQuads(x0, y0, z0, x1, y1, z1, p.r || 0, /inverted/.test(p.t), c, quads);
    else boxQuads(x0, y0, z0, x1, y1, z1, c, quads);
    const studded = opts.studs && T.top !== "none" && !(SLOPED.has(kind) || /slope/.test(p.t)) && !/^tile/.test(p.t) && !THIN.has(kind);
    if (studded) {
      const topPl = p.y + Math.round(T.h || 1);
      for (let i = 0; i < p.rw; i++) for (let j = 0; j < p.rd; j++)
        if (!covered.has(`${p.x0 + i},${p.z0 + j},${topPl}`)) studQuads(p.x0 + i + 0.5, y1, p.z0 + j + 0.5, c, quads);
    }
  }
  return quads;
}

// ---------------------------------------------------------------- camera
function camera(quads, viewSpec, W, H) {
  const v = parseView(viewSpec);
  const [az, el] = v, zoom = v[2] > 0 ? v[2] : 1;
  let mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
  for (const q of quads) for (const p of q.p) for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], p[k]); mx[k] = Math.max(mx[k], p[k]); }
  const c = mn.map((m, k) => (m + mx[k]) / 2), s = mn.map((m, k) => mx[k] - m);
  const aim = i => v[i] != null && Number.isFinite(v[i]);
  if (aim(3)) c[1] = mn[1] + s[1] * v[3];
  if (aim(4)) c[0] = mn[0] + s[0] * v[4];
  if (aim(5)) c[2] = mn[2] + s[2] * v[5];
  const fov = 26 * Math.PI / 180, aspect = W / H;
  const dir = [Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)];
  const r = Math.max(0.5, Math.hypot(...s) / 2);
  const dist = r / Math.sin(Math.min(fov, fov * aspect) / 2) * 1.08 * 0.9 / zoom;
  const eye = c.map((cv, k) => cv + dir[k] * dist);
  const f = dir.map(d => -d);                                   // forward
  let right = [-f[2], 0, f[0]];                                 // forward x world-up
  let rl = Math.hypot(...right); if (rl < 1e-6) { right = [1, 0, 0]; rl = 1; }
  right = right.map(x => x / rl);
  const up = [right[1] * f[2] - right[2] * f[1], right[2] * f[0] - right[0] * f[2], right[0] * f[1] - right[1] * f[0]];
  const tv = Math.tan(fov / 2);
  return { eye, f, right, up, tv, aspect, near: dist / 100 };
}

// ---------------------------------------------------------------- rasteriser
function render(model, opts) {
  const [W0, H0] = opts.size, SS = 2, W = W0 * SS, H = H0 * SS;
  const quads = buildScene(model, opts);
  const cam = camera(quads, opts.view, W, H);
  const zbuf = new Float32Array(W * H).fill(Infinity);
  const img = new Uint8ClampedArray(W * H * 3);
  for (let y = 0; y < H; y++) {                                   // soft vertical background gradient
    const t = y / H, g = [246 - 14 * t, 245 - 14 * t, 241 - 16 * t];
    for (let x = 0; x < W; x++) { const i = (y * W + x) * 3; img[i] = g[0]; img[i + 1] = g[1]; img[i + 2] = g[2]; }
  }
  const L = (() => { const l = [-0.45, 0.8, 0.55]; const n = Math.hypot(...l); return l.map(x => x / n); })();
  const proj = (p) => {
    const d = [p[0] - cam.eye[0], p[1] - cam.eye[1], p[2] - cam.eye[2]];
    const z = d[0] * cam.f[0] + d[1] * cam.f[1] + d[2] * cam.f[2];
    const xr = d[0] * cam.right[0] + d[1] * cam.right[1] + d[2] * cam.right[2];
    const yu = d[0] * cam.up[0] + d[1] * cam.up[1] + d[2] * cam.up[2];
    return [W / 2 + (xr / (z * cam.tv * cam.aspect)) * (W / 2), H / 2 - (yu / (z * cam.tv)) * (H / 2), z];
  };
  for (const q of quads) {
    const P = q.p;
    // normal from the first non-degenerate triangle
    const e1 = P[1].map((v, k) => v - P[0][k]), e2 = P[2].map((v, k) => v - P[0][k]);
    let n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    let nl = Math.hypot(...n);
    if (nl < 1e-9) { const e3 = P[3].map((v, k) => v - P[0][k]); n = [e2[1] * e3[2] - e2[2] * e3[1], e2[2] * e3[0] - e2[0] * e3[2], e2[0] * e3[1] - e2[1] * e3[0]]; nl = Math.hypot(...n); }
    if (nl < 1e-9) continue;
    n = n.map(x => x / nl);
    const toEye = [cam.eye[0] - P[0][0], cam.eye[1] - P[0][1], cam.eye[2] - P[0][2]];
    if (n[0] * toEye[0] + n[1] * toEye[1] + n[2] * toEye[2] <= 0) continue;          // back face
    const diff = Math.max(0, n[0] * L[0] + n[1] * L[1] + n[2] * L[2]);
    const shade = 0.5 + 0.55 * diff + (n[1] > 0.5 ? 0.05 : 0);
    const col = q.c.map(v => Math.min(255, v * shade));
    const sp = P.map(proj);
    if (sp.some(s => s[2] <= cam.near)) continue;
    // quad parameters for seams: (u, v) at the corners; edge length in pixels
    const uv = [[0, 0], [0, 1], [1, 1], [1, 0]];
    const lenU = Math.hypot(sp[3][0] - sp[0][0], sp[3][1] - sp[0][1]) || 1, lenV = Math.hypot(sp[1][0] - sp[0][0], sp[1][1] - sp[0][1]) || 1;
    const seam = q.seamless ? 0 : 1.6 * SS;
    for (const [a, b, cI] of [[0, 1, 2], [0, 2, 3]]) {
      const A = sp[a], Bp = sp[b], C = sp[cI];
      const area = (Bp[0] - A[0]) * (C[1] - A[1]) - (Bp[1] - A[1]) * (C[0] - A[0]);
      if (Math.abs(area) < 1e-6) continue;
      const minX = Math.max(0, Math.floor(Math.min(A[0], Bp[0], C[0]))), maxX = Math.min(W - 1, Math.ceil(Math.max(A[0], Bp[0], C[0])));
      const minY = Math.max(0, Math.floor(Math.min(A[1], Bp[1], C[1]))), maxY = Math.min(H - 1, Math.ceil(Math.max(A[1], Bp[1], C[1])));
      for (let y = minY; y <= maxY; y++) for (let x = minX; x <= maxX; x++) {
        const px = x + 0.5, py = y + 0.5;
        const w0 = ((Bp[0] - px) * (C[1] - py) - (Bp[1] - py) * (C[0] - px)) / area;
        const w1 = ((C[0] - px) * (A[1] - py) - (C[1] - py) * (A[0] - px)) / area;
        const w2 = 1 - w0 - w1;
        if (w0 < 0 || w1 < 0 || w2 < 0) continue;
        // perspective-correct depth
        const iz = w0 / A[2] + w1 / Bp[2] + w2 / C[2], z = 1 / iz;
        const k = y * W + x;
        if (z >= zbuf[k] - 1e-4) continue;
        zbuf[k] = z;
        let f = 1;
        if (seam) {
          const u = (w0 * uv[a][0] / A[2] + w1 * uv[b][0] / Bp[2] + w2 * uv[cI][0] / C[2]) * z;
          const v = (w0 * uv[a][1] / A[2] + w1 * uv[b][1] / Bp[2] + w2 * uv[cI][1] / C[2]) * z;
          if (Math.min(u, 1 - u) * lenU < seam || Math.min(v, 1 - v) * lenV < seam) f = 0.72;
        }
        img[k * 3] = col[0] * f; img[k * 3 + 1] = col[1] * f; img[k * 3 + 2] = col[2] * f;
      }
    }
  }
  // downsample SSxSS
  const out = Buffer.alloc(W0 * H0 * 3);
  for (let y = 0; y < H0; y++) for (let x = 0; x < W0; x++) for (let ch = 0; ch < 3; ch++) {
    let s = 0;
    for (let dy = 0; dy < SS; dy++) for (let dx = 0; dx < SS; dx++) s += img[((y * SS + dy) * W + x * SS + dx) * 3 + ch];
    out[(y * W0 + x) * 3 + ch] = Math.round(s / (SS * SS));
  }
  return encodePNG(out, W0, H0);
}

// ---------------------------------------------------------------- PNG
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(buf) { let c = 0xffffffff; for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}
function encodePNG(rgb, w, h) {
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(raw, { level: 6 })), chunk("IEND", Buffer.alloc(0))]);
}

module.exports = { render, parseView };

if (require.main === module) {
  const a = parseArgs(process.argv.slice(2));
  if (!a.model || !a.out) { console.error("usage: node js/render_png.js MODEL.json OUT.png [--view V] [--size WxH] [--highlight-group N] [--no-studs]"); process.exit(2); }
  try {
    const model = JSON.parse(fs.readFileSync(a.model, "utf8"));
    fs.writeFileSync(a.out, render(model, a));
    console.log(`wrote ${a.out}`);
  } catch (e) { console.error(`render_png: ${e.message}`); process.exit(1); }
}
