module.exports = (api) => {
  const { prism, frustum, union, subtract } = api.primitives;
  // OSM outline: the 10.5 m square campanile, turned ~16 degrees.
  const fp = [[10, 0], [0, 3], [3, 13], [13, 10]];
  const cx = 6.5, cz = 6.5, a = -16.7 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Sather Tower", city: "Berkeley",
    site: { width: 13, depth: 13, height: 94 },
    scheme: { wall: 15, trim: 19, roof: 378, base: 71, glass: null },
    // Sierra white granite; a pale tan string course at the clock; the pyramidal roof in copper green.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h > 75) return 378;
      if (h > 53 && h < 56) return 19;
      return 15;
    },
    build() {
      // 93.6 m campanile, ~10.5 m square: plain shaft to the clock stage (~55 m), the belfry with open arches on all
      // four sides (61-71 m), a corniced top and the steep pyramidal spire with its lantern.
      return union(
        subtract(prism({ footprint: fp, y0: 0, height: 75 }),
          union(prism({ footprint: box(5.5, 20), y0: 61, height: 10 }), prism({ footprint: box(20, 5.5), y0: 61, height: 10 }))),
        frustum({ cx, cz, y0: 75, height: 18.6, w0: 10, w1: 1.2 })
      );
    }
  };
};
