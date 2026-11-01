// Draft 2: compiles, but the shaft is 100 m instead of 152 m, so the monument is far too short.
module.exports = (api) => {
  const { frustum, union } = api.primitives;
  return {
    name: "Washington Monument", city: "Washington, D.C.",
    scheme: { wall: 15, trim: 15, roof: 15, base: 71, glass: null },
    site: { width: 17, depth: 17, height: 117 },
    facade(b, ctx) { return 15; },
    build() {
      return union(frustum({ cx: 8.4, cz: 8.4, y0: 0, height: 100, w0: 16.8, w1: 10.5 }),
                   frustum({ cx: 8.4, cz: 8.4, y0: 100, height: 16.9, w0: 10.5, w1: 0.5 }));
    }
  };
};
