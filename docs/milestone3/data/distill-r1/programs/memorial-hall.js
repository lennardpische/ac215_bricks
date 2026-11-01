module.exports = (api) => {
  const { prism, frustum, union } = api.primitives;
  // OSM outline: Annenberg Hall (west), the Memorial Transept with its tower, Sanders Theatre's polygonal apse (east).
  const fp = [[72, 63], [87, 62], [94, 55], [96, 45], [92, 36], [36, 19], [38, 11], [41, 11], [38, 0], [16, 9], [15, 21], [5, 19], [0, 48], [6, 49], [7, 45],
    [49, 52], [48, 59]];
  const a = 13 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [46.6 + u * ca - v * sa, 37 + u * sa + v * ca];
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => P(p, q));
  return {
    name: "Memorial Hall", city: "Cambridge MA",
    site: { width: 96, depth: 63, height: 60 },
    scheme: { wall: 320, trim: 19, roof: 72, base: 72, glass: null },
    // Polychrome Victorian Gothic: dark red brick, sandstone (tan) bands, dark grey slate roofs.
    facade(b, ctx) {
      if (b.interior) return 320;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 72;
      if (h > 20 && h < 36) return 72;
      if (h > 36) return 72;
      return Math.floor(h / 5) !== Math.floor((h + ctx.metersPerBrick) / 5) ? 19 : 320;
    },
    build() {
      // Walls ~20 m with steep slate roofs to ~32 m along the hall; the tower over the transept rises to ~45 m and
      // its steep pyramidal roof reaches 59.4 m.
      const parts = [prism({ footprint: fp, y0: 0, height: 20 })];
      for (let i = 0; i < 4; i++) parts.push(prism({ footprint: box(-14, 0, 64, 16 - 4 * i), y0: 20 + 3 * i, height: 3 }));
      for (let i = 0; i < 4; i++) parts.push(prism({ footprint: box(36, 2, 26 - 6 * i, 26 - 6 * i), y0: 20 + 3 * i, height: 3 }));
      const [tx, tz] = P(6, 0);
      parts.push(prism({ footprint: box(6, 0, 11, 11), y0: 0, height: 45 }), frustum({ cx: tx, cz: tz, y0: 45, height: 14.4, w0: 12, w1: 1.5 }));
      return union(...parts);
    }
  };
};
