module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the slab and its low wings filling the block, ~163 x 58 m, turned 29 degrees.
  const fp = [[0, 40], [17, 50], [15, 54], [138, 123], [144, 112], [145, 113], [158, 91], [161, 85], [160, 84], [166, 73], [44, 4], [41, 10], [22, 0]];
  const cx = 83.6, cz = 59.6, a = 29.3 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "30 Rockefeller Plaza", city: "New York",
    site: { width: 166, depth: 123, height: 260 },
    scheme: { wall: 19, trim: 28, roof: 72, base: 72, glass: null },
    // Indiana limestone piers (tan) with dark tan spandrels; dark grey granite base.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 72;
      for (const s of [40, 120, 200, 240]) if (h > s - ctx.metersPerBrick && h <= s) return 28;
      return 19;
    },
    build() {
      // 260 m, 70 storeys: Art Deco slab, long east-west, with low wings to the full block and setbacks stepping
      // in from the long sides and the ends as it rises (the narrow slab reads as a blade from the avenue).
      return union(
        prism({ footprint: fp, y0: 0, height: 40 }),
        prism({ footprint: box(110, 36), y0: 40, height: 80 }),
        prism({ footprint: box(100, 32), y0: 120, height: 80 }),
        prism({ footprint: box(84, 28), y0: 200, height: 40 }),
        prism({ footprint: box(60, 22), y0: 240, height: 20 })
      );
    }
  };
};
