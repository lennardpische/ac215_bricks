module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the trapezoidal Midtown lot, ~65 x 61 m, turned 28 degrees with the grid.
  const fp = [[52, 82], [56, 74], [60, 76], [84, 31], [27, 0], [1, 48], [3, 49], [0, 54]];
  const cx = 41.2, cz = 41.6;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "One Vanderbilt", city: "New York",
    site: { width: 84, depth: 82, height: 427 },
    scheme: { wall: 41, trim: 19, roof: 19, base: 19, glass: 41 },
    // Glass with terracotta (tan) spandrels; tan base around the Grand Central entrance.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 20) return 19;
      return Math.floor(h / 30) !== Math.floor((h + ctx.metersPerBrick) / 30) ? 19 : 41;
    },
    build() {
      // 427 m to the spire, roof ~393 m, 73 floors. Four interlocking, tapering volumes spiral up: modelled as 12
      // slices of the outline scaled from full size at the base to ~45% at the crown, then the 34 m spire.
      const parts = [prism({ footprint: fp, y0: 0, height: 20 })];
      for (let i = 0; i < 12; i++) parts.push(prism({ footprint: inset(1 - 0.55 * i / 12), y0: 20 + i * 31, height: 31 }));
      parts.push(cylinder({ cx, cz, r: 3, y0: 392, height: 35 }));
      return union(...parts);
    }
  };
};
