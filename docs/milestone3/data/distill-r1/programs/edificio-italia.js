module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the curved, tapering slab, ~53 x 26 m, long axis along z, 14 points.
  const fp = [[22, 34], [26, 32], [26, 30], [25, 26], [24, 26], [23, 4], [21, 2], [15, 0], [12, 3], [1, 24], [0, 48], [2, 51], [5, 53], [11, 52]];
  const cx = 12.3, cz = 27.1;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Edificio Italia", city: "Sao Paulo",
    site: { width: 26, depth: 53, height: 168 },
    scheme: { wall: 71, trim: 15, roof: 72, base: 72, glass: 40 },
    // Grey concrete brise-soleil bands with dark glazing; the white rooftop restaurant.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 72;
      if (h > 160) return 15;
      return b.layer % 2 ? 71 : 40;
    },
    build() {
      // 168 m, 46 storeys: the curved slab rises sheer to ~160 m with the Terraco Italia restaurant on top.
      return union(
        prism({ footprint: fp, y0: 0, height: 160 }),
        prism({ footprint: inset(0.85), y0: 160, height: 8 })
      );
    }
  };
};
