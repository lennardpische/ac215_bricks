module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the wedge-shaped plot on Plaza San Martin, ~65 x 44 m, 11 points; the tower stands at the prow.
  const fp = [[41, 3], [38, 0], [35, 0], [32, 2], [30, 4], [0, 54], [11, 61], [22, 43], [30, 44], [31, 65], [45, 64]];
  const cx = 34, cz = 30;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Kavanagh Building", city: "Buenos Aires",
    site: { width: 45, depth: 65, height: 120 },
    scheme: { wall: 19, trim: 15, roof: 19, base: 28, glass: null },
    // Pale render (tan) with white bands at the setbacks; darker stone base.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 28;
      for (const s of [56, 76, 92, 106]) if (h > s - ctx.metersPerBrick && h <= s) return 15;
      return 19;
    },
    build() {
      // 120 m Art Deco/rationalist tower (1936): the full plot rises to ~56 m, then a cascade of setbacks steps the
      // mass back toward the prow to a slim top at 120 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 56 }),
        prism({ footprint: inset(0.85), y0: 56, height: 20 }),
        prism({ footprint: inset(0.7), y0: 76, height: 16 }),
        prism({ footprint: inset(0.52), y0: 92, height: 14 }),
        prism({ footprint: inset(0.32), y0: 106, height: 14 })
      );
    }
  };
};
