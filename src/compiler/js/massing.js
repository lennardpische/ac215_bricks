(function (root, factory) {
  const core = typeof module === "object" && module.exports ? require("./core.js") : root.BrickedUp;
  const api = factory(core);
  if (typeof module === "object" && module.exports) module.exports = api;
  Object.assign(root.BrickedUp || (root.BrickedUp = {}), api);
})(typeof globalThis !== "undefined" ? globalThis : this, function (C) {
  "use strict";
  // Massing programs are written in real-world meters. `compile` samples them onto a
  // stud/brick grid at a chosen scale and hands each layer to the brick tiler.

  const DEG = Math.PI / 180;
  function inPoly(px, pz, poly) {
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  const rect = (x, z, w, d) => [[x, z], [x + w, z], [x + w, z + d], [x, z + d]];
  // Square of side `s` centred at (cx,cz) with corners chamfered by `k` (fraction of side).
  function chamferedSquare(cx, cz, s, k) {
    const h = s / 2, c = s * k;
    return [[cx - h + c, cz - h], [cx + h - c, cz - h], [cx + h, cz - h + c], [cx + h, cz + h - c],
      [cx + h - c, cz + h], [cx - h + c, cz + h], [cx - h, cz + h - c], [cx - h, cz - h + c]];
  }
  // Smooth interpolation through (t, value) control points, t in [0,1] (Catmull-Rom).
  function profile(points) {
    return t => {
      t = Math.max(0, Math.min(1, t));
      let i = 0; while (i < points.length - 2 && t > points[i + 1][0]) i++;
      const p0 = points[Math.max(0, i - 1)], p1 = points[i], p2 = points[i + 1], p3 = points[Math.min(points.length - 1, i + 2)];
      const u = (t - p1[0]) / (p2[0] - p1[0]);
      const a = -0.5 * p0[1] + 1.5 * p1[1] - 1.5 * p2[1] + 0.5 * p3[1];
      const b = p0[1] - 2.5 * p1[1] + 2 * p2[1] - 0.5 * p3[1];
      const c = -0.5 * p0[1] + 0.5 * p2[1];
      return ((a * u + b) * u + c) * u + p1[1];
    };
  }

  // ---- primitives: each returns a solid test (x, z, y in meters) -> boolean
  function prism(p) {
    return (x, z, y) => {
      if (y < p.y0 || y >= p.y0 + p.height) return false;
      const h = y - p.y0;
      return inPoly(x - (p.shear ? p.shear.dx * h : 0), z - (p.shear ? p.shear.dz * h : 0), p.footprint);
    };
  }
  // Vertical tower whose plan is `shape(width)` with width given by a height profile.
  function profiledTower(p) {
    return (x, z, y) => {
      if (y < p.y0 || y >= p.y0 + p.height) return false;
      return inPoly(x, z, p.shape(p.width((y - p.y0) / p.height)));
    };
  }
  function sweep(s) {
    return (x, z, y) => {
      for (let i = 0; i + 1 < s.path.length; i++) {
        const a = s.path[i], b = s.path[i + 1];
        if (x >= Math.min(a[0], b[0]) - s.w / 2 && x < Math.max(a[0], b[0]) + s.w / 2 &&
            z >= Math.min(a[2], b[2]) - s.d / 2 && z < Math.max(a[2], b[2]) + s.d / 2 &&
            y >= Math.min(a[1], b[1]) && y < Math.max(a[1], b[1]) + s.h) return true;
      }
      return false;
    };
  }
  const union = (...fns) => (x, z, y) => fns.some(f => f(x, z, y));
  const subtract = (a, b) => (x, z, y) => a(x, z, y) && !b(x, z, y);
  const lerp = (a, b, t) => a + (b - a) * t;
  // Regular polygon-ish shapes centred at (cx, cz)
  function polygonOf(cx, cz, radius, sides, rotationDeg) {
    const pts = []; for (let i = 0; i < sides; i++) { const a = (rotationDeg || 0) * DEG + i * 2 * Math.PI / sides; pts.push([cx + radius * Math.cos(a), cz + radius * Math.sin(a)]); } return pts;
  }
  // Equilateral triangle of circumradius R with corners rounded by radius r (12 pts per corner).
  function roundedTriangle(cx, cz, R, r) {
    const pts = []; const inner = R - r / Math.cos(Math.PI / 3) * 1; // corner-centre distance
    for (let k = 0; k < 3; k++) {
      const a0 = -Math.PI / 2 + k * 2 * Math.PI / 3, ccx = cx + inner * Math.cos(a0), ccz = cz + inner * Math.sin(a0);
      for (let i = 0; i <= 8; i++) { const a = a0 - Math.PI / 3 + i * (2 * Math.PI / 3) / 8; pts.push([ccx + r * Math.cos(a), ccz + r * Math.sin(a)]); }
    }
    return pts;
  }
  // 8-point star: two squares of side s rotated 45 deg (Petronas plan).
  const starPlan = (cx, cz, s) => [polygonOf(cx, cz, s / Math.SQRT2, 4, 45), polygonOf(cx, cz, s / Math.SQRT2, 4, 0)];
  const inAny = (x, z, polys) => polys.some(p => inPoly(x, z, p));
  // Square pyramid / frustum: side w0 at y0 shrinking linearly to w1 at y0 + height.
  function frustum(p) {
    return (x, z, y) => {
      if (y < p.y0 || y >= p.y0 + p.height) return false;
      const w = lerp(p.w0, p.w1, (y - p.y0) / p.height), d = p.d0 === undefined ? w : lerp(p.d0, p.d1, (y - p.y0) / p.height);
      return Math.abs(x - p.cx) < w / 2 && Math.abs(z - p.cz) < d / 2;
    };
  }
  // Stack of rectangular stages: [{y0, y1, w, d, cx, cz}] (setback towers).
  const stages = (list, cx, cz) => union(...list.map(s => prism({ footprint: rect((s.cx ?? cx) - s.w / 2, (s.cz ?? cz) - s.d / 2, s.w, s.d), y0: s.y0, height: s.y1 - s.y0 })));
  const cylinder = p => (x, z, y) => y >= p.y0 && y < p.y0 + p.height && (x - p.cx) ** 2 + (z - p.cz) ** 2 < p.r * p.r;
  // Hemispherical dome of radius r sitting on y0.
  const dome = p => (x, z, y) => { if (y < p.y0 || y >= p.y0 + p.r) return false; const h = y - p.y0; return (x - p.cx) ** 2 + (z - p.cz) ** 2 < p.r * p.r - h * h; };
  // Twisted tower: plan polygon `shape(t)` rotated by `twistDeg * t` about (cx, cz).
  function twistedTower(p) {
    return (x, z, y) => {
      if (y < p.y0 || y >= p.y0 + p.height) return false;
      const t = (y - p.y0) / p.height, a = -p.twistDeg * t * DEG;
      const dx = x - p.cx, dz = z - p.cz;
      return inPoly(p.cx + dx * Math.cos(a) - dz * Math.sin(a), p.cz + dx * Math.sin(a) + dz * Math.cos(a), p.shape(t));
    };
  }

  // ---- building programs
  const BUILDINGS = {
    cctv: {
      name: "CCTV Headquarters",
      scheme: { wall: 72, glass: 40, trim: 71, roof: 72, base: 71, storeyM: 4.6, glassRatio: 0.5,
        override(mx, mz, h, color, i) { if (i.role === "glass" || i.role === "wall") { const s = 6, mod = n => ((n % s) + s) % s; if (mod(i.x + i.z + i.layer) === 0 || mod(i.x - i.z - i.layer) === 0) return 71; } } },   // steel diagrid over dark glass
      city: "Beijing",
      site: { width: 160, depth: 160, height: 234 },
      // Dark glass with the exposed steel diagrid; black plinth.
      facade(b, ctx) {
        if (b.layer === 0) return 0;                                       // Black plinth
        if (b.interior) return 72;
        // Two families of diagonals on every facade: x + layer and x - layer constant (z likewise).
        const s = ctx.diagPeriod, mod = (n) => ((n % s) + s) % s;
        const onDiag = mod(b.x + b.z + b.layer) === 0 || mod(b.x - b.z - b.layer) === 0;
        return onDiag ? 71 : 72;                                           // Light / Dark Bluish Gray
      },
      spines: [
        { axis: "x", y0: 196, y1: 214, footprint: [[30, 27], [140, 27], [140, 67], [30, 67]] },   // overhang leg along x
        { axis: "z", y0: 196, y1: 214, footprint: [[95, 40], [135, 40], [135, 130], [95, 130]] }   // overhang leg along z
      ],
      build() {
        // ~160 x 160 m site, towers 234 m and 210 m, ~6 deg lean in two axes, 13-storey (~56 m) overhang.
        const tan6 = Math.tan(6 * DEG);
        const topA = 22.5 + tan6 * 234, topB = 137.5 - tan6 * 210;
        return union(
          prism({ footprint: [[0, 0], [45, 0], [45, 115], [160, 115], [160, 160], [0, 160]], y0: 0, height: 40 }),
          prism({ footprint: rect(0, 0, 45, 45), y0: 0, height: 234, shear: { dx: tan6, dz: tan6 } }),
          prism({ footprint: rect(115, 115, 45, 45), y0: 0, height: 210, shear: { dx: -tan6, dz: -tan6 } }),
          sweep({ path: [[topA, 178, topA], [topB, 178, topA], [topB, 178, topB]], w: 45, d: 45, h: 56 })
        );
      }
    },
    citic: {
      name: "CITIC Tower (China Zun)",
      scheme: { wall: 28, glass: 40, trim: 19, roof: 70, base: 72, storeyM: 4.9, glassRatio: 0.5, override(mx, mz, h, color, i) { if (h > 510) return 70; } },
      city: "Beijing",
      site: { width: 100, depth: 100, height: 528 },
      // Champagne-bronze curtain wall: Dark Tan body, Tan spandrel bands, Reddish Brown
      // crown and waist bands, Dark Bluish Gray podium.
      facade(b, ctx) {
        const t = b.layer / ctx.layers;
        if (b.interior) return 28;
        if (b.layer < ctx.podiumLayers) return b.layer === 0 ? 0 : 72;
        if (b.layer >= ctx.layers - 2) return 70;                             // crown band
        if (Math.abs(t - 0.6) < 0.02) return 70;                           // waist band
        // Tan spandrel band at every mechanical floor (horizontal bands never fragment the tiling).
        return (b.layer % ctx.bandEvery === ctx.bandEvery - 1) ? 19 : 28;   // Tan on Dark Tan
      },
      rounded: true,
      build() {
        // 528 m, 108 floors. Plan is a rounded square: ~78 m at the base, narrowing to ~54 m
        // near the waist (about 60% of height), then flaring back to ~69 m at the crown.
        const width = profile([[0, 78], [0.15, 66], [0.6, 54], [0.85, 60], [1, 69]]);
        return union(
          profiledTower({ y0: 0, height: 528, width, shape: w => chamferedSquare(50, 50, w, 0.14) }),
          prism({ footprint: chamferedSquare(50, 50, 92, 0.1), y0: 0, height: 12 }) // low podium
        );
      }
    }
    ,
    willis: {
      name: "Willis Tower", city: "Chicago",
      scheme: { wall: 0, glass: 40, trim: 72, roof: 72, base: 71, storeyM: 4.1, glassRatio: 0.6 },
      site: { width: 76, depth: 76, height: 442 },
      // Black anodised aluminium and bronze glass; mechanical floors read as gray bands at each tube top.
      facade(b, ctx) {
        if (b.interior) return 0;
        const h = b.layer * ctx.metersPerBrick;
        for (const top of [200, 263, 360, 442]) if (h > top - 2 * ctx.metersPerBrick && h <= top) return 72;
        return 0;
      },
      build() {
        // Nine 75 ft (22.86 m) square tubes in a 3x3 bundle. NW and SE tubes stop at floor 50 (~200 m),
        // NE and SW at floor 66 (~263 m), three more at floor 90 (~360 m); two reach the 442 m roof.
        const s = 22.86, o = 3.7; // margin so the 68.6 m bundle sits centred on the 76 m site
        const tube = (i, j, top) => prism({ footprint: rect(o + i * s, o + j * s, s, s), y0: 0, height: top });
        return union(
          tube(0, 0, 200), tube(2, 2, 200),            // NW, SE
          tube(2, 0, 263), tube(0, 2, 263),            // NE, SW
          tube(1, 0, 360), tube(2, 1, 360), tube(1, 2, 360),
          tube(1, 1, 442), tube(0, 1, 442)             // centre + west reach the roof
        );
      }
    },
    esb: {
      name: "Empire State Building", city: "New York",
      scheme: { wall: 19, glass: 47, trim: 15, roof: 72, base: 72, plinth: 28, storeyM: 3.7, glassRatio: 0.34, override(mx, mz, h, color, i) { if (h >= 372) return 15; if (h >= 320) return 71; } },
      site: { width: 132, depth: 60, height: 381 },
      // Indiana limestone with a stainless-steel mooring mast.
      facade(b, ctx) {
        const h = b.layer * ctx.metersPerBrick;
        if (b.interior) return 19;
        if (h >= 320) return h >= 372 ? 15 : 71;       // mast: steel, white cap
        if (b.layer === 0) return 28;
        return 19;
      },
      build() {
        // Base 424 x 187 ft (129.2 x 57 m) to the 5th floor; setback at the 6th floor (60 ft on 5th Ave,
        // 20/30 ft elsewhere); further setbacks at floors 25, 30, 72, 81 and 86; 86th-floor deck at 320 m;
        // roof 381 m. Upper-stage widths are approximate.
        const cx = 66, cz = 30;
        return stages([
          { y0: 0, y1: 20, w: 129.2, d: 57 },
          { y0: 20, y1: 100, w: 105, d: 42, cx: 63 },
          { y0: 100, y1: 118, w: 96, d: 42, cx: 63 },
          { y0: 118, y1: 280, w: 80, d: 42, cx: 63 },
          { y0: 280, y1: 315, w: 62, d: 36, cx: 63 },
          { y0: 315, y1: 320, w: 44, d: 30, cx: 63 },
          { y0: 320, y1: 372, w: 20, d: 20, cx: 63 },
          { y0: 372, y1: 381, w: 10, d: 10, cx: 63 }
        ], cx, cz);
      }
    },
    burj: {
      name: "Burj Khalifa", city: "Dubai",
      scheme: { wall: 71, glass: 41, trim: 15, roof: 71, base: 72, storeyM: 4.0, glassRatio: 0.6, override(mx, mz, h, color, i) { if (h >= 730) return 71; } },
      site: { width: 170, depth: 170, height: 828 },
      // Stainless steel and reflective glass; white bands mark the helical setbacks.
      facade(b, ctx) {
        if (b.interior) return 71;
        const h = b.layer * ctx.metersPerBrick;
        return (Math.floor(h / 27) !== Math.floor((h + ctx.metersPerBrick) / 27)) ? 15 : 71;
      },
      build() {
        // Y plan: three wings on a hexagonal core, 27 setbacks spiralling upward. Wings stop by ~660 m,
        // the core continues to ~730 m, and the spire tapers to 828 m. Wing dimensions are approximate.
        const cx = 85, cz = 85, wingW = 28, L0 = 72, wingTop = 660;
        const wing = k => (x, z, y) => {
          if (y < 0 || y >= wingTop) return false;
          const t = y / wingTop;
          const step = Math.floor(t * 9 + k / 3);                 // 9 setbacks per wing, phased per wing
          const L = L0 * (1 - step / 9.5);
          if (L <= 12) return false;
          const a = -(k * 120 + 90) * DEG, dx = x - cx, dz = z - cz;
          const u = dx * Math.cos(a) - dz * Math.sin(a), v = dx * Math.sin(a) + dz * Math.cos(a); // u along wing
          return u >= 0 && u < L && Math.abs(v) < wingW / 2;
        };
        const core = (x, z, y) => y >= 0 && y < 730 && inPoly(x, z, polygonOf(cx, cz, 14, 6, 0));
        return union(wing(0), wing(1), wing(2), core, frustum({ cx, cz, y0: 730, height: 98, w0: 12, w1: 2 }));
      }
    },
    petronas: {
      name: "Petronas Towers", city: "Kuala Lumpur",
      scheme: { wall: 71, glass: 40, trim: 15, roof: 15, base: 72, storeyM: 4.0, glassRatio: 0.5, override(mx, mz, h, color, i) { if (h >= 375) return 15; } },
      site: { width: 170, depth: 70, height: 452 },
      // Stainless steel and glass; white at the setbacks and pinnacles.
      facade(b, ctx) {
        if (b.interior) return 71;
        const h = b.layer * ctx.metersPerBrick;
        if (h >= 375) return 15;
        for (const s of [270, 320, 350]) if (h > s - ctx.metersPerBrick && h <= s + ctx.metersPerBrick) return 15;
        return 71;
      },
      spines: [{ axis: "x", y0: 170, y1: 182, footprint: [[50, 28], [120, 28], [120, 42], [50, 42]] }],
      build() {
        // Twin 451.9 m towers, 8-point-star plans (~46 m across) with setbacks near 270, 320 and 350 m,
        // pinnacles from ~375 m. Skybridge at 170 m (levels 41-42), 58.4 m long, spans the towers.
        const centres = [[33, 35], [137, 35]];
        const tower = ([cx, cz]) => (x, z, y) => {
          if (y < 0 || y >= 452) return false;
          const s = y < 270 ? 46 : y < 320 ? 40 : y < 350 ? 33 : y < 375 ? 26 : y < 420 ? 12 : 5;
          return inAny(x, z, starPlan(cx, cz, s));
        };
        const bridge = sweep({ path: [[33 + 23, 170, 35], [137 - 23, 170, 35]], w: 0, d: 8, h: 12 });
        return union(tower(centres[0]), tower(centres[1]), bridge);
      }
    },
    shanghai: {
      name: "Shanghai Tower", city: "Shanghai",
      scheme: { wall: 15, glass: 41, trim: 71, roof: 71, base: 72, storeyM: 4.9, glassRatio: 0.6 },
      site: { width: 100, depth: 100, height: 632 },
      // Clear double-skin glass; a light gray band at the top of each of the nine vertical zones.
      facade(b, ctx) {
        if (b.interior) return 15;
        const h = b.layer * ctx.metersPerBrick;
        return (Math.floor(h / 70) !== Math.floor((h + ctx.metersPerBrick) / 70)) ? 71 : 15;
      },
      rounded: true,
      build() {
        // 632 m; rounded-triangle plan twisting 120 deg over its height, tapering from ~85 m across to ~45 m.
        const cx = 50, cz = 50;
        return twistedTower({ cx, cz, y0: 0, height: 632, twistDeg: 120,
          shape: t => { const R = lerp(50, 27, t); return roundedTriangle(cx, cz, R, R * 0.42); } });
      }
    },
    taipei: {
      name: "Taipei 101", city: "Taipei",
      scheme: { wall: 378, glass: 41, trim: 71, roof: 71, base: 72, storeyM: 4.5, glassRatio: 0.55, override(mx, mz, h, color, i) { if (h >= 449) return 71; } },
      site: { width: 80, depth: 80, height: 508 },
      // Blue-green glass; silver bands where each flared module meets the next.
      facade(b, ctx) {
        if (b.interior) return 378;
        const h = b.layer * ctx.metersPerBrick;
        if (h >= 449) return 71;
        if (h >= 115 && Math.floor((h - 115) / 34.4) !== Math.floor((h - 115 + ctx.metersPerBrick) / 34.4)) return 71;
        return 378;
      },
      build() {
        // Tapered base to floor 26 (~115 m), then eight flared 8-storey modules (each ~34 m tall, widening
        // upward) to ~390 m, a tapering pinnacle to the 449 m roof and a spire to 508 m. Widths approximate.
        const cx = 40, cz = 40, parts = [frustum({ cx, cz, y0: 0, height: 115, w0: 64, w1: 42 })];
        for (let i = 0; i < 8; i++) parts.push(frustum({ cx, cz, y0: 115 + i * 34.4, height: 34.4, w0: 40, w1: 50 }));
        parts.push(frustum({ cx, cz, y0: 390, height: 59, w0: 36, w1: 18 }));
        parts.push(frustum({ cx, cz, y0: 449, height: 59, w0: 8, w1: 2 }));
        return union(...parts);
      }
    },
    washington: {
      name: "Washington Monument", city: "Washington, D.C.",
      scheme: { wall: 15, trim: 15, roof: 15, base: 71, glass: null, override(mx, mz, h, color, i) { if (h > 45.5 && h <= 46.5 && i.side) return 71; } },
      site: { width: 24, depth: 24, height: 170 },
      // White marble; the stone changes colour ~46 m up where construction paused for two decades.
      facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return (h > 46 - ctx.metersPerBrick && h <= 46) ? 71 : 15; },
      build() {
        // 169.3 m obelisk: 16.8 m square base tapering to 10.5 m at 152.4 m, then a pyramidion to the tip.
        return union(frustum({ cx: 12, cz: 12, y0: 0, height: 152.4, w0: 16.8, w1: 10.5 }),
                     frustum({ cx: 12, cz: 12, y0: 152.4, height: 16.9, w0: 10.5, w1: 0.5 }));
      }
    },
    giza: {
      name: "Great Pyramid of Giza", city: "Giza",
      scheme: { wall: 19, trim: 19, roof: 19, base: 28, glass: null, override(mx, mz, h, color, i) { if (h < 3 && i.side) return 28; } },
      site: { width: 240, depth: 240, height: 147 },
      // Weathered limestone core; darker courses at the base.
      facade(b, ctx) { return b.interior ? 19 : b.layer < 2 ? 28 : 19; },
      build() { return frustum({ cx: 120, cz: 120, y0: 0, height: 146.6, w0: 230.3, w1: 0.5 }); } // original height
    },
    arc: {
      name: "Arc de Triomphe", city: "Paris",
      scheme: { wall: 19, trim: 19, roof: 19, base: 28, glass: null, override(mx, mz, h, color, i) { if (h > 36 && h <= 40 && i.side) return 28; } },
      site: { width: 46, depth: 24, height: 50 },
      // Limestone; a darker attic frieze band.
      facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return b.interior ? 19 : (h > 36 && h <= 40) ? 28 : 19; },
      build() {
        // 50 m tall, 45 m wide, 22 m deep. Central vault 29.19 m tall x 14.62 m wide (along the axis);
        // transverse vaults 18.68 m tall x 8.44 m wide. Attic set back slightly above ~40 m.
        const body = union(prism({ footprint: rect(0.5, 1, 45, 22), y0: 0, height: 40 }),
                           prism({ footprint: rect(2, 2.5, 42, 19), y0: 40, height: 10 }));
        const vault = (cx, cz, w, h, alongX) => (x, z, y) => {   // rectangular opening with semicircular top
          const u = alongX ? Math.abs(z - cz) : Math.abs(x - cx);
          if (u >= w / 2) return false;
          const r = w / 2, yc = h - r;
          return y < yc || (u * u + (y - yc) * (y - yc) < r * r);
        };
        return subtract(subtract(body, vault(23, 12, 14.62, 29.19, false)), vault(23, 12, 8.44, 18.68, true));
      }
    }
    ,
    lowell: {
      name: "Lowell House", city: "Harvard University, Cambridge",
      // See docs/buildings/lowell-house.md. Block 104 x 86 m of 13 m deep ranges, 4 storeys to 14.4 m eaves,
      // hipped slate roofs to 19.5 m with capped chimneys, main court 56 x 60 m with quadrant lawns and a
      // perimeter path, east court 18 x 60 m paved, tower over the north range (165 ft = 50 m).
      site: { width: 120, depth: 102, height: 50 },
      // version 0 signature palette: brick with a white cornice band and slate roof
      facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return h >= 19.4 ? 15 : h > 14.4 ? 272 : (b.layer === Math.round(13.5 / ctx.metersPerBrick) ? 15 : 320); },
      scheme: { wall: 320, glass: 47, trim: 15, roof: 272, base: 19, plinth: 71, storeyM: 3.6, glassRatio: 0.34,
        bays: { pier: 1, window: 2 }, frame: 15, balustrade: [{ y0: 23.6, y1: 24.4 }, { y0: 29.6, y1: 30.4 }, { y0: 35.4, y1: 36.2 }],
        verticalScale: 1.15, quoins: true, recessBays: { below: 14.4 },
        ledges: [{ y0: 13.2, y1: 14.4, out: 1, region: (mx, mz, h) => true }, { y0: 0, y1: 0.9, out: 1, region: (mx, mz, h) => true }],
        spire: { color: 297, rounds: 1 },
        landscape: { lawn: 288, path: 19, foliage: 288, foliage2: 2,
          lawns: [[24, 24, 46.5, 49.5], [51.5, 24, 74, 49.5], [24, 54.5, 46.5, 78], [51.5, 54.5, 74, 78], [0, 0, 120, 6], [0, 96, 120, 102]],
          paths: [[46.5, 21, 51.5, 81], [21, 49.5, 77, 54.5], [21, 21, 77, 24], [21, 78, 77, 81], [21, 21, 24, 81], [74, 21, 77, 81], [81, 21, 99, 81]],
          trees: [[30, 30], [41, 30], [57, 30], [68, 30], [30, 72], [41, 72], [57, 72], [68, 72], [30, 44], [68, 44], [30, 60], [68, 60], [86, 30], [94, 72], [6, 3], [114, 3], [6, 99], [114, 99]] },
        override(mx, mz, h, color, i) {
          const B = BUILDINGS.lowell, T = B.geom.tower;
          const [dx, dz] = T ? B.towerCell(mx, mz) : [99, 99];
          const inTower = T && Math.max(Math.abs(dx), Math.abs(dz)) <= (T.shaft - 1) / 2 + 1;
          if (inTower && h >= 19.4) return B.material(mx, mz, h);                 // tower stages keep their own materials
          if (h >= 19.4) return (i.role === "roof" || i.role === "parapet") ? 71 : 320;   // chimneys: brick with grey caps
          if (i.role === "roof") return h > 14.6 ? 272 : color;
          if (i.role === "parapet" && h > 14.6) return 272;
          if (i.role === "glass") return 47; if (i.role === "plinth") return 71;
          return color; } },
      material(mx, mz, my) {
        const T = BUILDINGS.lowell.geom.tower; if (!T) return 15;
        const [dx, dz] = BUILDINGS.lowell.towerCell(mx, mz);
        if (my >= T.ballY[0]) return 297;                                          // gold ball and vane
        if (my >= T.capY[0]) return 272;                                           // small blue cap
        if (my >= T.lanternY[0]) return ((dx + dz) % 2 === 0) ? 15 : 47;            // lantern columns
        if (my >= T.domeY[0]) return 272;                                          // dark blue dome
        if (my >= T.belfry1Y[0]) return ((dx + dz) % 2 === 0) ? 15 : 47;            // belfry arcades, both tiers
        if (my >= T.clockY[0]) return (dx === 0 || dz === 0) && Math.max(Math.abs(dx), Math.abs(dz)) === (T.clock - 1) / 2 ? 0 : 15;   // white stage, black clock faces
        if (my >= 19.4) return (Math.abs(dx) === (T.shaft - 1) / 2 && Math.abs(dz) === (T.shaft - 1) / 2) ? 15 : ((dx === 0 || dz === 0) && Math.abs(dx) + Math.abs(dz) === (T.shaft - 1) / 2 && my > 20.5 && my < 23 ? 47 : 320);   // brick shaft, white quoins, arched window
        return 320;
      },
      geom: { ox: 8, oz: 8 },
      rounded(mx, mz, my) {
        const T = BUILDINGS.lowell.geom.tower; if (!T) return false;
        const [dx, dz] = BUILDINGS.lowell.towerCell(mx, mz);
        if (Math.max(Math.abs(dx), Math.abs(dz)) > (T.shaft - 1) / 2 + 1) return false;
        if (my >= T.belfry1Y[0] && my < T.domeY[0]) return (dx + dz) % 2 === 0;
        if (my >= T.lanternY[0] && my < T.capY[0]) return (dx + dz) % 2 === 0;
        return my >= T.domeY[0];
      },
      towerCell(mx, mz) { const T = BUILDINGS.lowell.geom.tower; return [Math.floor((mx + T.offX) / T.mps) - T.cxs, Math.floor((mz + T.offZ) / T.mps) - T.czs]; },
      towerStages(grid) {
        const G = BUILDINGS.lowell.geom, mps = grid ? grid.metersPerStud : 1.5, offX = grid ? grid.offX : 0, offZ = grid ? grid.offZ : 0;
        const cxs = Math.round((G.ox + 40 + offX) / mps - 0.5), czs = Math.round((G.oz + 6.5 + offZ) / mps - 0.5);   // tower centre on the north range, west of centre
        const odd = n => Math.max(1, 2 * Math.round((n - 1) / 2) + 1);
        const shaft = Math.max(3, odd(9 / mps)), clock = Math.max(3, odd(7.6 / mps)), bel = Math.max(3, odd(6.4 / mps)), lan = Math.max(1, odd(2.6 / mps));
        const T = { cxs, czs, shaft, clock, bel, lan, mps, offX, offZ,
          shaftY: [0, 24.0], ledge0Y: [23.4, 24.0], clockY: [24.0, 30.0], ledge1Y: [29.4, 30.0], belfry1Y: [30.0, 35.4], ledge2Y: [34.8, 35.4],
          belfry2Y: [35.4, 40.6], ledge3Y: [40.0, 40.6], domeY: [40.6, 43.8], lanternY: [43.8, 46.6], capY: [46.6, 47.8], ballY: [47.8, 48.6] };
        G.tower = T;
        const box = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const sx = Math.floor((x + offX) / mps), sz = Math.floor((z + offZ) / mps); return Math.abs(sx - cxs) <= half && Math.abs(sz - czs) <= half; };
        const octRing = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const dx = Math.abs(Math.floor((x + offX) / mps) - cxs), dz = Math.abs(Math.floor((z + offZ) / mps) - czs); return Math.max(dx, dz) === half && !(dx === half && dz === half); };
        const cx = (cxs + 0.5) * mps - offX, cz = (czs + 0.5) * mps - offZ;
        return [
          box((shaft - 1) / 2, T.shaftY[0], T.shaftY[1]),
          box((shaft - 1) / 2 + 1, T.ledge0Y[0], T.ledge0Y[1]),
          box((clock - 1) / 2, T.clockY[0], T.clockY[1]),
          box((clock - 1) / 2 + 1, T.ledge1Y[0], T.ledge1Y[1]),
          octRing((bel - 1) / 2, T.belfry1Y[0], T.belfry1Y[1]),
          box((bel - 1) / 2 + 1, T.ledge2Y[0], T.ledge2Y[1]),
          octRing(Math.max(1, (bel - 1) / 2 - (bel >= 5 ? 1 : 0)), T.belfry2Y[0], T.belfry2Y[1]),
          box((bel - 1) / 2, T.ledge3Y[0], T.ledge3Y[1]),
          dome({ cx, cz, y0: T.domeY[0], r: (bel * mps) / 2 }),
          box((lan - 1) / 2, T.lanternY[0], T.lanternY[1]),
          box((lan - 1) / 2, T.capY[0], T.capY[1]),
          cylinder({ cx, cz, r: mps * 0.45, y0: T.ballY[0], height: T.ballY[1] - T.ballY[0] })
        ];
      },
      build(grid) {
        const G = BUILDINGS.lowell.geom, ox = G.ox, oz = G.oz, BW = 104, BD = 86, t = 13;
        const ring = (x0, z0, w, d, th, y0, h) => subtract(prism({ footprint: rect(x0, z0, w, d), y0, height: h }), prism({ footprint: rect(x0 + th, z0 + th, w - 2 * th, d - 2 * th), y0, height: h }));
        const hip = (cx, cz, w0, d0, h) => frustum({ cx, cz, y0: 14.4, height: h, w0, w1: w0 <= d0 ? Math.max(1, w0 - 1.5 * h) : w0, d0, d1: d0 < w0 ? Math.max(1, d0 - 1.5 * h) : d0 });
        const chimneys = [];
        for (let x = ox + 7; x < ox + BW - 3; x += 12) { chimneys.push(prism({ footprint: rect(x, oz + 5, 1.8, 1.8), y0: 14, height: 8 })); chimneys.push(prism({ footprint: rect(x, oz + BD - 6.8, 1.8, 1.8), y0: 14, height: 8 })); }
        for (let z = oz + 19; z < oz + BD - 15; z += 12) { chimneys.push(prism({ footprint: rect(ox + 5, z, 1.8, 1.8), y0: 14, height: 8 })); chimneys.push(prism({ footprint: rect(ox + BW - 6.8, z, 1.8, 1.8), y0: 14, height: 8 })); }
        const parts = [
          ring(ox, oz, BW, BD, t, 0, 14.4),                                              // four ranges around the main court
          prism({ footprint: rect(ox + 69, oz + t, 4, BD - 2 * t), y0: 0, height: 14.4 }),  // cross range separating the east court
          hip(ox + BW / 2, oz + t / 2, BW, t, 5.1), hip(ox + BW / 2, oz + BD - t / 2, BW, t, 5.1),
          hip(ox + t / 2, oz + BD / 2, t, BD, 5.1), hip(ox + BW - t / 2, oz + BD / 2, t, BD, 5.1),
          frustum({ cx: ox + 71, cz: oz + BD / 2, y0: 14.4, height: 3.6, w0: 4, w1: 1, d0: BD - 2 * t, d1: BD - 2 * t }),
          ...chimneys,
          ...BUILDINGS.lowell.towerStages(grid)
        ];
        return union(...parts);
      }
    },

    patneff: {
      name: "Pat Neff Hall", city: "Baylor University, Waco",
      // 0.1: plain storey courses. 0.2 (Baker Library study): white-framed window bays between brick piers,
      // white string course and plinth, dark blue roof with skylights, lattice balustrade, light blue pediment face.
      scheme: { wall: 320, glass: 47, trim: 15, roof: 272, base: 72, plinth: 15, storeyM: 4.3, glassRatio: 0.34,
        bays: { pier: 2, window: 2 }, frame: 15, balustrade: [{ y0: 13.0, y1: 14.6 }, { y0: 22.4, y1: 23.2 }],
        // 0.3 (design notes): pronounced ledges, recessed bays, corner pilasters, height exaggeration, landscape
        verticalScale: 1.3, quoins: true, recessBays: { below: 13.2 },
        ledges: [{ y0: 13.2, y1: 14.4, out: 1, region: (mx, mz, h) => mz >= BUILDINGS.patneff.geom.oz && mx >= BUILDINGS.patneff.geom.ox && mx <= BUILDINGS.patneff.geom.ox + 60.2 },
                 { y0: 0, y1: 1.2, out: 1, region: (mx, mz, h) => mz >= BUILDINGS.patneff.geom.oz - 0.5 }],
        spire: { color: 297, rounds: 2 },                       // 0.3 spire kit on the tower collar: gold round bricks, cone, bar finial
        landscape: { lawn: 288, path: 19, foliage: 288, foliage2: 2,
          lawns: [[0, 0, 33, 16.5], [43, 0, 76, 16.5], [0, 40.5, 76, 48]], paths: [[33, 0, 43, 16.5]],
          trees: [[5, 6], [12, 4], [22, 7], [54, 7], [64, 4], [71, 6], [4, 44], [20, 45], [56, 45], [72, 44]] },
        override(mx, mz, h, color, i) { const B = BUILDINGS.patneff, G = B.geom; const mat = B.material(mx, mz, h);
          const portico = mz < G.oz || mx < G.ox || mx > G.ox + 60.2;
          if (!i.v3) {                                                                            // model 0.1 look: grey roof, plain courses
            if (h >= G.corniceY0 || portico) return mat;
            if (i.role === "roof") return 72; if (i.role === "glass") return 47; if (i.role === "plinth") return 19; return color; }
          if (portico && h >= 14.4 && h < 20.0 && i.side && mz < G.oz - 3.8) return 212;      // pediment tympanum (Bright Light Blue) on the front face
          if (portico || (h >= 14.4 + 3.2 && h < 22.4 && i.role !== "roof") || h >= 22.4) return mat;   // porticos, tower, dome keep their materials
          if (i.role === "roof") {                                                               // skylights on the hipped wing roofs
            for (const [x0, x1] of [[G.ox + 4, G.ox + 11], [G.ox + 50, G.ox + 57]]) if (mx > x0 && mx < x1 && Math.abs(mz - (G.oz + 10.5)) < 3.0 && h > 16.5) return 41;
            return color; }
          if (i.role === "glass") return 47; if (i.role === "frame") return 15; if (i.role === "plinth") return 15;
          if (h > 12.4 && h < 13.2 && i.side) return 15;                                          // white string course under the cornice
          return color; } },
      site: { width: 76, depth: 48, height: 46.5 },
      // Red brick body on a stone base, limestone cornice, porticos and tower; gold dome and lantern cap.
      facade(b, ctx) {
        const [mx, mz] = ctx.toM(b.x, b.z), my = (b.plate + 0.5) * ctx.metersPerPlate;
        return BUILDINGS.patneff.material(mx, mz, my);
      },
      material(mx, mz, my) {
        const G = BUILDINGS.patneff.geom;
        const T = G.tower;
        if (T && my >= T.belfryY[0] && my < T.belfryY[1]) {                    // belfry: alternate white columns and glass around the ring
          const [dx, dz] = BUILDINGS.patneff.towerCell(mx, mz); return ((dx + dz) % 2 === 0) ? 15 : 47; }
        if (T && my >= T.drumY[0] && my < T.drumY[1]) {                        // drum: white with a glass slit on each face
          const [dx, dz] = BUILDINGS.patneff.towerCell(mx, mz); return (dx === 0 || dz === 0) && Math.max(Math.abs(dx), Math.abs(dz)) === (T.drum - 1) / 2 && T.drum >= 3 ? 47 : 15; }
        if (T && my >= T.collarY[0]) return 297;                                // gold collar, spire and finial
        if (my >= G.corniceY0 && my < 14.4 && G.fp && [[1.5, 0], [-1.5, 0], [0, 1.5], [0, -1.5]].every(([dx, dz]) => inPoly(mx + dx, mz + dz, G.fp))
            && !(Math.abs(mx - (G.ox + 30.6)) < 6.8 && Math.abs(mz - (G.oz + 10.5)) < 6.8)) return 72;   // flat roof behind the parapet
        if (my >= G.corniceY0) return 15;                                      // limestone above the cornice: tower, pediments
        const inPortico = (mz < G.oz || mx < G.ox || mx > G.ox + 60.2);        // porticos stand outside the wall line
        if (inPortico) return 15;
        if (my < 1.2) return 19;                                               // stone base course
        return 320;                                                            // dark red brick
      },
      geom: { ox: 8, oz: 18, corniceY0: 13.2 },
      // Round bricks only for the octagonal belfry, dome, lantern and the columns.
      rounded(mx, mz, my) {
        const G = BUILDINGS.patneff.geom;
        const T = G.tower;
        if (T && my >= T.belfryY[0] && my < T.belfryY[1]) { const [dx, dz] = BUILDINGS.patneff.towerCell(mx, mz); return (dx + dz) % 2 === 0; }   // belfry columns only
        if (T && ((my >= T.drumY[0] && my < T.drumY[1]) || my >= T.spireY[0])) return true;                                                        // drum, spire, finial
        return (my < 9 && (mx < G.ox || mx > G.ox + 60.2)) || (my < 10 && mz < G.oz);   // portico columns only, not the entablatures
      },
      build(grid) {
        // Footprint from OpenStreetMap (way 30655426), rotated to its long axis: 60.2 x 21.1 m, end
        // pavilions projecting ~2.4 m on both faces. Three brick storeys (~13 m) under a limestone
        // cornice; central six-column pedimented portico; four-column porticos on each end pavilion;
        // square tower stage, octagonal belfry, gold dome and lantern to ~40 m. Heights estimated from photographs.
        const G = BUILDINGS.patneff.geom, ox = G.ox, oz = G.oz;
        const fp = [[1.6, 21.1], [1.6, 17.3], [0, 17.3], [0.1, 4.3], [1.7, 4.3], [1.7, 0], [14.3, 0], [14.3, 2.4], [46.9, 2.3], [46.9, 0], [58.1, 0],
          [58.1, 5], [60.2, 5], [60.1, 16.8], [57.9, 16.8], [57.9, 21.1], [46.8, 21.1], [46.8, 18.9], [14.4, 18.9], [14.4, 21.1]].map(([x, z]) => [x + ox, z + oz]);
        G.fp = fp;
        const cx = ox + 30.6, cz = oz + 10.5;
        const parts = [
          prism({ footprint: fp, y0: 0, height: 14.4 }),                                            // body + cornice
          // front portico: entablature, pediment (gable prism), six columns
          prism({ footprint: rect(ox + 18, oz - 5.2, 25, 7.8), y0: 10, height: 4.4 }),   // runs back to the recessed wall
          frustum({ cx: ox + 30.5, cz: oz - 2.5, y0: 14.4, height: 5.6, w0: 25, w1: 0.6, d0: 5.4, d1: 5.4 }),   // steeper pediment
          ...[0, 1, 2, 3, 4, 5].map(i => cylinder({ cx: ox + 18.9 + i * 4.65, cz: oz - 2.6, r: 0.75, y0: 0, height: 10 })),
          // entrance steps: three risers stepping out in front of the portico
          prism({ footprint: rect(ox + 20, oz - 7.2, 21, 2.0), y0: 0, height: 0.45 }),
          prism({ footprint: rect(ox + 21, oz - 6.4, 19, 1.2), y0: 0, height: 0.9 }),
          prism({ footprint: rect(ox + 22, oz - 5.6, 17, 0.5), y0: 0, height: 1.35 }),
          // end porticos on the pavilions
          prism({ footprint: rect(ox - 5, oz + 4.5, 5.2, 12), y0: 9, height: 4 }),
          frustum({ cx: ox - 2.4, cz: oz + 10.5, y0: 13, height: 3, w0: 5.2, w1: 5.2, d0: 12, d1: 0.6 }),
          ...[0, 1, 2, 3].map(i => cylinder({ cx: ox - 2.6, cz: oz + 5.5 + i * 3.4, r: 0.7, y0: 0, height: 9 })),
          prism({ footprint: rect(ox + 60, oz + 4.5, 5.2, 12), y0: 9, height: 4 }),
          frustum({ cx: ox + 62.6, cz: oz + 10.5, y0: 13, height: 3, w0: 5.2, w1: 5.2, d0: 12, d1: 0.6 }),
          ...[0, 1, 2, 3].map(i => cylinder({ cx: ox + 62.8, cz: oz + 5.5 + i * 3.4, r: 0.7, y0: 0, height: 9 })),
          // hipped roofs on the wings (compiled into cheese slopes by the slope pass)
          frustum({ cx: ox + 7.2, cz, y0: 14.4, height: 3.0, w0: 14.3, w1: 7, d0: 21.1, d1: 13 }),
          frustum({ cx: ox + 53.5, cz, y0: 14.4, height: 3.0, w0: 13.3, w1: 6.5, d0: 21.1, d1: 13 }),
          // tower (Baker Library spire study): stages snapped to whole studs so rings and ledges come out clean.
          // square stage -> ledge + balustrade -> octagonal colonnaded belfry -> ledge -> round drum with slits
          // -> gold collar -> tall gold spire -> finial.  T is filled in by towerStages() below.
          ...BUILDINGS.patneff.towerStages(grid)
        ];
        return union(...parts);
      },
      towerStages(grid) {
        const G = BUILDINGS.patneff.geom, mps = grid ? grid.metersPerStud : 1.2, offX = grid ? grid.offX : 0, offZ = grid ? grid.offZ : 0;
        const cxs = Math.round((G.ox + 30.6 + offX) / mps - 0.5), czs = Math.round((G.oz + 10.5 + offZ) / mps - 0.5);   // stud indices of the tower centre
        const cell = (sx, sz) => [(sx + 0.5) * mps - offX, (sz + 0.5) * mps - offZ];
        const odd = n => Math.max(1, 2 * Math.round((n - 1) / 2) + 1);
        const sq = odd(13 / mps), bel = Math.max(3, odd(10.5 / mps)), drum = Math.max(1, odd(5.5 / mps));
        const T = { cxs, czs, sq, bel, drum, mps, offX, offZ,
          squareY: [14.4, 23.0], ledge1Y: [22.4, 23.0], belfryY: [23.0, 30.5], ledge2Y: [30.5, 31.1], drumY: [31.1, 35.3], collarY: [35.3, 35.9], spireY: [35.9, 44.5], finialY: [44.5, 46.0] };
        G.tower = T;
        const studBox = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const sx = Math.floor((x + offX) / mps), sz = Math.floor((z + offZ) / mps); return Math.abs(sx - cxs) <= half && Math.abs(sz - czs) <= half; };
        const ring = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const dx = Math.abs(Math.floor((x + offX) / mps) - cxs), dz = Math.abs(Math.floor((z + offZ) / mps) - czs); return Math.max(dx, dz) === half && !(dx === half && dz === half); };
        const [cx, cz] = cell(cxs, czs);
        const spireW = drum * mps;
        return [
          studBox((sq - 1) / 2, T.squareY[0], T.squareY[1]),                     // square stage
          studBox((sq - 1) / 2 + 1, T.ledge1Y[0], T.ledge1Y[1]),                 // cornice ledge, one stud out
          ring((bel - 1) / 2, T.belfryY[0], T.belfryY[1]),                       // octagonal belfry ring (corners cut)
          studBox((bel - 1) / 2 + 1, T.ledge2Y[0], T.ledge2Y[1]),                // belfry cornice
          studBox((drum - 1) / 2, T.drumY[0], T.drumY[1]),                       // round drum (corners rounded by the round pass)
          studBox((drum - 1) / 2 + 1, T.collarY[0], T.collarY[1])                // gold collar; the spire kit (round bricks, cone, bar) is added by the compiler
        ];
      },
      towerCell(mx, mz) {                                                         // stud offsets from the tower centre
        const T = BUILDINGS.patneff.geom.tower; if (!T) return null;
        return [Math.floor((mx + T.offX) / T.mps) - T.cxs, Math.floor((mz + T.offZ) / T.mps) - T.czs];
      },
      _unusedTail() { return []; }
    }
  };

  // Palettes. "signature" uses each building's own facade; the others are shared.
  // All codes are LDraw colours that exist for the basic bricks in the catalogue.
  const PALETTES = {
    signature:  { name: "Signature (true to the building)", paint: (B, ctx) => b => B.facade(b, ctx) },
    monochrome: { name: "Architecture white", paint: (B, ctx) => b => (b.layer === 0 ? 0 : 15) },
    dusk:       { name: "Dusk gradient", paint: (B, ctx) => b => {            // Dark Red -> Red -> Orange -> Yellow
      const t = b.layer / ctx.layers; return t < 0.3 ? 320 : t < 0.55 ? 4 : t < 0.8 ? 25 : 14; } },
    ocean:      { name: "Ocean gradient", paint: (B, ctx) => b => {            // Dark Blue -> Blue -> Medium Blue -> White
      const t = b.layer / ctx.layers; return t < 0.3 ? 272 : t < 0.6 ? 1 : t < 0.85 ? 73 : 15; } },
    study:      { name: "Structural study", paint: (B, ctx) => b => (b.layer % 2 ? 14 : 4) }
  };

  // ---------------------------------------------------------------------------
  // Compiler. Samples the program at plate resolution, then builds bottom-up:
  //   1. the top plate of every column becomes a TILE (smooth roofs and terraces)
  //   2. columns with three free plates and more above become BRICKS
  //   3. everything else becomes PLATES (real 1/3-brick vertical resolution)
  //   4. one-stud steps of 3 plates get 45-degree slopes, 2-plate steps get cheese slopes
  //   5. cells inside a `spine` region become Technic bricks joined by pins
  //   6. convex corners of `rounded` buildings become 1x1 round bricks
  // ---------------------------------------------------------------------------
  const K = (x, z) => `${x},${z}`;

  // version "0": the original compiler. version "0.1": adds the techniques mined from official
  // sets (docs/TECHNIQUES.md): tiled ground plane, storey courses with glass on facades, plates
  // where facade courses change, trim bands at cornices, roof colour, round-plate column caps.
  // version 0.3: + symmetry option, ledges, recessed bays, quoins, vertical exaggeration, landscape (docs/DESIGN-NOTES.md)
  // Envelope sampling shared by compile() (models 0..0.3) and the composition compiler
  // (src/compose.js, model 1.0). Returns the per-plate cell sets env[p] with the 0.3 modifiers
  // (symmetry, ledges, vertical exaggeration) applied, plus the grid and scheme the caller needs.
  function sampleEnvelope(buildingKey, metersPerStud, version, extra) {
    const B = BUILDINGS[buildingKey];
    if (!B) throw new Error(`Unknown building: ${buildingKey}`);
    extra = extra || {};
    const VN = version === undefined ? 0.3 : parseFloat(version);
    const v2 = VN >= 0.1, v3 = VN >= 0.2, v4 = VN >= 0.3;
    const S0 = B.scheme || {};
    const vs = v4 && S0.verticalScale ? S0.verticalScale : 1;  // exaggerate height (microscale sets do)
    const metersPerPlate = metersPerStud * 0.4;               // 3.2 mm / 8 mm
    const metersPerBrick = metersPerPlate * 3;
    const margin = v2 ? 2 : 1;
    const G = v2 ? 1 : 0;                                     // ground plates under the building
    const W = Math.ceil(B.site.width / metersPerStud) + 2 * margin;
    const D = Math.ceil(B.site.depth / metersPerStud) + 2 * margin;
    const NP = Math.ceil(B.site.height * vs / metersPerPlate) + G;
    const gridInfo = { metersPerStud, metersPerPlate: metersPerPlate / vs, offX: (W * metersPerStud - B.site.width) / 2, offZ: (D * metersPerStud - B.site.depth) / 2, version: VN };
    const solid = B.build(gridInfo);                          // programs may snap features to the stud grid
    const hOf = p => (p - G) * metersPerPlate / vs;           // building height in real metres at plate p
    const symmetry = v4 && !!extra.symmetry;
    const mirrorX = k => { const [x, z] = k.split(",").map(Number); return K(W - 1 - x, z); };
    const offX = (W * metersPerStud - B.site.width) / 2, offZ = (D * metersPerStud - B.site.depth) / 2;
    const toM = (sx, sz) => [(sx + 0.5) * metersPerStud - offX, (sz + 0.5) * metersPerStud - offZ];

    // 0. envelope per plate layer (plate 0 is the ground slab in version 0.1)
    const env = [];
    for (let p = 0; p < NP; p++) {
      const cells = new Set();
      if (p < G) { for (let sx = 0; sx < W; sx++) for (let sz = 0; sz < D; sz++) cells.add(K(sx, sz)); env.push(cells); continue; }
      const y = (p - G + 0.5) * metersPerPlate / vs;
      for (let sx = 0; sx < W; sx++) for (let sz = 0; sz < D; sz++) { const [mx, mz] = toM(sx, sz); if (solid(mx, mz, y)) cells.add(K(sx, sz)); }
      env.push(cells);
    }
    // 0.3 envelope modifiers: symmetry (mirror union), ledges (dilated courses), recessed window bays.
    if (symmetry) for (let p = G; p < NP; p++) for (const k of [...env[p]]) env[p].add(mirrorX(k));
    if (v4 && S0.ledges) {
      for (let p = G; p < NP; p++) {
        const h = hOf(p) + 0.5 * metersPerPlate / vs;          // plate centre, as the solid is sampled (a band ending at the mass top ends with it)
        for (const L of S0.ledges) {
          if (h < L.y0 || h >= L.y1) continue;
          let frontier = [...env[p]].filter(k => { const [x, z] = k.split(",").map(Number); const [mx, mz] = toM(x, z); return !L.region || L.region(mx, mz, h); });
          for (let step = 0; step < (L.out || 1); step++) {
            const next = [];
            for (const k of frontier) { const [x, z] = k.split(",").map(Number); for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const n = K(x + dx, z + dz); if (x + dx >= 0 && x + dx < W && z + dz >= 0 && z + dz < D && !env[p].has(n)) { env[p].add(n); next.push(n); } } }
            frontier = next;
          }
        }
      }
    }
    const has = (p, k) => p >= 0 && p < NP && env[p].has(k);
    const topOf = new Map();                                  // column -> highest plate index
    for (let p = 0; p < NP; p++) for (const k of env[p]) topOf.set(k, p);

    // Version 0.1 scheme paint: base / wall / trim / roof / glass by role, from the mined rules.
    const S = Object.assign({ wall: 15, trim: 71, roof: 72, base: 72, plinth: null, glass: null, storeyM: 4, glassRatio: 0.5, override: null,
      bays: null, frame: 15, balustrade: null, quoins: false, landscape: null, recessBays: false, ledges: null, verticalScale: 1 }, B.scheme || {});
    return { B, building: B, buildingKey, VN, v2, v3, v4, S0, vs, metersPerPlate, metersPerBrick, margin, G, W, D, NP, gridInfo, solid, hOf, symmetry, mirrorX, offX, offZ, toM, env, has, topOf, S, scheme: S, metersPerStud };
  }

  function compile(buildingKey, metersPerStud, palette, version, extra) {
    const E = sampleEnvelope(buildingKey, metersPerStud, version, extra);
    const { B, v2, v3, v4, S0, vs, metersPerPlate, metersPerBrick, G, W, D, NP, symmetry, offX, offZ, toM, env, has, topOf, S, hOf } = E;
    const ctx = { layers: Math.ceil(NP / 3), plates: NP, metersPerStud, metersPerBrick, metersPerPlate, toM, groundPlates: G,
      podiumLayers: Math.max(1, Math.round(12 / metersPerBrick)),
      diagPeriod: Math.max(6, Math.round(48 / metersPerStud)), bandEvery: Math.max(3, Math.round(60 / metersPerBrick)) };
    const balBands = S.balustrade ? (Array.isArray(S.balustrade) ? S.balustrade : [S.balustrade]) : [];
    const LS = v4 && S.landscape ? S.landscape : null;
    const inRects = (mx, mz, rects) => (rects || []).some(([x0, z0, x1, z1]) => mx >= x0 && mx < x1 && mz >= z0 && mz < z1);
    const bayCoord = (dir, x, z) => { const along = dir && dir[0] !== 0 ? z : x; if (symmetry && dir && dir[0] === 0) return Math.round(Math.abs(x - (W - 1) / 2) - 0.5); return along; };
    const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    const exposedAt = (p, x, z) => DIRS.some(([dx, dz]) => !has(p, K(x + dx, z + dz)));
    const missingDir = (p, x, z) => DIRS.find(([dx, dz]) => !has(p, K(x + dx, z + dz))) || null;
    const paintV2 = cell => {
      const { x, z, plate: p } = cell; const k = K(x, z);
      if (p < G) { if (LS) { const [mx, mz] = toM(x, z); if (inRects(mx, mz, LS.paths)) return LS.path || 19; if (inRects(mx, mz, LS.lawns)) return LS.lawn || 288; } return S.base; }
      if (cell.interior) return S.wall;
      const top = topOf.get(k), h = hOf(p);
      const side = exposedAt(p, x, z), isTop = p === top;
      let color = S.wall, role = "wall";
      if (isTop) {
        const facadeEdge = side && DIRS.some(([dx, dz]) => !has(p, K(x + dx, z + dz)) && !has(p - 3, K(x + dx, z + dz)) && !has(p - 4, K(x + dx, z + dz)));   // a wall continues a brick below; hip steps do not
        color = facadeEdge ? S.trim : S.roof; role = facadeEdge ? "parapet" : "roof";
      }
      else if (top - p <= 2 && side) { color = S.trim; role = "cornice"; }
      else if (side && S.glass && h > S.storeyM * 0.6) {
        const frac = (h % S.storeyM) / S.storeyM;
        if (v3 && S.bays) {                                    // vertical window bays between piers, framed top and bottom
          const dir = missingDir(p, x, z), along = bayCoord(dir, x, z), period = S.bays.pier + S.bays.window;
          const inBay = ((along % period) + period) % period >= S.bays.pier;
          if (inBay) { if (frac > 0.84) { color = S.frame; role = "frame"; } else { color = S.glass; role = "glass"; } }
        } else if (frac < S.glassRatio) { color = S.glass; role = "glass"; }
      }
      if (S.plinth !== null && h < 0.9 && side && !isTop) { color = S.plinth; role = "plinth"; }
      if (v4 && S.quoins && side && !isTop && role !== "cornice") {                       // white corner pilasters
        const miss = DIRS.filter(([dx, dz]) => !has(p, K(x + dx, z + dz)));
        if (miss.some(d => d[0] !== 0) && miss.some(d => d[1] !== 0)) { color = S.trim; role = "quoin"; }
      }
      if (S.override) { const [mx, mz] = toM(x, z); const o = S.override(mx, mz, h, color, { role, side, isTop, x, z, plate: p - G, layer: Math.floor((p - G) / 3), v3, v4 }); if (o !== undefined) return o; }
      return color;
    };
    const paint = (v2 && palette === "signature") ? paintV2 : (PALETTES[palette] || PALETTES.signature).paint(B, ctx);
    if (v4 && S.recessBays && S.bays && paint === paintV2) {
      for (let p = G; p < NP; p++) {
        const remove = [];
        for (const k of env[p]) {
          const [x, z] = k.split(",").map(Number);
          if (!exposedAt(p, x, z) || p === topOf.get(k)) continue;
          if (S.recessBays.below !== undefined && hOf(p) >= S.recessBays.below) continue;
          if (paintV2({ x, z, plate: p, interior: false }) !== S.glass) continue;
          const dir = missingDir(p, x, z); const behind = K(x - dir[0], z - dir[1]);
          if (env[p].has(behind) && has(p - 1, k) && has(p + 1, k)) remove.push(k);
        }
        for (const k of remove) env[p].delete(k);
      }
    }
    const paintCache = new Map();
    const paintAt = (k, q) => { const ck = `${k},${q}`; if (paintCache.has(ck)) return paintCache.get(ck); const [x, z] = k.split(",").map(Number); const v = paint({ x, z, plate: q, layer: Math.floor(q / 3), interior: false }); paintCache.set(ck, v); return v; };
    // A brick may span three plates only if every exposed cell keeps one colour across them.
    const courseUniform = (k, p) => { if (!v2) return true; const [x, z] = k.split(",").map(Number); if (![p, p + 1, p + 2].some(q => exposedAt(q, x, z))) return true; const c0 = paintAt(k, p); return paintAt(k, p + 1) === c0 && paintAt(k, p + 2) === c0; };

    // Overhang anchoring. Cells that appear at plate q with nothing below them can only be
    // built as part of a plate that also covers supported cells at q. Those neighbours (up to
    // 4 studs inward) must therefore not be swallowed by a brick starting at q-1 or q-2.
    const anchorAt = [], thinAt = [];
    for (let q = 1; q < NP; q++) {
      const over = [...env[q]].filter(k => !env[q - 1].has(k));
      if (!over.length) continue;
      let frontier = new Set(over); const zone = new Set();
      for (let step = 0; step < 4; step++) {
        const next = new Set();
        for (const k of frontier) { const [x, z] = k.split(",").map(Number);
          for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const n = K(x + dx, z + dz); if (env[q].has(n) && !zone.has(n) && !frontier.has(n)) { next.add(n); zone.add(n); } } }
        frontier = next;
      }
      anchorAt[q] = zone;
      // A thin overhang (fewer than 3 plates with more above) cannot be bridged by bricks in the
      // brick pass, so its anchor cells must also stay free in its own layer for the plate pass.
      const thick = over.filter(k => has(q + 1, k) && has(q + 2, k) && has(q + 3, k)).length;
      thinAt[q] = thick < over.length * 0.5;
    }
    const anchorBlocked = (k, p) => (thinAt[p] && anchorAt[p] && anchorAt[p].has(k)) || (anchorAt[p + 1] && anchorAt[p + 1].has(k)) || (anchorAt[p + 2] && anchorAt[p + 2].has(k));

    // 4a. slope planning (geometry only). A column n whose top is `rise` plates below an
    // adjacent column c gets a slope on top, facing away from c. Only one-stud steps.
    const slopes = new Map();                                 // column key -> {rise, dir:[dx,dz]}
    for (const [k, tn] of topOf) {
      const [x, z] = k.split(",").map(Number);
      for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const c = K(x + dx, z + dz), tc = topOf.get(c);
        if (tc === undefined) continue;
        const rise = tc - tn;
        if ((rise === 3 || rise === 2) && !has(tn + rise, K(x - dx, z - dz))) { slopes.set(k, { rise, dir: [-dx, -dz] }); break; }
      }
    }
    // Slopes cannot sit on tiles, so their host column keeps studs on top.
    const keepStuds = new Set(slopes.keys());
    // Balustrade (0.2): roof-edge cells within the given height band carry a lattice fence, so they keep studs too.
    const balEdge = new Set();
    if (v3 && balBands.length) {
      for (const [k, t] of topOf) {
        const [x, z] = k.split(",").map(Number); const h = hOf(t);
        if (balBands.some(b => h >= b.y0 && h <= b.y1) && exposedAt(t, x, z) && !slopes.has(k)) { balEdge.add(k); keepStuds.add(k); }
      }
    }
    // Spire kit cell (tower centre) keeps studs so the kit can stand on the collar.
    const spireCell = (v4 && S.spire && B.geom && B.geom.tower) ? K(B.geom.tower.cxs, B.geom.tower.czs) : null;
    if (spireCell) keepStuds.add(spireCell);
    // Landscape trees stand on the ground plane: their cells keep studs.
    const treeCells = [];
    if (LS && LS.trees) for (const [mx, mz] of LS.trees) {
      const sx = Math.round((mx + offX) / metersPerStud - 0.5), sz = Math.round((mz + offZ) / metersPerStud - 0.5); const k = K(sx, sz);
      if (sx >= 0 && sx < W && sz >= 0 && sz < D && !has(G, k)) { treeCells.push(k); keepStuds.add(k); }
    }

    // 5a. spine regions -> plate ranges + cells + axis
    // Each spine occupies exactly one brick layer starting at p0; ordinary bricks may not
    // intrude into that layer so the Technic pass finds its cells free.
    const spines = (B.spines || []).map(s => ({ axis: s.axis, p0: Math.round(s.y0 * vs / metersPerPlate) + G,
      inside: (sx, sz) => { const [mx, mz] = toM(sx, sz); return inPoly(mx, mz, s.footprint); } }));
    const spineBlocked = (k, p) => { const [x, z] = k.split(",").map(Number);
      return spines.some(s => p !== s.p0 && p + 2 >= s.p0 && p < s.p0 + 3 && s.inside(x, z)); };

    // 6a. rounded corners: convex exterior corner cells (two adjacent outward neighbours empty)
    const roundCells = p => {
      const out = new Set(); if (!B.rounded) return out;
      for (const k of env[p]) { const [x, z] = k.split(",").map(Number);
        if (typeof B.rounded === "function") { const [mx, mz] = toM(x, z); if (!B.rounded(mx, mz, hOf(p) + 0.5 * metersPerPlate / vs)) continue; }
        const e = d => !env[p].has(K(x + d[0], z + d[1]));
        if ((e([1, 0]) || e([-1, 0])) && (e([0, 1]) || e([0, -1]))) out.add(k); }
      return out;
    };

    const bricks = [];
    let dropped = 0;
    const filled = new Set();                                 // "x,z,p" cells already covered by taller parts
    let support = new Set();                                  // studded cells at p-1
    const studdedAt = [];                                     // per plate: cells whose top offers studs at p+1
    const place = (parts, p) => {
      for (const b of parts) {
        bricks.push(b);
        for (let dx = 0; dx < b.w; dx++) for (let dz = 0; dz < b.d; dz++) for (let q = p; q < p + b.h; q++) filled.add(`${b.x + dx},${b.z + dz},${q}`);
        const studs = (C.PARTS[b.partId] || {}).top !== "none";
        for (let dx = 0; dx < b.w; dx++) for (let dz = 0; dz < b.d; dz++) (studdedAt[p + b.h] = studdedAt[p + b.h] || new Set()).add(studs ? K(b.x + dx, b.z + dz) : "-");
      }
    };

    for (let p = 0; p < NP; p++) {
      support = studdedAt[p] || new Set();
      const free = new Set([...env[p]].filter(k => !filled.has(`${k},${p}`)));
      let intended = free.size;

      // 6. rounded corners (brick-height, need 3 free plates)
      const rounds = new Set([...roundCells(p)].filter(k => free.has(k) && has(p + 1, k) && has(p + 2, k) && !filled.has(`${k},${p + 1}`) && !filled.has(`${k},${p + 2}`) && !anchorBlocked(k, p) && !spineBlocked(k, p)));
      // An unsupported corner (flare) must stay free to join a longer part, so its neighbours are not rounded either.
      for (const k of [...rounds]) if (p > 0 && !support.has(k)) { const [x, z] = k.split(",").map(Number); rounds.delete(k); for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) rounds.delete(K(x + dx, z + dz)); }
      const roundParts = [];
      for (const k of rounds) { const [x, z] = k.split(",").map(Number); if (p === 0 || support.has(k)) { roundParts.push({ id: `R${p}-${k}`, partId: "3062b", partName: C.PARTS["3062b"].name, x, y: p, z, w: 1, d: 1, h: 3, rotated: false, color: paint({ x, z, plate: p, layer: Math.floor(p / 3), interior: false }) }); free.delete(k); } }
      place(roundParts, p);

      // 5. technic spine cells (brick-height)
      for (const s of spines) {
        if (p !== s.p0) continue;
        const cells = new Set([...free].filter(k => { const [x, z] = k.split(",").map(Number); return s.inside(x, z) && has(p + 1, k) && has(p + 2, k) && !filled.has(`${k},${p + 1}`) && !filled.has(`${k},${p + 2}`); }));
        const parts = C.tileCells(cells, p, "technic", paint, support, { axis: s.axis });
        for (const b of parts) b.spine = s.axis;
        place(parts, p);
        for (const b of parts) for (const [dx, dz] of C.cellsOf(b)) free.delete(K(dx, dz));
        // pins between technic bricks that touch end-to-end along the axis
        for (const a of parts) for (const b of parts) {
          if (a === b) continue;
          const endToEnd = s.axis === "x" ? (a.x + a.w === b.x && a.z === b.z && a.d === b.d) : (a.z + a.d === b.z && a.x === b.x && a.w === b.w);
          if (endToEnd) bricks.push({ id: `PIN${p}-${a.id}`, partId: "2780", partName: C.PARTS["2780"].name, x: b.x, y: p, z: b.z, w: 0, d: 0, h: 0, color: 0,
            axis: s.axis, px: s.axis === "x" ? b.x : b.x + 0.5, py: p + 1.5, pz: s.axis === "x" ? b.z + 0.5 : b.z });
        }
      }

      // 1. tiles: top of column, not hosting a slope
      const tops = new Set([...free].filter(k => !has(p + 1, k) && !keepStuds.has(k) && !(anchorAt[p] && anchorAt[p].has(k))));   // anchor cells stay plates so overhangs can bridge from them
      if (v2 && B.rounded) {                                   // 1a. round-plate caps on column tops
        const capCells = roundCells(p);
        const caps = [];
        for (const k of tops) if (capCells.has(k) && support.has(k)) { const [x, z] = k.split(",").map(Number); caps.push({ id: `C${p}-${k}`, partId: "6141", partName: C.PARTS["6141"].name, x, y: p, z, w: 1, d: 1, h: 1, rotated: false, color: paint({ x, z, plate: p, layer: Math.floor(p / 3), interior: false }) }); tops.delete(k); free.delete(k); }
        place(caps, p);
      }
      const tileParts = C.tileCells(tops, p, "tile", paint, support, { allExposed: true });
      place(tileParts, p);
      for (const b of tileParts) for (const [x, z] of C.cellsOf(b)) free.delete(K(x, z));

      // 2. bricks: three free plates here and something above them
      const brickable = new Set([...free].filter(k => has(p + 1, k) && has(p + 2, k) && has(p + 3, k) && !filled.has(`${k},${p + 1}`) && !filled.has(`${k},${p + 2}`) && !spineBlocked(k, p) && !anchorBlocked(k, p) && courseUniform(k, p)));
      const brickParts = C.tileCells(brickable, p, "brick", paint, support);
      place(brickParts, p);
      for (const b of brickParts) for (const [x, z] of C.cellsOf(b)) free.delete(K(x, z));

      // 3. plates for the rest
      const plateParts = C.tileCells(free, p, "plate", paint, support);
      place(plateParts, p);
      for (const b of plateParts) for (const [x, z] of C.cellsOf(b)) free.delete(K(x, z));
      dropped += free.size;
    }

    // 4c. balustrade: 1x4 lattice fences along straight roof-edge runs, 1x1 plates as posts elsewhere.
    if (balEdge.size) {
      const used = new Set();
      const topPlate = k => { let t = -1; const [x, z] = k.split(",").map(Number); for (const b of bricks) if (b.w && b.x <= x && x < b.x + b.w && b.z <= z && z < b.z + b.d) t = Math.max(t, b.y + b.h); return t; };
      const fenceColor = S.frame;
      for (const k of balEdge) {
        if (used.has(k)) continue;
        const [x, z] = k.split(",").map(Number); const t = topPlate(k); if (t < 0) continue;
        let placed = false;
        for (const [dx, dz] of [[1, 0], [0, 1]]) {
          const run = [k]; for (let i = 1; i < 4; i++) { const n = K(x + dx * i, z + dz * i); if (balEdge.has(n) && !used.has(n) && topPlate(n) === t) run.push(n); else break; }
          if (run.length === 4) { run.forEach(n => used.add(n)); bricks.push({ id: `F${t}-${k}`, partId: "3633", partName: C.PARTS["3633"].name, x, y: t, z, w: dx ? 4 : 1, d: dz ? 4 : 1, h: 3, rotated: dx === 1, color: fenceColor }); placed = true; break; }
        }
        if (!placed) { used.add(k); bricks.push({ id: `Fp${t}-${k}`, partId: "3024", partName: C.PARTS["3024"].name, x, y: t, z, w: 1, d: 1, h: 1, rotated: false, color: fenceColor }); }
      }
    }

    // 4e. spire kit: round bricks, a 1x1 cone and a bar finial in the spire colour, stacked on the tower's top cell
    if (spireCell) {
      const [x, z] = spireCell.split(",").map(Number);
      let t = -1; for (const b of bricks) if (b.w && b.x <= x && x < b.x + b.w && b.z <= z && z < b.z + b.d) t = Math.max(t, b.y + b.h);
      if (t > 0) {
        const col = S.spire.color || 297, n = S.spire.rounds || 2;
        for (let i = 0; i < n; i++) { bricks.push({ id: `SP${i}`, partId: "3062b", partName: C.PARTS["3062b"].name, x, y: t, z, w: 1, d: 1, h: 3, rotated: false, color: col }); t += 3; }
        bricks.push({ id: "SPcone", partId: "59900", partName: C.PARTS["59900"].name, x, y: t, z, w: 1, d: 1, h: 3, rotated: false, color: col }); t += 3;
        bricks.push({ id: "SPbar", partId: "30374", partName: C.PARTS["30374"].name, x, y: t, z, w: 1, d: 1, h: 10, rotated: false, color: col });
      }
    }

    // 4d. trees: reddish-brown round-brick trunk with two green round plates (Trafalgar Square / White House style)
    for (const k of treeCells) {
      const [x, z] = k.split(",").map(Number);
      bricks.push({ id: `T${k}`, partId: "3062b", partName: C.PARTS["3062b"].name, x, y: G, z, w: 1, d: 1, h: 3, rotated: false, color: 70 });
      bricks.push({ id: `Ta${k}`, partId: "6141", partName: C.PARTS["6141"].name, x, y: G + 3, z, w: 1, d: 1, h: 1, rotated: false, color: LS.foliage || 288 });
      bricks.push({ id: `Tb${k}`, partId: "6141", partName: C.PARTS["6141"].name, x, y: G + 4, z, w: 1, d: 1, h: 1, rotated: false, color: LS.foliage2 || 2 });
    }

    // 4b. slopes: sit on the host column's top (which kept studs) and rise toward the neighbour.
    // 45-degree 1x2 slopes pair adjacent hosts along the ridge; singles fall back to cheese
    // slopes when the rise is 1 plate, otherwise stay stepped.
    const hostTop = k => { let t = -1; for (const b of bricks) if (b.w && b.x <= +k.split(",")[0] && +k.split(",")[0] < b.x + b.w && b.z <= +k.split(",")[1] && +k.split(",")[1] < b.z + b.d) t = Math.max(t, b.y + b.h); return t; };
    const used = new Set();
    const slopeColor = (x, z, p) => paint({ x, z, plate: p - 1, layer: Math.floor((p - 1) / 3), interior: false });   // colour of the roof cell the slope extends
    const rotFor = (dir, along) => { // slope face points along `dir` (outward); LDraw 3040b slopes toward -Z at rot 0
      const [dx, dz] = dir; if (dz < 0) return 0; if (dz > 0) return 180; return dx > 0 ? 90 : 270; };
    for (const [k, s] of slopes) {
      if (used.has(k)) continue;
      const [x, z] = k.split(",").map(Number);
      const top = hostTop(k); if (top < 0) continue;
      if (!has(top - 1, k)) continue;                          // host must actually be there
      const along = s.dir[0] !== 0 ? [0, 1] : [1, 0];          // ridge runs perpendicular to the facing
      const k2 = K(x + along[0], z + along[1]), s2 = slopes.get(k2);
      if (s.rise === 3 && s2 && !used.has(k2) && s2.rise === 3 && s2.dir[0] === s.dir[0] && s2.dir[1] === s.dir[1] && hostTop(k2) === top) {
        used.add(k); used.add(k2);
        const w = along[0] ? 2 : 1, d = along[1] ? 2 : 1;
        bricks.push({ id: `S${top}-${k}`, partId: "3040b", partName: C.PARTS["3040b"].name, x, y: top, z, w, d, h: 3, rotated: along[0] === 1,
          slope: { dir: s.dir, rise: 3, rot: rotFor(s.dir) }, color: slopeColor(x, z, top) });
      } else if (s.rise === 2) {
        used.add(k);
        bricks.push({ id: `S${top}-${k}`, partId: "54200", partName: C.PARTS["54200"].name, x, y: top, z, w: 1, d: 1, h: 2, rotated: false,
          slope: { dir: s.dir, rise: 2, rot: rotFor(s.dir) }, color: slopeColor(x, z, top) });
      }
    }

    const scaleDenominator = Math.round(metersPerStud / 0.008);
    return {
      name: `${B.name} 1:${scaleDenominator}`, building: buildingKey,
      options: { building: buildingKey, palette, metersPerStud, scale: `1:${scaleDenominator}`, version: v4 ? "0.3" : v3 ? "0.2" : v2 ? "0.1" : "0", symmetry },
      version: v4 ? "0.3" : v3 ? "0.2" : v2 ? "0.1" : "0",
      bounds: { width: W, depth: D, height: NP },
      droppedCells: dropped, bricks
    };
  }

  // Find the scale whose brick count is closest to `targetPieces`. The count is not monotonic
  // in scale (grid parity changes which boundary cells are sampled), so scan coarse-to-fine
  // from large scales downward rather than bisecting.
  function generateBuilding(options) {
    const opts = Object.assign({ building: "cctv", targetPieces: 600, palette: "signature", version: "0.3", symmetry: false }, options || {});
    const target = Math.max(60, Math.min(20000, Math.round(opts.targetPieces)));
    const MIN = 0.3, MAX = 40, STEPS = 80;
    const ratio = Math.pow(MIN / MAX, 1 / STEPS);
    let best = null, bestIdx = 0;
    const consider = (model, idx) => {
      if (!best || Math.abs(model.bricks.length - target) < Math.abs(best.bricks.length - target)) { best = model; bestIdx = idx; }
    };
    for (let i = 0; i <= STEPS; i++) {
      const model = compile(opts.building, MAX * Math.pow(ratio, i), opts.palette, opts.version, { symmetry: opts.symmetry });
      consider(model, i);
      if (model.bricks.length > target * 2.2) break;
      // Nothing buildable (e.g. a massing that never touches the ground: every cell is dropped as unsupported):
      // finer scales only make the empty search slower (the last steps take minutes), so stop with an error.
      if (model.bricks.length === 0 && model.droppedCells > 20 * target)
        throw new Error(`${opts.building}: no brick can be placed at any scale (${model.droppedCells} unsupported cells dropped at ${(MAX * Math.pow(ratio, i)).toFixed(2)} m/stud); does the massing reach the ground?`);
    }
    const lo = MAX * Math.pow(ratio, bestIdx + 1), hi = MAX * Math.pow(ratio, bestIdx - 1);
    for (let j = 1; j < 12; j++) consider(compile(opts.building, lo + (hi - lo) * j / 12, opts.palette, opts.version, { symmetry: opts.symmetry }), bestIdx);
    best.options.targetPieces = target;
    return best;
  }

  return { BUILDINGS, PALETTES, sampleEnvelope, compile, generateBuilding, primitives: { prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile } };
});
