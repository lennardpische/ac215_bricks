module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Bank of China Tower", city: "Hong Kong",
    site: { width: 54, depth: 54, height: 367 },
    scheme: { wall: 41, trim: 15, roof: 71, base: 72, glass: 41 },
    // Blue reflective glass; silver bands where each triangular shaft stops.
    facade(b, ctx) {
      if (b.interior) return 73;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer < 2) return 72;
      for (const y of [132, 183, 237, 315]) if (h > y - ctx.metersPerBrick && h <= y) return 15;
      return h > 315 ? 71 : 73;
    },
    build() {
      // 315 m roof, 367 m to the mast tips. A 52 m square plan split by its diagonals into four triangular
      // shafts that stop at ~132, ~183, ~237 m; the last rises to the roof and carries two masts.
      const o = 1, s = 52, c = [o + s / 2, o + s / 2];
      const tri = (a, b, top) => prism({ footprint: [a, b, c], y0: 0, height: top });
      const sw = [o, o], se = [o + s, o], ne = [o + s, o + s], nw = [o, o + s];
      return union(
        tri(sw, se, 132),   // south quadrant
        tri(se, ne, 183),   // east
        tri(nw, sw, 237),   // west
        tri(ne, nw, 315),   // north quadrant reaches the roof
        prism({ footprint: rect(o + 6, o + s - 5, 2.4, 2.4), y0: 315, height: 52 }),
        prism({ footprint: rect(o + s - 8.4, o + s - 5, 2.4, 2.4), y0: 315, height: 52 })
      );
    }
  };
};
