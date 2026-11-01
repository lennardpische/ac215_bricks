module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the round tower with its square notches, ~58 m across, 11 points.
  const fp = [[8, 18], [0, 33], [1, 39], [9, 51], [24, 58], [32, 59], [47, 46], [58, 26], [51, 10], [34, 0], [25, 1]];
  const cx = 29, cz = 29.7;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "U.S. Bank Tower", city: "Los Angeles",
    site: { width: 58, depth: 59, height: 310 },
    scheme: { wall: 19, trim: 15, roof: 41, base: 72, glass: 40 },
    // Sierra white granite (tan-white) with dark ribbon windows; the glass crown lit at night.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      if (h > 290) return 41;
      return 19;
    },
    build() {
      // 310 m, 73 storeys: a cylinder with square setback blocks; the top steps in through three terraces to the
      // glass crown ring.
      return union(
        prism({ footprint: fp, y0: 0, height: 250 }),
        prism({ footprint: inset(0.88), y0: 250, height: 22 }),
        prism({ footprint: inset(0.76), y0: 272, height: 18 }),
        subtract(prism({ footprint: inset(0.66), y0: 290, height: 20 }), prism({ footprint: inset(0.45), y0: 300, height: 10 }))
      );
    }
  };
};
