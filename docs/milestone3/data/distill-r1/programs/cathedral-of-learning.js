module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the tower with its low wings, ~102 x 82 m, main axis turned ~47 degrees.
  const fp = [[93, 68], [105, 79], [112, 72], [83, 36], [73, 31], [44, 0], [37, 7], [48, 18], [0, 66], [9, 76], [16, 69], [42, 97], [35, 103], [43, 114]];
  const cx = 55, cz = 57, a = 46.6 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Cathedral of Learning", city: "Pittsburgh",
    site: { width: 112, depth: 114, height: 163 },
    scheme: { wall: 19, trim: 28, roof: 28, base: 28, glass: null },
    // Indiana limestone (tan) darkened by the city's soot near the base and at the vertical piers.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 20) return 28;
      if (h > 150) return 28;
      return 19;
    },
    build() {
      // 42 storeys, 163 m: a Late Gothic Revival tower ~60 x 30 m over the four-storey wings (~20 m) that fill the
      // outline; the shaft steps in at ~120 m and ~145 m to a crenellated crown.
      return union(
        prism({ footprint: fp, y0: 0, height: 20 }),
        prism({ footprint: box(62, 32), y0: 0, height: 120 }),
        prism({ footprint: box(52, 26), y0: 120, height: 25 }),
        prism({ footprint: box(40, 20), y0: 145, height: 12 }),
        prism({ footprint: box(26, 13), y0: 157, height: 6 })
      );
    }
  };
};
