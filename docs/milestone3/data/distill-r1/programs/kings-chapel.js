module.exports = (api) => {
  const { prism, cylinder, union, rect } = api.primitives;
  // OSM outline: the long chapel with its side chapels between the buttresses, ~98 x 24 m, axis near x.
  const fp = [[93, 1], [88, 3], [87, 0], [13, 8], [13, 12], [1, 11], [4, 27], [2, 30], [15, 28], [15, 31], [90, 23], [89, 20], [99, 21], [97, 1]];
  const a = -5.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [8 + u * ca - v * sa, 20.5 + u * sa + v * ca];          // u along the nave from the west end
  return {
    name: "King's College Chapel", city: "Cambridge",
    site: { width: 99, depth: 31, height: 46 },
    scheme: { wall: 19, trim: 15, roof: 71, base: 28, glass: null },
    // Pale Clipsham and Weldon limestone (tan), white parapet, lead roof in light grey.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1) return 28;
      if (h > 24 && h <= 26) return 15;
      if (h > 26 && h < 32) return 71;
      return 19;
    },
    build() {
      // Perpendicular Gothic: 88 m long, 12 m wide inside; side chapels ~9 m high between the buttresses; main walls
      // 24 m to the parapet under a low lead roof to ~29 m; four octagonal corner turrets to ~46 m with pinnacles.
      const parts = [prism({ footprint: fp, y0: 0, height: 9 })];
      const nave = [P(2, -8), P(90, -8), P(90, 8), P(2, 8)];
      parts.push(prism({ footprint: nave, y0: 0, height: 24 }));
      for (let i = 0; i < 3; i++) parts.push(prism({ footprint: [P(3, -7 + 2.2 * i), P(89, -7 + 2.2 * i), P(89, 7 - 2.2 * i), P(3, 7 - 2.2 * i)], y0: 24 + 1.7 * i, height: 1.7 }));
      for (const [u, v] of [[2, -8], [90, -8], [2, 8], [90, 8]]) {
        const [x, z] = P(u, v);
        parts.push(cylinder({ cx: x, cz: z, r: 2.6, y0: 0, height: 40 }), cylinder({ cx: x, cz: z, r: 1.4, y0: 40, height: 6 }));
      }
      return union(...parts);
    }
  };
};
