module.exports = (api) => {
  const { prism, cylinder, profiledTower, polygonOf, profile, union } = api.primitives;
  // OSM outline: the base of the tripod legs and pavilion, ~38 m across.
  const fp = [[18, 38], [32, 33], [38, 20], [33, 6], [20, 0], [9, 3], [3, 9], [0, 16], [1, 24], [4, 31], [10, 36]];
  const cx = 18.6, cz = 19.1;
  return {
    name: "Space Needle", city: "Seattle",
    site: { width: 38, depth: 38, height: 184 },
    scheme: { wall: 15, trim: 25, roof: 15, base: 71, glass: 40 },
    // White steel legs; the saucer with its dark glass and an orange halo band; grey base.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 71;
      if (h > 158 && h < 166) return 40;
      if (h >= 166 && h < 170) return 25;
      return 15;
    },
    build() {
      // 184 m. Three pairs of legs pinch to a waist at about 60 m and spread again under the top house; the saucer
      // (observation deck and restaurant, ~42 m across) sits at 158-176 m; a spire to 184 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 4 }),
        profiledTower({ y0: 4, height: 154, width: profile([[0, 36], [0.38, 10], [0.8, 12], [1, 22]]), shape: w => polygonOf(cx, cz, w / 2, 6, 0) }),
        cylinder({ cx, cz, r: 21, y0: 158, height: 12 }),
        cylinder({ cx, cz, r: 14, y0: 170, height: 6 }),
        cylinder({ cx, cz, r: 1.5, y0: 176, height: 8 })
      );
    }
  };
};
