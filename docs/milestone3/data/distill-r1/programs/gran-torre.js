module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the chamfered square, ~52 m across, turned 36 degrees.
  const fp = [[0, 41], [20, 55], [41, 67], [56, 48], [68, 27], [48, 13], [27, 0], [12, 20]];
  const cx = 34, cz = 33.8;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Gran Torre Santiago", city: "Santiago",
    site: { width: 68, depth: 67, height: 300 },
    scheme: { wall: 41, trim: 15, roof: 15, base: 71, glass: 41 },
    // Pale blue-grey glass with white floor bands; the open white crown.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 71;
      if (h > 261) return 15;
      return Math.floor(h / 40) !== Math.floor((h + ctx.metersPerBrick) / 40) ? 15 : 41;
    },
    build() {
      // 300 m, 64 storeys, the tallest in Latin America: a gently tapering chamfered square (to ~85% at 261 m) with a
      // 39 m open crown, modelled as a hollow ring.
      const parts = [];
      for (let i = 0; i < 9; i++) parts.push(prism({ footprint: inset(1 - 0.15 * i / 9), y0: i * 29, height: 29 }));
      parts.push(subtract(prism({ footprint: inset(0.84), y0: 261, height: 39 }), prism({ footprint: inset(0.6), y0: 261, height: 39 })));
      return union(...parts);
    }
  };
};
