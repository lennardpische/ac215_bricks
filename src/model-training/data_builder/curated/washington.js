module.exports = (api) => {
  const { frustum, union } = api.primitives;
  const B = {
    name: "Washington Monument", city: "Washington, D.C.",
    scheme: { wall: 15, trim: 15, roof: 15, base: 71, glass: null, override(mx, mz, h, color, i) { if (h > 45.5 && h <= 46.5 && i.side) return 71; } },
    site: { width: 24, depth: 24, height: 170 },
    // White marble; the stone changes colour ~46 m up where construction paused for two decades.
    facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return (h > 46 - ctx.metersPerBrick && h <= 46) ? 71 : 15; },
    build() {
      // 169.3 m obelisk: 16.8 m square base tapering to 10.5 m at 152.4 m, then a pyramidion to the tip.
      return union(frustum({ cx: 12, cz: 12, y0: 0, height: 152.4, w0: 16.8, w1: 10.5 }),
                   frustum({ cx: 12, cz: 12, y0: 152.4, height: 16.9, w0: 10.5, w1: 0.5 }));
    }
  };
  return B;
};
