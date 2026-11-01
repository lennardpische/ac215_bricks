module.exports = (api) => {
  const { prism, cylinder, frustum, profiledTower, profile, polygonOf, union, subtract, rect } = api.primitives;
  return {
    name: "Pantheon", city: "Rome",
    site: { width: 60, depth: 92, height: 44 },
    scheme: { wall: 19, trim: 15, roof: 71, base: 28, glass: null },
    rounded: true,
    // Brick-faced concrete rotunda (tan), white marble portico, lead-grey dome.
    facade(b, ctx) {
      if (b.interior) return 19;
      const [mx, mz] = ctx.toM(b.x, b.z);
      const h = b.layer * ctx.metersPerBrick;
      if (mz < 34) return 15;                                     // portico
      if (h >= 26) return 71;                                     // stepped dome
      return 19;
    },
    build() {
      // Rotunda ~56 m across outside (43.3 m inside, as high as it is wide), the drum ~26 m high, a shallow stepped
      // dome to 43.3 m with an 8.2 m oculus. Portico of 16 granite columns (8 across the front, 33 m wide, 15.5 m
      // deep) with a pediment, joined to the drum by an intermediate block.
      const cx = 30, cz = 62;
      const domeShell = profiledTower({ y0: 26, height: 17.3, width: profile([[0, 56], [0.45, 48], [0.85, 26], [1, 12]]),
        shape: w => polygonOf(cx, cz, w / 2, 24, 0) });
      const cols = [];
      for (let i = 0; i < 8; i++) cols.push(cylinder({ cx: 14.5 + i * 4.4, cz: 2, r: 0.75, y0: 0, height: 14.2 }));
      return union(
        cylinder({ cx, cz, r: 28, y0: 0, height: 26 }),
        subtract(domeShell, cylinder({ cx, cz, r: 4.1, y0: 40, height: 4 })),        // oculus
        prism({ footprint: rect(16, 14, 28, 22), y0: 0, height: 30 }),               // intermediate block
        prism({ footprint: rect(13.5, 0.5, 33, 15.5), y0: 14.2, height: 3.3 }),      // entablature
        frustum({ cx: 30, cz: 8.25, y0: 17.5, height: 6, w0: 33, w1: 0.6, d0: 15.5, d1: 15.5 }),   // pediment
        ...cols
      );
    }
  };
};
