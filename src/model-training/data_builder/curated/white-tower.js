module.exports = (api) => {
  const { prism, cylinder, dome, union, rect } = api.primitives;
  return {
    name: "White Tower (Tower of London)", city: "London",
    site: { width: 42, depth: 38, height: 37 },
    scheme: { wall: 19, trim: 15, roof: 72, base: 28, glass: null },
    rounded: true,
    // Kentish ragstone with Caen stone dressings (pale tan, whitewashed trim); lead cupolas.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 28;
      if (h >= 31) return 72;
      return 19;
    },
    build() {
      // Norman keep 36 x 32.6 m, 27.4 m to the battlements. Three square corner turrets and one round turret (NE)
      // rise to ~31 m, each capped by a lead ogee cupola.
      const x0 = 2, z0 = 1.7, W = 36, D = 32.6, t = 6;
      const cup = (cx, cz) => dome({ cx, cz, r: 3, y0: 31 });
      return union(
        prism({ footprint: rect(x0, z0, W, D), y0: 0, height: 27.4 }),
        prism({ footprint: rect(x0, z0, t, t), y0: 27.4, height: 3.6 }), cup(x0 + 3, z0 + 3),
        prism({ footprint: rect(x0 + W - t, z0, t, t), y0: 27.4, height: 3.6 }), cup(x0 + W - 3, z0 + 3),
        prism({ footprint: rect(x0, z0 + D - t, t, t), y0: 27.4, height: 3.6 }), cup(x0 + 3, z0 + D - 3),
        cylinder({ cx: x0 + W - 1, cz: z0 + D - 1, r: 4, y0: 0, height: 31 }), cup(x0 + W - 1, z0 + D - 1)
      );
    }
  };
};
