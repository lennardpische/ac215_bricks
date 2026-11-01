module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the irregular eight-facet plan, ~60 x 87 m on a diagonal, simplified to 14 points.
  const fp = [[71, 75], [56, 62], [62, 64], [74, 49], [65, 41], [67, 28], [51, 13], [52, 10], [33, 0], [9, 21], [11, 24], [0, 47], [38, 73], [62, 94]];
  const cx = 39.7, cz = 43.3;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "The Shard", city: "London",
    site: { width: 74, depth: 94, height: 310 },
    scheme: { wall: 71, trim: 15, roof: 15, base: 72, glass: 41 },
    // Extra-white glass reflecting the sky: light grey with white bands; the open shards at the top are white.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h > 245) return 15;
      return Math.floor(h / 36) !== Math.floor((h + ctx.metersPerBrick) / 36) ? 15 : 71;
    },
    build() {
      // 309.6 m, 95 storeys. The outline tapers almost linearly to a point: modelled as 20 slices of the OSM plan,
      // each scaled about the centroid, from full size at the ground to ~10% at the top of the glass spire.
      const parts = [], N = 20, H = 310;
      for (let i = 0; i < N; i++) parts.push(prism({ footprint: inset(1 - 0.9 * i / N), y0: i * H / N, height: H / N }));
      return union(...parts);
    }
  };
};
