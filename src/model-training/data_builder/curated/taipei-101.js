module.exports = (api) => {
  const { frustum, union } = api.primitives;
  const B = {
    name: "Taipei 101", city: "Taipei",
    scheme: { wall: 378, glass: 41, trim: 71, roof: 71, base: 72, storeyM: 4.5, glassRatio: 0.55, override(mx, mz, h, color, i) { if (h >= 449) return 71; } },
    site: { width: 80, depth: 80, height: 508 },
    // Blue-green glass; silver bands where each flared module meets the next.
    facade(b, ctx) {
      if (b.interior) return 378;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 449) return 71;
      if (h >= 115 && Math.floor((h - 115) / 34.4) !== Math.floor((h - 115 + ctx.metersPerBrick) / 34.4)) return 71;
      return 378;
    },
    build() {
      // Tapered base to floor 26 (~115 m), then eight flared 8-storey modules (each ~34 m tall, widening
      // upward) to ~390 m, a tapering pinnacle to the 449 m roof and a spire to 508 m. Widths approximate.
      const cx = 40, cz = 40, parts = [frustum({ cx, cz, y0: 0, height: 115, w0: 64, w1: 42 })];
      for (let i = 0; i < 8; i++) parts.push(frustum({ cx, cz, y0: 115 + i * 34.4, height: 34.4, w0: 40, w1: 50 }));
      parts.push(frustum({ cx, cz, y0: 390, height: 59, w0: 36, w1: 18 }));
      parts.push(frustum({ cx, cz, y0: 449, height: 59, w0: 8, w1: 2 }));
      return union(...parts);
    }
  };
  return B;
};
