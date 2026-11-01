module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the square plan with stepped notched corners, set diagonally (46 degrees), 18 points.
  const fp = [[1, 17], [4, 29], [0, 33], [18, 51], [22, 47], [27, 52], [31, 47], [35, 52], [53, 34], [49, 30], [53, 26], [48, 21], [53, 16], [37, 0], [33, 5], [28, 0], [23, 5], [18, 0]];
  const cx = 26.9, cz = 25.6;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Bank of America Plaza", city: "Atlanta",
    site: { width: 53, depth: 52, height: 312 },
    scheme: { wall: 70, trim: 297, roof: 297, base: 72, glass: 40 },
    // Pink-brown granite (reddish brown) with dark glass; the gold-leafed open pyramid and spire.
    facade(b, ctx) {
      if (b.interior) return 70;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      if (h > 237) return 297;
      return 70;
    },
    build() {
      // 311.8 m, 55 storeys: the notched-corner square tower, set at 45 degrees to the street grid, rises to ~237 m;
      // a stepped pyramid (gold-leafed lattice) and the obelisk spire finish it.
      const parts = [prism({ footprint: fp, y0: 0, height: 237 })];
      for (let i = 0; i < 5; i++) parts.push(prism({ footprint: inset(0.85 - 0.16 * i), y0: 237 + 9 * i, height: 9 }));
      parts.push(cylinder({ cx, cz, r: 2.5, y0: 282, height: 29.8 }));
      return union(...parts);
    }
  };
};
