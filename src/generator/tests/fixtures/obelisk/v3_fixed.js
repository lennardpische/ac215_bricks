// Revision: real proportions (152.4 m tapering shaft + 16.9 m pyramidion) and the colour change at ~46 m.
module.exports = (api) => {
  const { frustum, union } = api.primitives;
  return {
    name: "Washington Monument", city: "Washington, D.C.",
    scheme: { wall: 15, trim: 15, roof: 15, base: 71, glass: null },
    site: { width: 17, depth: 17, height: 170 },
    facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return (h > 46 - ctx.metersPerBrick && h <= 46) ? 71 : 15; },
    build() {
      return union(frustum({ cx: 8.4, cz: 8.4, y0: 0, height: 152.4, w0: 16.8, w1: 10.5 }),
                   frustum({ cx: 8.4, cz: 8.4, y0: 152.4, height: 16.9, w0: 10.5, w1: 0.5 }));
    }
  };
};
