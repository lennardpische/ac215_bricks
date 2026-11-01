module.exports = (api) => {
  const { prism, cylinder, union, subtract } = api.primitives;
  // OSM outline: the near-square raised box (21.5 x 19 m), turned ~36 degrees.
  const fp = [[0, 11], [12, 28], [28, 17], [15, 0]];
  const cx = 13.8, cz = 14, a = 54.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => P(p, q));
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Villa Savoye", city: "Poissy",
    site: { width: 28, depth: 28, height: 10.5 },
    scheme: { wall: 15, trim: 72, roof: 15, base: 2, glass: 72 },
    // White render; a dark ribbon window band round the piano nobile; green-painted ground floor.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 3.4) return 2;
      if (h > 4.6 && h < 6) return 72;
      return 15;
    },
    build() {
      // Le Corbusier's five points: the main floor (a box ~21.5 x 19 m, 3.5-7 m) floats on pilotis over a
      // recessed curved ground floor; a ribbon window runs all round; the roof garden has a curved solarium screen.
      const parts = [prism({ footprint: inset(0.7), y0: 0, height: 3.5 }), prism({ footprint: fp, y0: 3.5, height: 3.5 }),
        prism({ footprint: box(2, -2, 9, 3), y0: 7, height: 3.5 })];
      for (const [u, v] of [[-10, -9], [10, -9], [-10, 9], [10, 9], [0, -9], [0, 9]]) { const [x, z] = P(u * 0.95, v * 0.95); parts.push(cylinder({ cx: x, cz: z, r: 0.9, y0: 0, height: 3.5 })); }
      return union(...parts);
    }
  };
};
