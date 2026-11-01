module.exports = (api) => {
  const { prism, twistedTower, union } = api.primitives;
  // OSM outline: a rounded triangle about 100 m across, simplified to 14 points.
  const fp = [[0, 61], [7, 78], [14, 81], [11, 88], [41, 96], [64, 95], [83, 90], [97, 83], [103, 72], [101, 62], [80, 25], [57, 0], [30, 18], [12, 39]];
  const cx = 51.6, cz = 55.4;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Shanghai Tower", city: "Shanghai",
    site: { width: 103, depth: 96, height: 632 },
    scheme: { wall: 41, trim: 15, roof: 71, base: 72, glass: 41 },
    // Pale blue-green glass skin; white bands at the nine sky-lobby zones; grey podium.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 10) return 72;
      return Math.floor(h / 66) !== Math.floor((h + ctx.metersPerBrick) / 66) ? 15 : 71;
    },
    rounded: true,
    build() {
      // 632 m, 128 floors. The rounded-triangle plan rotates ~120 degrees from base to top while it tapers to
      // about 55% of its base size; a low podium fills the whole outline.
      return union(
        prism({ footprint: fp, y0: 0, height: 34 }),
        twistedTower({ cx, cz, y0: 0, height: 632, twistDeg: 120, shape: t => inset(1 - 0.45 * t) })
      );
    }
  };
};
