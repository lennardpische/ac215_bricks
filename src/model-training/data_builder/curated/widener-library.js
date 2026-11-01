module.exports = (api) => {
  const { prism, cylinder, union, subtract, rect } = api.primitives;
  return {
    name: "Widener Library", city: "Harvard University, Cambridge",
    site: { width: 80, depth: 72, height: 24 },
    scheme: { wall: 320, trim: 15, roof: 71, base: 19, glass: 47 },
    // Red brick with white limestone trim: limestone portico, columns, cornice and base course; grey roof.
    facade(b, ctx) {
      if (b.interior) return 320;
      const h = b.layer * ctx.metersPerBrick;
      const [mx, mz] = ctx.toM(b.x, b.z);
      if (mz < 10) return 15;                                     // portico and steps
      if (b.layer === 0) return 19;
      if (h >= 19) return 15;                                     // cornice and attic
      return 320;
    },
    build() {
      // ~76 x 61 m (1915), with two interior light courts separated by the central reading-room range; ~21 m to the
      // cornice plus a 3 m attic. A monumental portico of twelve Corinthian columns faces north (here z = 0) over
      // a broad flight of steps.
      const x0 = 2, z0 = 9, W = 76, D = 61;
      const body = subtract(
        prism({ footprint: rect(x0, z0, W, D), y0: 0, height: 21 }),
        union(prism({ footprint: rect(x0 + 12, z0 + 14, 20, 33), y0: 3, height: 18 }),
              prism({ footprint: rect(x0 + W - 32, z0 + 14, 20, 33), y0: 3, height: 18 })));
      const parts = [body, prism({ footprint: rect(x0 + 2, z0 + 2, W - 4, D - 4), y0: 21, height: 3 })];
      for (let i = 0; i < 12; i++) parts.push(cylinder({ cx: x0 + 15 + i * 4.2, cz: 4.5, r: 0.8, y0: 2, height: 15 }));
      parts.push(prism({ footprint: rect(x0 + 13.5, 3, 49, 7), y0: 17, height: 4 }));    // portico entablature
      parts.push(prism({ footprint: rect(x0 + 13.5, 0, 49, 9), y0: 0, height: 1 }));      // steps
      parts.push(prism({ footprint: rect(x0 + 13.5, 2, 49, 7), y0: 1, height: 1 }));
      return union(...parts);
    }
  };
};
