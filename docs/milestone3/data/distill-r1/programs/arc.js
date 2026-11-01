module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the 50 x 25 m block, turned about 65 degrees in plan.
  const fp = [[25, 57], [46, 12], [22, 0], [0, 45]];
  const cx = 23.2, cz = 28.6, a = -65 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  // box of w (along the long facade) x d metres about the centre, aligned with the monument
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Arc de Triomphe", city: "Paris",
    site: { width: 46, depth: 57, height: 50 },
    scheme: { wall: 19, trim: 15, roof: 19, base: 28, glass: null },
    // Pale limestone; white cornice and attic frieze, darker plinth.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 28;
      if (h > 36 && h <= 40) return 15;
      return 19;
    },
    build() {
      // 50 m high, 45 m wide, 22 m deep. The great arch (14.6 m wide, 29 m high) pierces the long facades;
      // smaller transverse arches (8.4 x 18.7 m) cross it through the short sides. Attic above 40 m.
      return subtract(
        prism({ footprint: fp, y0: 0, height: 50 }),
        union(
          prism({ footprint: box(14.6, 80), y0: 0, height: 29 }),
          prism({ footprint: box(80, 8.4), y0: 0, height: 18.7 })
        )
      );
    }
  };
};
