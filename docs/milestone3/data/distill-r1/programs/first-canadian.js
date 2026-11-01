module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the square tower with chamfer-notched corners, ~58 x 55 m, turned ~16 degrees, 12 points.
  const fp = [[4, 18], [0, 19], [12, 62], [17, 61], [19, 66], [65, 53], [64, 48], [68, 47], [55, 2], [51, 4], [50, 0], [3, 13]];
  return {
    name: "First Canadian Place", city: "Toronto",
    site: { width: 68, depth: 66, height: 298 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 40 },
    // White glass-panel cladding (formerly Carrara marble) with thin grey mechanical bands.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      for (const s of [10, 150, 290]) if (h > s - ctx.metersPerBrick && h <= s) return 71;
      return 15;
    },
    build() {
      // 298 m, 72 storeys: Canada's tallest office tower, a sheer square shaft with notched corners (each face
      // reads as a shallow chevron).
      return union(prism({ footprint: fp, y0: 0, height: 298 }));
    }
  };
};
