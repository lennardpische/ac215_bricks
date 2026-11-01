module.exports = (api) => {
  const { prism, cylinder, frustum, union } = api.primitives;
  // OSM outline: Latin-cross plan with flying-buttress aisles, the nave axis turned 27 degrees (west front at low x).
  const fp = [[13, 47], [77, 80], [75, 85], [69, 82], [63, 96], [77, 102], [73, 110], [82, 114], [95, 100], [89, 97], [91, 86], [116, 92], [133, 74],
    [132, 57], [124, 47], [38, 7], [37, 11], [23, 0], [0, 39]];
  const cx = 70, cz = 52.5, a = 27 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  // box w (along the nave) x d metres centred at (u, v) in nave coordinates
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => [cx + p * ca - q * sa, cz + p * sa + q * ca]);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  return {
    name: "Notre-Dame de Paris", city: "Paris",
    site: { width: 133, depth: 114, height: 96 },
    scheme: { wall: 19, trim: 28, roof: 72, base: 28, glass: null },
    // Lutetian limestone (tan); lead roofs and spire in dark grey.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 28;
      if (h > 33 && h < 45) return 72;                          // lead roofs
      if (h > 69) return 72;                                    // spire
      return 19;
    },
    build() {
      // Nave and choir 128 m long; walls ~33 m with the lead roof ridge at 43 m; west towers 69 m; the rebuilt
      // spire over the crossing reaches 96 m.
      const [sx, sz] = P(8, 0), [t1x, t1z] = P(-50, -12), [t2x, t2z] = P(-50, 12);
      const parts = [prism({ footprint: fp, y0: 0, height: 24 }), prism({ footprint: box(-5, 0, 112, 24), y0: 24, height: 9 })];
      for (let i = 0; i < 5; i++) parts.push(prism({ footprint: box(0, 0, 118, 22 - 4.4 * i), y0: 33 + 2 * i, height: 2 }));   // gable roof
      for (let i = 0; i < 5; i++) parts.push(prism({ footprint: box(8, 0, 40 - 8 * i, 48), y0: 24 + 4 * i, height: 4 }));       // transept roof
      parts.push(
        prism({ footprint: box(-50, 0, 14, 42), y0: 0, height: 45 }),          // west front
        prism({ footprint: box(-50, -12, 14, 14), y0: 45, height: 24 }), prism({ footprint: box(-50, 12, 14, 14), y0: 45, height: 24 }),
        frustum({ cx: sx, cz: sz, y0: 43, height: 53, w0: 7, w1: 1.5 })   // crossing spire
      );
      return union(...parts);
    }
  };
};
