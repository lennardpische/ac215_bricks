module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  const ellipse = (cx, cz, a, b, n = 40) => [...Array(n).keys()].map(i => [cx + a * Math.cos(2 * Math.PI * i / n), cz + b * Math.sin(2 * Math.PI * i / n)]);
  return {
    name: "Colosseum", city: "Rome",
    site: { width: 192, depth: 160, height: 48 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: null },
    // Travertine (tan) with darker cornices at each of the four storeys.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      for (const y of [10.5, 22, 33.5, 48]) if (h > y - ctx.metersPerBrick && h <= y) return 28;
      return 19;
    },
    build() {
      // Elliptical amphitheatre 189 x 156 m, outer wall 48 m high; arena 87 x 55 m. The seating rises in tiers
      // from the arena wall to the outer wall (each tier an elliptical ring of increasing height).
      const cx = 96, cz = 80;
      const ring = (a0, b0, a1, b1, h) => subtract(prism({ footprint: ellipse(cx, cz, a1, b1), y0: 0, height: h }),
                                                  prism({ footprint: ellipse(cx, cz, a0, b0), y0: 0, height: h }));
      return union(
        ring(43.5, 27.5, 60, 44, 5),         // podium around the arena
        ring(59, 43, 75, 59, 18),            // lower tiers
        ring(74, 58, 87, 71, 32),
        ring(86, 70, 94.5, 78, 48)           // outer wall and top gallery
      );
    }
  };
};
