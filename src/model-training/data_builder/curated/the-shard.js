module.exports = (api) => {
  const { frustum, union } = api.primitives;
  return {
    name: "The Shard", city: "London",
    site: { width: 64, depth: 54, height: 310 },
    scheme: { wall: 71, trim: 15, roof: 15, base: 72, glass: 41 },
    // Extra-white glass reflecting the sky: light grey with white bands; open glass shards at the top.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h > 245) return 15;
      return Math.floor(h / 36) !== Math.floor((h + ctx.metersPerBrick) / 36) ? 15 : 71;
    },
    build() {
      // 309.6 m, 72 habitable floors to ~245 m. An irregular glass pyramid of eight leaning shards on a ~60 x 50 m
      // base, narrowing to ~20 m at the top floor; the shards continue as an open spire to 309.6 m.
      return union(
        frustum({ cx: 32, cz: 27, y0: 0, height: 245, w0: 60, w1: 20, d0: 50, d1: 16 }),
        frustum({ cx: 32, cz: 27, y0: 245, height: 64.6, w0: 20, w1: 2, d0: 16, d1: 2 })
      );
    }
  };
};
