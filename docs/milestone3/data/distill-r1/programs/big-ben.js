module.exports = (api) => {
  const { prism, frustum, union } = api.primitives;
  // OSM outline: the 12 m square tower (14 m with its corner buttresses), nearly axis-aligned.
  const fp = [[2, 14], [13, 15], [15, 2], [14, 1], [13, 1], [4, 0], [2, 0], [0, 12], [0, 13]];
  const cx = 7.5, cz = 7.4;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Elizabeth Tower (Big Ben)", city: "London",
    site: { width: 15, depth: 15, height: 96 },
    scheme: { wall: 19, trim: 297, roof: 72, base: 28, glass: null },
    // Anston limestone (tan) with a gilded clock stage band, dark cast-iron spire.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h > 55 && h < 64) return 15;
      if (h > 73) return 72;
      return 19;
    },
    build() {
      // 96 m: brick-and-stone shaft to ~55 m, the clock stage (dials 7 m across) projecting slightly at 55-64 m,
      // the belfry (64-73 m), then the cast-iron spire with its lantern to 96 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 55 }),
        prism({ footprint: inset(1.08), y0: 55, height: 9 }),
        prism({ footprint: inset(0.92), y0: 64, height: 9 }),
        frustum({ cx, cz, y0: 73, height: 23, w0: 11, w1: 1.2 })
      );
    }
  };
};
