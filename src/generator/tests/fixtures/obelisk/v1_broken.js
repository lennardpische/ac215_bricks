// Draft 1 (deliberately broken for the test): a typo, `prsm` is not a primitive.
module.exports = (api) => {
  const { prism, frustum, union, rect } = api.primitives;
  return {
    name: "Washington Monument", city: "Washington, D.C.",
    scheme: { wall: 15, trim: 15, roof: 15, base: 71, glass: null },
    site: { width: 17, depth: 17, height: 170 },
    facade(b, ctx) { return 15; },
    build() {
      return union(prsm({ footprint: rect(0, 0, 16.8, 16.8), y0: 0, height: 152.4 }),
                   frustum({ cx: 8.4, cz: 8.4, y0: 152.4, height: 16.9, w0: 10.5, w1: 0.5 }));
    }
  };
};
