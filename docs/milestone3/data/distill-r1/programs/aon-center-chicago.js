module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the 59 m square with chamfer-notched corners, axis-aligned, 12 points.
  const fp = [[7, 55], [9, 60], [51, 60], [54, 54], [59, 51], [59, 8], [53, 6], [50, 0], [8, 1], [6, 6], [0, 9], [0, 52]];
  return {
    name: "Aon Center", city: "Chicago",
    site: { width: 59, depth: 60, height: 346 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 47 },
    // White granite chevron piers (white) with light grey mechanical bands.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      for (const s of [16, 175, 340]) if (h > s - ctx.metersPerBrick && h <= s) return 71;
      return 15;
    },
    build() {
      // 346 m, 83 storeys: a plain square tube tower with notched corners, rising sheer from the plaza.
      return union(prism({ footprint: fp, y0: 0, height: 346 }));
    }
  };
};
