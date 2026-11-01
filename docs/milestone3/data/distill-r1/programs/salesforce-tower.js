module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the rounded-square plan, ~54 m across, turned ~50 degrees, 14 points.
  const fp = [[0, 33], [14, 52], [32, 64], [41, 60], [60, 41], [62, 43], [67, 37], [63, 34], [62, 26], [49, 10], [32, 0], [24, 3], [11, 14], [1, 27]];
  const cx = 32.3, cz = 31.7;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Salesforce Tower", city: "San Francisco",
    site: { width: 67, depth: 64, height: 326 },
    scheme: { wall: 41, trim: 15, roof: 15, base: 71, glass: 41 },
    // Pale glass with white sunshade fins; the open white lattice crown.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 71;
      if (h > 296) return 15;
      return 41;
    },
    build() {
      // 326 m, 61 storeys: a rounded square that tapers gently (to ~85% at the top floor, ~296 m) and finishes in a
      // 30 m open lattice crown, modelled as a hollow ring.
      const parts = [];
      for (let i = 0; i < 8; i++) parts.push(prism({ footprint: inset(1 - 0.15 * i / 8), y0: i * 37, height: 37 }));
      parts.push(subtract(prism({ footprint: inset(0.84), y0: 296, height: 30 }), prism({ footprint: inset(0.6), y0: 296, height: 30 })));
      return union(...parts);
    }
  };
};
