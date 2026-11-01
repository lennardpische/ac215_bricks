module.exports = (api) => {
  const { prism, cylinder, frustum, union, rect } = api.primitives;
  return {
    name: "Parthenon", city: "Athens",
    site: { width: 72, depth: 34, height: 16.2 },
    scheme: { wall: 19, trim: 15, roof: 19, base: 28, glass: null },
    // Pentelic marble, weathered to warm tan; white entablature.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.6) return 28;
      if (h >= 12 && h < 14) return 15;
      return 19;
    },
    build() {
      // Stylobate 69.5 x 30.9 m on three steps (1.6 m). Peristyle of 8 x 17 Doric columns 10.4 m tall (1.9 m
      // diameter) around the cella; entablature 3.3 m; a low gable roof running east-west with pediments at the ends,
      // ~16 m overall.
      const x0 = 1.25, z0 = 1.55, W = 69.5, D = 30.9, y0 = 1.6;
      const parts = [
        prism({ footprint: rect(x0 - 0.7, z0 - 0.7, W + 1.4, D + 1.4), y0: 0, height: 0.55 }),
        prism({ footprint: rect(x0 - 0.35, z0 - 0.35, W + 0.7, D + 0.7), y0: 0.55, height: 0.55 }),
        prism({ footprint: rect(x0, z0, W, D), y0: 1.1, height: 0.5 }),
        prism({ footprint: rect(x0 + 6, z0 + 5.5, W - 12, D - 11), y0, height: 10.4 }),   // cella
        prism({ footprint: rect(x0, z0, W, D), y0: y0 + 10.4, height: 1.5 }),              // entablature
        frustum({ cx: x0 + W / 2, cz: z0 + D / 2, y0: y0 + 11.9, height: 2.6, w0: W, w1: W, d0: D, d1: 0.8 })   // gable roof
      ];
      const step = (W - 1.9) / 16, stepD = (D - 1.9) / 7;
      for (let i = 0; i < 17; i++) for (const z of [z0 + 0.95, z0 + D - 0.95]) parts.push(cylinder({ cx: x0 + 0.95 + i * step, cz: z, r: 0.95, y0, height: 10.4 }));
      for (let j = 1; j < 7; j++) for (const x of [x0 + 0.95, x0 + W - 0.95]) parts.push(cylinder({ cx: x, cz: z0 + 0.95 + j * stepD, r: 0.95, y0, height: 10.4 }));
      return union(...parts);
    }
  };
};
