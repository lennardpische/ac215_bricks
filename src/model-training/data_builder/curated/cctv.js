module.exports = (api) => {
  const { prism, sweep, union, rect } = api.primitives;
  const DEG = Math.PI / 180;
  const B = {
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
  };
  return B;
};
