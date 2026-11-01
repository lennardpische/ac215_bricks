module.exports = (api) => {
  const { profiledTower, profile, polygonOf, cylinder, frustum, union } = api.primitives;
  return {
    name: "Tokyo Skytree", city: "Tokyo",
    site: { width: 70, depth: 70, height: 634 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 72, glass: 41 },
    rounded: true,
    // "Skytree white" steel lattice; observation decks in grey glass.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if ((h > 340 && h < 360) || (h > 445 && h < 452)) return 71;
      return 15;
    },
    build() {
      // 634 m. The plan morphs from a 68 m triangle at ground level to a circle; the shaft narrows to ~30 m by
      // 340 m. Tembo Deck at 340-360 m, Tembo Galleria at 445-452 m, then the mast to 634 m.
      const width = profile([[0, 68], [0.3, 44], [0.7, 32], [1, 26]]);
      return union(
        profiledTower({ y0: 0, height: 445, width, shape: w => polygonOf(35, 35, w / 2, 18, 0) }),
        cylinder({ cx: 35, cz: 35, r: 19, y0: 340, height: 20 }),
        cylinder({ cx: 35, cz: 35, r: 14, y0: 445, height: 7 }),
        frustum({ cx: 35, cz: 35, y0: 452, height: 182, w0: 9, w1: 2 })
      );
    }
  };
};
