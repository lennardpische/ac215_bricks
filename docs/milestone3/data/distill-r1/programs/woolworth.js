module.exports = (api) => {
  const { prism, frustum, union } = api.primitives;
  // OSM outline: U-shaped block with its light court opening to the rear, ~58 x 45 m, turned 31 degrees.
  const fp = [[15, 14], [39, 29], [33, 39], [8, 24], [0, 38], [50, 68], [73, 30], [23, 0]];
  const a = 31 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a), cx = 52, cz = 42;
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Woolworth Building", city: "New York",
    site: { width: 73, depth: 68, height: 238 },
    scheme: { wall: 15, trim: 19, roof: 378, base: 19, glass: null },
    // Cream glazed terracotta (white) with tan Gothic tracery bands; copper-green pyramidal crown.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 19;
      if (h > 200) return 378;
      return Math.floor(h / 20) !== Math.floor((h + ctx.metersPerBrick) / 20) ? 19 : 15;
    },
    build() {
      // 241 m Cathedral of Commerce (237.8 m in OSM): a 30-storey U-shaped base (~110 m) round the light court, the
      // 27 m square tower on the Broadway front rising to ~190 m with two small setbacks, then the steep Gothic
      // pyramidal roof and lantern.
      return union(
        prism({ footprint: fp, y0: 0, height: 110 }),
        prism({ footprint: box(28, 28), y0: 110, height: 60 }),
        prism({ footprint: box(24, 24), y0: 170, height: 20 }),
        prism({ footprint: box(19, 19), y0: 190, height: 12 }),
        frustum({ cx, cz, y0: 202, height: 35.8, w0: 15, w1: 2 })
      );
    }
  };
};
