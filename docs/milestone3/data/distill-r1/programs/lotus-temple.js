module.exports = (api) => {
  const { prism, polygonOf, union } = api.primitives;
  // OSM outline: the nine-sided temple with its petals and pools, ~68 m across.
  const fp = [[3, 41], [9, 58], [31, 69], [54, 63], [68, 44], [67, 20], [51, 3], [27, 0], [7, 13], [0, 36]];
  const cx = 34.9, cz = 34;
  return {
    name: "Lotus Temple", city: "New Delhi",
    site: { width: 68, depth: 69, height: 34 },
    scheme: { wall: 15, trim: 71, roof: 15, base: 71, glass: null },
    // White Pentelic marble petals on a light grey terrace.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 71;
      return 15;
    },
    build() {
      // 27 free-standing marble petals in three rings of nine (entrance, outer and inner leaves) on a nine-sided
      // terrace with pools; the inner petals close to a bud at 34.3 m. Each ring is a nine-pointed rosette
      // (two offset nonagons) that narrows with height.
      const parts = [prism({ footprint: fp, y0: 0, height: 2 })];
      const rings = [[2, 9, 30, 0], [2, 16, 26, 20], [11, 26, 18, 0], [20, 34, 10, 20]];
      for (const [y0, y1, r0, rot] of rings) for (let i = 0; i < 4; i++) {
        const r = r0 * (1 - 0.18 * i), y = y0 + (y1 - y0) * i / 4;
        parts.push(prism({ footprint: polygonOf(cx, cz, r, 9, rot), y0: y, height: (y1 - y0) / 4 }));
      }
      return union(...parts);
    }
  };
};
