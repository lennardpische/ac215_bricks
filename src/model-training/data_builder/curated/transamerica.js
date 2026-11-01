module.exports = (api) => {
  const { frustum, union } = api.primitives;
  return {
    name: "Transamerica Pyramid", city: "San Francisco",
    site: { width: 56, depth: 56, height: 260 },
    scheme: { wall: 15, trim: 71, roof: 15, base: 71, glass: 40 },
    // White crushed-quartz precast panels; light grey base course.
    facade(b, ctx) {
      if (b.interior) return 15;
      if (b.layer === 0) return 71;
      return 15;
    },
    build() {
      // 260 m, 48 floors. Four-sided pyramid: ~53 m square at the base tapering to ~14 m at the 48th floor
      // (~212 m), then a hollow 64 m spire narrowing to a point.
      return union(
        frustum({ cx: 28, cz: 28, y0: 0, height: 212, w0: 53, w1: 14 }),
        frustum({ cx: 28, cz: 28, y0: 212, height: 48, w0: 14, w1: 0.8 })
      );
    }
  };
};
