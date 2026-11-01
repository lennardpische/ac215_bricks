module.exports = (api) => {
  const { stages, frustum, union } = api.primitives;
  return {
    name: "Chrysler Building", city: "New York",
    site: { width: 62, depth: 60, height: 319 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 72, glass: 40 },
    // White brick shaft with grey bands; stainless-steel terraced crown and spire.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h >= 236) return 71;                                   // Nirosta steel crown
      for (const y of [60, 100, 140]) if (h > y - ctx.metersPerBrick && h <= y) return 72;
      return 15;
    },
    build() {
      // 319 m with spire. Base block over the 61 x 58 m lot to ~60 m (16 floors), setbacks at ~100 and ~140 m,
      // a 40 m square shaft to ~236 m, then seven shrinking crown terraces and the needle spire.
      const crown = [];
      for (let k = 0; k < 7; k++) crown.push({ y0: 236 + k * 6, y1: 242 + k * 6, w: 30 - k * 3.6, d: 30 - k * 3.6 });
      return union(
        stages([
          { y0: 0, y1: 60, w: 61, d: 58 },
          { y0: 60, y1: 100, w: 52, d: 50 },
          { y0: 100, y1: 140, w: 46, d: 44 },
          { y0: 140, y1: 236, w: 40, d: 40 },
          ...crown
        ], 31, 30),
        frustum({ cx: 31, cz: 30, y0: 278, height: 41, w0: 5, w1: 0.6 })   // spire
      );
    }
  };
};
