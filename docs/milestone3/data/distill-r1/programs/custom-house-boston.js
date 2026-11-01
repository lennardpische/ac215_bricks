module.exports = (api) => {
  const { prism, frustum, cylinder, union } = api.primitives;
  // OSM outline: the cruciform 1847 Custom House with porticoes, ~43 x 27 m, turned ~75 degrees.
  const fp = [[35, 42], [32, 31], [33, 30], [28, 11], [27, 11], [24, 0], [0, 6], [3, 18], [2, 18], [7, 37], [8, 37], [11, 48]];
  const cx = 17.5, cz = 24, a = 75.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Custom House Tower", city: "Boston",
    site: { width: 35, depth: 48, height: 151 },
    scheme: { wall: 15, trim: 19, roof: 378, base: 71, glass: null },
    // Granite (white) with tan string courses; a copper-green pyramidal cap and gilded clock stage.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 71;
      if (h > 113 && h < 123) return 19;
      if (h > 132) return 378;
      return 15;
    },
    build() {
      // The Greek Revival custom house (Doric porticoes, ~20 m) with the 1915 tower rising through its dome: a
      // 20 m square shaft to ~113 m, the clock stage (113-123 m), an open colonnaded belvedere and a pyramid to 151 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 20 }),
        prism({ footprint: box(20, 20), y0: 0, height: 123 }),
        prism({ footprint: box(16, 16), y0: 123, height: 9 }),
        frustum({ cx, cz, y0: 132, height: 15, w0: 14, w1: 3 }),
        cylinder({ cx, cz, r: 1, y0: 147, height: 4 })
      );
    }
  };
};
