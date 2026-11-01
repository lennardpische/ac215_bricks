module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the stylobate platform, ~73 x 34 m, turned about -13 degrees.
  const fp = [[71, 0], [0, 16], [8, 49], [78, 33]];
  const cx = 39.2, cz = 24.5, a = -12.7 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => P(u, v));
  return {
    name: "Parthenon", city: "Athens",
    site: { width: 78, depth: 49, height: 17 },
    scheme: { wall: 19, trim: 15, roof: 19, base: 28, glass: null },
    // Pentelic marble weathered to warm tan; white entablature; darker stepped base.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.6) return 28;
      if (h >= 12 && h < 14) return 15;
      return 19;
    },
    build() {
      // Stylobate 69.5 x 30.9 m on a three-step crepidoma (1.6 m); 8 x 17 Doric columns 10.4 m tall around the cella;
      // 3.3 m entablature and a low gable roof running along the long axis, ~16.5 m overall.
      const W = 69.5, D = 30.9, parts = [prism({ footprint: fp, y0: 0, height: 1.6 }), prism({ footprint: box(W - 12, D - 11), y0: 1.6, height: 10.4 }),
        prism({ footprint: box(W, D), y0: 12, height: 2 })];
      for (let i = 0; i < 4; i++) parts.push(prism({ footprint: box(W, D * (1 - (i + 1) / 4.5)), y0: 14 + 0.65 * i, height: 0.65 }));
      const sU = (W - 2) / 16, sV = (D - 2) / 7;
      for (let i = 0; i <= 16; i++) for (let j = 0; j <= 7; j++) {
        if (i > 0 && i < 16 && j > 0 && j < 7) continue;
        const [x, z] = P(-W / 2 + 1 + i * sU, -D / 2 + 1 + j * sV);
        parts.push(cylinder({ cx: x, cz: z, r: 0.95, y0: 1.6, height: 10.4 }));
      }
      return union(...parts);
    }
  };
};
