module.exports = (api) => {
  const { prism, frustum, union } = api.primitives;
  // OSM outline: the square base, about 225 x 232 m, axis-aligned.
  const fp = [[116, 0], [0, 3], [1, 232], [224, 230], [225, 2]];
  return {
    name: "Great Pyramid of Giza", city: "Giza",
    site: { width: 225, depth: 232, height: 139 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: null },
    // Weathered limestone (tan) with dark tan courses every ~12 m.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 28;
      return Math.floor(h / 12) !== Math.floor((h + ctx.metersPerBrick) / 12) ? 28 : 19;
    },
    build() {
      // 138.8 m today (146.6 m originally), base ~230 m square: a square pyramid, apex truncated at the missing capstone.
      return union(
        prism({ footprint: fp, y0: 0, height: 1.5 }),
        frustum({ cx: 112.5, cz: 116, y0: 1.5, height: 137.3, w0: 225, d0: 230, w1: 8, d1: 8 })
      );
    }
  };
};
