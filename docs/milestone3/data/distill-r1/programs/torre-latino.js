module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the ~38 x 34 m tower on its corner lot, turned ~8 degrees.
  const fp = [[39, 5], [5, 0], [0, 38], [33, 43]];
  const cx = 19.3, cz = 21.4;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Torre Latinoamericana", city: "Mexico City",
    site: { width: 39, depth: 43, height: 204 },
    scheme: { wall: 41, trim: 71, roof: 71, base: 72, glass: 41 },
    // Blue-tinted glass with aluminium mullions (light grey); grey mast.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      if (h > 140) return 71;
      return 41;
    },
    build() {
      // 182 m to the roof, 204 m to the antenna tip: 44 storeys, the top floors stepping in through four terraces to
      // the observation deck, then the telecom mast.
      return union(
        prism({ footprint: fp, y0: 0, height: 140 }),
        prism({ footprint: inset(0.8), y0: 140, height: 14 }),
        prism({ footprint: inset(0.62), y0: 154, height: 12 }),
        prism({ footprint: inset(0.45), y0: 166, height: 16 }),
        cylinder({ cx, cz, r: 1.8, y0: 182, height: 22 })
      );
    }
  };
};
