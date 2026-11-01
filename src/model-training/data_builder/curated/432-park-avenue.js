module.exports = (api) => {
  const { prism, rect } = api.primitives;
  return {
    name: "432 Park Avenue", city: "New York",
    site: { width: 30, depth: 30, height: 425.5 },
    scheme: { wall: 15, trim: 72, roof: 15, base: 71, glass: 40 },
    // White concrete grid of 3 m windows; the six open double-height mechanical floors read as dark bands.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      for (const k of [1, 2, 3, 4, 5, 6]) { const y = k * 59; if (h > y - 2 * ctx.metersPerBrick && h <= y) return 72; }
      return 15;
    },
    build() {
      // 425.5 m, 85 storeys on a 28.5 m square: a pure extruded square (aspect ratio 15:1); open mechanical
      // breaks every 12 floors.
      return prism({ footprint: rect(0.75, 0.75, 28.5, 28.5), y0: 0, height: 425.5 });
    }
  };
};
