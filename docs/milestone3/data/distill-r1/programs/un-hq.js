module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the Secretariat slab, 87 x 22 m, turned ~61 degrees (long faces to the East River and Manhattan).
  const fp = [[19, 89], [62, 10], [43, 0], [0, 79]];
  return {
    name: "United Nations Secretariat Building", city: "New York",
    site: { width: 62, depth: 89, height: 157 },
    scheme: { wall: 41, trim: 15, roof: 72, base: 72, glass: 41 },
    // Blue-green glass curtain walls with dark grille bands at the mechanical floors; marble end walls.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      for (const s of [24, 84, 150]) if (h > s - 2 * ctx.metersPerBrick && h <= s) return 72;
      return 41;
    },
    build() {
      // 156 m, 39 storeys: a pure thin slab with the mechanical floors as dark bands and a grille-faced roof plant.
      return union(prism({ footprint: fp, y0: 0, height: 156.3 }));
    }
  };
};
