module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the Y-shaped base of the three concrete legs, ~52 m across.
  const fp = [[6, 20], [6, 28], [11, 38], [20, 45], [31, 46], [32, 51], [38, 50], [37, 45], [46, 39], [51, 29], [51, 18], [47, 10], [52, 5], [48, 1],
    [43, 5], [32, 0], [21, 1], [8, 13], [1, 12], [0, 17]];
  const cx = 28.7, cz = 23.2;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "CN Tower", city: "Toronto",
    site: { width: 52, depth: 51, height: 553 },
    scheme: { wall: 71, trim: 72, roof: 71, base: 72, glass: 40 },
    // Fair-faced concrete (light grey); dark glass on the main pod and SkyPod; grey antenna.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if ((h > 335 && h < 352) || (h > 445 && h < 457)) return 72;
      return 71;
    },
    build() {
      // 553.3 m. The hexagonal core with three tapering legs (the OSM Y outline, shrinking with height) rises to the
      // seven-storey main pod at 335-352 m (~44 m across), then a slimmer shaft to the SkyPod at 447 m and a 96 m
      // antenna mast.
      const parts = [];
      for (let i = 0; i < 10; i++) parts.push(prism({ footprint: inset(1 - 0.065 * i), y0: i * 33.5, height: 33.5 }));
      parts.push(
        cylinder({ cx, cz, r: 22, y0: 335, height: 17 }),
        cylinder({ cx, cz, r: 6, y0: 352, height: 95 }),
        cylinder({ cx, cz, r: 8, y0: 445, height: 12 }),
        cylinder({ cx, cz, r: 3.5, y0: 457, height: 96 })      // antenna (widened to read at brick scale)
      );
      return union(...parts);
    }
  };
};
