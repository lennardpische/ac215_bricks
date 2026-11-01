module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the triangular plan with its two concrete walls and the glass hypotenuse, 10 points.
  const fp = [[24, 0], [7, 9], [16, 28], [0, 36], [9, 55], [13, 53], [36, 64], [59, 68], [62, 73], [37, 25]];
  return {
    name: "Torre Reforma", city: "Mexico City",
    site: { width: 62, depth: 73, height: 246 },
    scheme: { wall: 71, trim: 72, roof: 71, base: 72, glass: 41 },
    // Exposed concrete walls (light grey) slotted with dark bands every four storeys; glass on the open side.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      return Math.floor(h / 17) !== Math.floor((h + ctx.metersPerBrick) / 17) ? 72 : 71;
    },
    build() {
      // 246 m, 57 storeys: two load-bearing concrete walls meet at an angle and the glass curtain wall closes the
      // triangle; a sheer prism on the Reforma corner.
      return union(prism({ footprint: fp, y0: 0, height: 246 }));
    }
  };
};
