module.exports = (api) => {
  const { profiledTower, profile, polygonOf, frustum, cylinder, union } = api.primitives;
  return {
    name: "Space Needle", city: "Seattle",
    site: { width: 46, depth: 46, height: 184 },
    scheme: { wall: 15, trim: 71, roof: 191, base: 72, glass: 40 },
    rounded: true,
    // White steel; the halo and roof of the top house in "Galaxy Gold" (orange-gold).
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h >= 147 && h < 158) return 71;                        // glass observation level
      if (h >= 158 && h < 166) return 191;                       // roof halo
      return 15;
    },
    build() {
      // 184 m. Three pairs of legs pinched to a ~10 m waist at ~113 m, swelling slightly under the 42 m
      // top house (restaurant and deck 147-166 m), then a spire to 184 m.
      const width = profile([[0, 32], [0.45, 14], [0.77, 10], [1, 14]]);
      return union(
        profiledTower({ y0: 0, height: 140, width, shape: w => polygonOf(23, 23, w / 2, 12, 0) }),
        frustum({ cx: 23, cz: 23, y0: 140, height: 9, w0: 14, w1: 40 }),   // flaring underside
        cylinder({ cx: 23, cz: 23, r: 20.5, y0: 149, height: 9 }),
        frustum({ cx: 23, cz: 23, y0: 158, height: 8, w0: 42, w1: 14 }),
        frustum({ cx: 23, cz: 23, y0: 166, height: 18, w0: 4, w1: 0.8 })
      );
    }
  };
};
