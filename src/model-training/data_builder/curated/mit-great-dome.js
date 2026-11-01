module.exports = (api) => {
  const { prism, cylinder, dome, frustum, union, rect } = api.primitives;
  return {
    name: "MIT Building 10 (Great Dome)", city: "Cambridge, Massachusetts",
    site: { width: 90, depth: 44, height: 46 },
    scheme: { wall: 19, trim: 15, roof: 71, base: 71, glass: null },
    rounded: true,
    // Indiana limestone; the grey dome.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 30) return 71;
      return 19;
    },
    build() {
      // The Great Dome over Barker Library (~33 m across, top at ~46 m) on a drum above a 70 m block, entered
      // through a portico of ten Ionic columns facing Killian Court (south, here z = 0) under a low pediment.
      const cx = 45, cz = 26;
      const parts = [
        prism({ footprint: rect(10, 8, 70, 34), y0: 0, height: 22 }),
        cylinder({ cx, cz, r: 16.5, y0: 22, height: 8 }),
        dome({ cx, cz, r: 16, y0: 30 }),
        prism({ footprint: rect(26, 1, 38, 8), y0: 17, height: 5 }),                 // portico entablature
        frustum({ cx, cz: 5, y0: 22, height: 4, w0: 38, w1: 0.6, d0: 8, d1: 8 })     // pediment
      ];
      for (let i = 0; i < 10; i++) parts.push(cylinder({ cx: 27.5 + i * 3.9, cz: 2.5, r: 0.8, y0: 0, height: 17 }));
      return union(...parts);
    }
  };
};
