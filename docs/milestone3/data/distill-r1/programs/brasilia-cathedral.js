module.exports = (api) => {
  const { profiledTower, polygonOf, profile, union, prism } = api.primitives;
  // OSM outline: the circular plan, ~58 m across (16-point polygon).
  const fp = [[3, 15], [0, 26], [1, 37], [6, 47], [15, 55], [26, 58], [37, 57], [47, 52], [55, 43], [58, 32], [57, 21], [52, 11], [43, 4], [32, 0], [21, 1], [11, 6]];
  const cx = 28.9, cz = 29.1;
  return {
    name: "Cathedral of Brasilia", city: "Brasilia",
    site: { width: 58, depth: 58, height: 33 },
    scheme: { wall: 15, trim: 41, roof: 41, base: 71, glass: 41 },
    // Sixteen white concrete columns with blue-and-white stained glass between them.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1) return 71;
      return (b.x + b.z) % 3 === 0 ? 15 : 41;
    },
    build() {
      // Niemeyer's hyperboloid: 16 curved columns spread 60 m apart at the ground, pinched to ~20 m at about
      // two-thirds of the height and flaring again to their tips at 33 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 2 }),
        profiledTower({ y0: 2, height: 31, width: profile([[0, 56], [0.35, 34], [0.65, 22], [0.85, 26], [1, 36]]),
          shape: w => polygonOf(cx, cz, w / 2, 16, 11.25) })
      );
    }
  };
};
