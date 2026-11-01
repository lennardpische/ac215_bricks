module.exports = (api) => {
  const { prism, cylinder, frustum, union, rect } = api.primitives;
  // OSM outline: cruciform Gothic plan, axis along x; twin-tower west front at x 0-30, apse at x ~ 120-145.
  const fp = [[118, 15], [97, 18], [96, 0], [91, 4], [61, 1], [61, 19], [5, 15], [0, 19], [3, 71], [26, 74], [31, 67], [51, 70], [62, 66], [64, 86],
    [83, 81], [89, 86], [93, 81], [97, 86], [98, 66], [119, 69], [144, 52], [141, 28]];
  // west tower: square shaft, octagonal belfry, open spire
  const tower = (x, z) => union(
    prism({ footprint: rect(x - 13, z - 13, 26, 26), y0: 0, height: 72 }),
    cylinder({ cx: x, cz: z, r: 10, y0: 72, height: 30 }),
    frustum({ cx: x, cz: z, y0: 102, height: 55.4, w0: 15, w1: 1.5 })
  );
  return {
    name: "Cologne Cathedral", city: "Cologne",
    site: { width: 145, depth: 87, height: 158 },
    scheme: { wall: 72, trim: 71, roof: 0, base: 72, glass: null },
    // Sandstone blackened by age: dark grey with lighter grey string courses; black slate roof.
    facade(b, ctx) {
      if (b.interior) return 72;
      const h = b.layer * ctx.metersPerBrick;
      if (h > 43 && h < 62) return 0;                           // slate roofs
      return Math.floor(h / 20) !== Math.floor((h + ctx.metersPerBrick) / 20) ? 71 : 72;
    },
    build() {
      // 157.4 m twin spires on the west front; nave 144 m long, walls 43 m, roof ridge 61 m; transepts 86 m across.
      const parts = [prism({ footprint: fp, y0: 0, height: 43 })];
      for (let i = 0; i < 6; i++) parts.push(prism({ footprint: rect(30, 24 + 3 * i, 112 - 2 * i, 39 - 6 * i), y0: 43 + 3 * i, height: 3 }));   // nave roof
      for (let i = 0; i < 6; i++) parts.push(prism({ footprint: rect(66 + 2.5 * i, 2, 27 - 5 * i, 82), y0: 43 + 3 * i, height: 3 }));          // transept roof
      parts.push(tower(15, 28), tower(15, 60), frustum({ cx: 80, cz: 43, y0: 61, height: 25, w0: 5, w1: 1 }));
      return union(...parts);
    }
  };
};
