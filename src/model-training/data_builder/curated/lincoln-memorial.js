module.exports = (api) => {
  const { prism, cylinder, union, rect } = api.primitives;
  return {
    name: "Lincoln Memorial", city: "Washington, D.C.",
    site: { width: 62, depth: 41, height: 30 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: null },
    // Colorado Yule marble (white), grey granite terrace, grey roof.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 3) return 71;
      return 15;
    },
    build() {
      // 57.8 x 36.1 m, 30 m tall, on a 3 m terrace. A peristyle of 36 Doric columns (13 along each long side,
      // 7 across the ends, 13.4 m tall) around the cella, then a frieze and a recessed attic.
      const x0 = 2, z0 = 2.5, W = 57.8, D = 36.1, y0 = 3;
      const parts = [
        prism({ footprint: rect(0, 0, 62, 41), y0: 0, height: y0 }),
        prism({ footprint: rect(x0 + 5, z0 + 5, W - 10, D - 10), y0, height: 13.4 }),          // cella
        prism({ footprint: rect(x0, z0, W, D), y0: y0 + 13.4, height: 5 }),                    // entablature and frieze
        prism({ footprint: rect(x0 + 3, z0 + 3, W - 6, D - 6), y0: y0 + 18.4, height: 8.6 })   // attic
      ];
      const sx = (W - 2) / 12, sz = (D - 2) / 6;
      for (let i = 0; i < 13; i++) for (const z of [z0 + 1, z0 + D - 1]) parts.push(cylinder({ cx: x0 + 1 + i * sx, cz: z, r: 1, y0, height: 13.4 }));
      for (let j = 1; j < 6; j++) for (const x of [x0 + 1, x0 + W - 1]) parts.push(cylinder({ cx: x, cz: z0 + 1 + j * sz, r: 1, y0, height: 13.4 }));
      return union(...parts);
    }
  };
};
