module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline of the Y-shaped (three-winged) plan, simplified to 24 points; wings meet near the centroid.
  const fp = [[56, 72], [54, 124], [65, 148], [79, 126], [86, 74], [89, 84], [101, 79], [107, 58], [97, 60], [141, 39], [158, 19], [132, 16],
    [85, 31], [92, 24], [74, 16], [60, 21], [67, 30], [26, 4], [0, 0], [11, 24], [48, 55], [39, 52], [42, 74], [52, 82]];
  const cx = 73.4, cz = 54.8;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Burj Khalifa", city: "Dubai",
    site: { width: 158, depth: 148, height: 828 },
    scheme: { wall: 71, trim: 15, roof: 71, base: 72, glass: 47 },
    // Silver-blue reflective glass with stainless fins: light grey with white bands at each setback, dark grey base.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 8) return 72;
      for (const s of [150, 260, 360, 450, 530, 585]) if (h > s - ctx.metersPerBrick && h <= s) return 15;
      return h > 585 ? 15 : 71;
    },
    build() {
      // 828 m, 163 floors. The three wings step back in a spiral as the tower rises (modelled as setbacks of the
      // whole Y), ending in a central core at ~585 m and a telescoping spire to 828 m.
      const tiers = [[0, 150, 1], [150, 260, 0.8], [260, 360, 0.62], [360, 450, 0.47], [450, 530, 0.33], [530, 585, 0.2]];
      return union(
        ...tiers.map(([y0, y1, k]) => prism({ footprint: inset(k), y0, height: y1 - y0 })),
        cylinder({ cx, cz, r: 9, y0: 585, height: 115 }),
        cylinder({ cx, cz, r: 5, y0: 700, height: 128 })            // spire (widened to read at brick scale)
      );
    }
  };
};
