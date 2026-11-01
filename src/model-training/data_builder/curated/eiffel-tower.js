module.exports = (api) => {
  const { prism, frustum, union, subtract, rect } = api.primitives;
  return {
    name: "Eiffel Tower", city: "Paris",
    site: { width: 126, depth: 126, height: 330 },
    scheme: { wall: 70, trim: 28, roof: 28, base: 72, glass: null },
    // "Eiffel Tower brown" wrought iron (reddish brown), platforms picked out in dark tan.
    facade(b, ctx) {
      if (b.interior) return 70;
      const h = b.layer * ctx.metersPerBrick;
      if ((h > 57 && h <= 64) || (h > 116 && h <= 121) || (h > 276 && h <= 282)) return 28;
      return 70;
    },
    build() {
      // 330 m with antennas. Four legs on a 125 m square lean inward to the first platform (57 m, ~70 m ring),
      // continue to the second platform (116 m), merge into a tapering shaft to the top deck (276 m).
      const s1 = 0.3, s2 = 0.25;
      const leg1 = (x, z, dx, dz) => prism({ footprint: rect(x, z, 24, 24), y0: 0, height: 57, shear: { dx, dz } });
      const leg2 = (x, z, dx, dz) => prism({ footprint: rect(x, z, 18, 18), y0: 64, height: 52, shear: { dx, dz } });
      const ring = subtract(prism({ footprint: rect(17, 17, 92, 92), y0: 57, height: 7 }),
                            prism({ footprint: rect(36, 36, 54, 54), y0: 57, height: 7 }));
      return union(
        leg1(0, 0, s1, s1), leg1(102, 0, -s1, s1), leg1(0, 102, s1, -s1), leg1(102, 102, -s1, -s1),
        ring,
        leg2(19, 19, s2, s2), leg2(89, 19, -s2, s2), leg2(19, 89, s2, -s2), leg2(89, 89, -s2, -s2),
        prism({ footprint: rect(31, 31, 64, 64), y0: 116, height: 5 }),     // second platform
        frustum({ cx: 63, cz: 63, y0: 121, height: 155, w0: 40, w1: 10 }),
        prism({ footprint: rect(56, 56, 14, 14), y0: 276, height: 6 }),     // top deck
        prism({ footprint: rect(62, 62, 2, 2), y0: 282, height: 48 })       // antennas
      );
    }
  };
};
