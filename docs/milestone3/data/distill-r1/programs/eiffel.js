module.exports = (api) => {
  const { prism, frustum, cylinder, union } = api.primitives;
  // OSM outline: the four leg bases on a 125 m square, turned 45 degrees in plan.
  const fp = [[71, 158], [88, 175], [105, 157], [99, 140], [115, 113], [138, 99], [157, 103], [174, 86], [157, 69], [139, 74], [115, 61], [99, 35],
    [103, 17], [86, 0], [69, 17], [74, 35], [58, 61], [35, 75], [16, 71], [0, 89], [17, 105], [34, 100], [61, 116], [75, 139]];
  const cx = 87, cz = 87;
  return {
    name: "Eiffel Tower", city: "Paris",
    site: { width: 174, depth: 175, height: 330 },
    scheme: { wall: 28, trim: 70, roof: 28, base: 72, glass: null },
    // Wrought iron in "Eiffel Tower brown" (dark tan), reddish-brown platform bands.
    facade(b, ctx) {
      if (b.interior) return 28;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      for (const p of [57, 115, 276]) if (h > p - 2 * ctx.metersPerBrick && h <= p) return 70;
      return 28;
    },
    build() {
      // 330 m. Four lattice legs rise from the corners of a 125 m square (the leg feet are the OSM lobes on the
      // diagonals) and lean inward to the first platform (57 m, ~70 m square); the legs merge into one tapering
      // pylon past the second platform (115 m) to the third (276 m), then the antennas to 330 m.
      const parts = [prism({ footprint: fp, y0: 0, height: 3 })];
      const feet = [[cx, cz - 62], [cx + 62, cz], [cx, cz + 62], [cx - 62, cz]];
      for (const [x, z] of feet) {
        parts.push(prism({ footprint: [[x - 14, z], [x, z - 14], [x + 14, z], [x, z + 14]], y0: 0, height: 57, shear: { dx: (cx - x) / 62 * 26 / 57, dz: (cz - z) / 62 * 26 / 57 } }));
      }
      const dia = (w, y0, h) => prism({ footprint: [[cx - w / 2, cz], [cx, cz - w / 2], [cx + w / 2, cz], [cx, cz + w / 2]], y0, height: h });
      parts.push(dia(100, 57, 6));
      for (let i = 0; i < 6; i++) parts.push(dia(70 - 8 * i, 63 + 9 * i, 9));
      parts.push(dia(34, 115, 5));
      for (let i = 0; i < 10; i++) parts.push(dia(30 - 2.4 * i, 120 + 15.6 * i, 15.6));
      parts.push(dia(14, 276, 6), cylinder({ cx, cz, r: 3, y0: 282, height: 48 }));
      return union(...parts);
    }
  };
};
