module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the lot with the podium, ~44 x 38 m, turned 28 degrees; the 28.5 m square tower stands on it.
  const fp = [[8, 43], [33, 56], [54, 18], [21, 0], [0, 38]];
  const cx = 28, cz = 28, a = 28.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "432 Park Avenue", city: "New York",
    site: { width: 54, depth: 56, height: 426 },
    scheme: { wall: 15, trim: 72, roof: 15, base: 71, glass: 40 },
    // White concrete frame on a 6 x 6 grid of square windows; dark open mechanical floors every 12 storeys.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 22) return 71;
      return (h - 22) % 48 > 48 - 2 * ctx.metersPerBrick ? 72 : 15;
    },
    build() {
      // 426 m, 85 storeys: a pure 28.5 m square shaft (slenderness 1:15) on a low podium filling the lot; the
      // double-height open floors every 12 storeys let the wind pass.
      return union(
        prism({ footprint: fp, y0: 0, height: 22 }),
        prism({ footprint: box(28.5, 28.5), y0: 0, height: 426 })
      );
    }
  };
};
