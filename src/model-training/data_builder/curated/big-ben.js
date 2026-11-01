module.exports = (api) => {
  const { stages, frustum, union } = api.primitives;
  return {
    name: "Elizabeth Tower (Big Ben)", city: "London",
    site: { width: 16, depth: 16, height: 96 },
    scheme: { wall: 19, trim: 297, roof: 72, base: 28, glass: 47 },
    // Anston limestone, gilded clock stage, dark cast-iron spire.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 28;
      if (h >= 55 && h < 62) return 297;                         // clock faces
      if (h >= 72) return 72;                                    // spire roof
      return 19;
    },
    build() {
      // 96 m. A 12 m square shaft to ~55 m, a slightly wider clock stage (7 m dials) to ~62 m, the belfry to ~72 m,
      // then a steep cast-iron spire with a lantern to the finial.
      return union(
        stages([
          { y0: 0, y1: 55, w: 12, d: 12 },
          { y0: 55, y1: 62, w: 13.4, d: 13.4 },
          { y0: 62, y1: 72, w: 12, d: 12 }
        ], 8, 8),
        frustum({ cx: 8, cz: 8, y0: 72, height: 24, w0: 12, w1: 0.6 })
      );
    }
  };
};
