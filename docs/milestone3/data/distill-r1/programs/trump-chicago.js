module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the riverfront plan with rounded ends, ~108 x 43 m, turned 47 degrees, 14 points.
  const fp = [[2, 71], [2, 87], [5, 91], [12, 96], [20, 94], [77, 41], [77, 26], [75, 25], [74, 9], [72, 4], [65, 0], [57, 1], [41, 16], [0, 55]];
  const cx = 38.6, cz = 47.7;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Trump International Hotel and Tower", city: "Chicago",
    site: { width: 77, depth: 96, height: 423 },
    scheme: { wall: 71, trim: 15, roof: 71, base: 72, glass: 41 },
    // Brushed stainless mullions and pale blue glass; white bands at the three setbacks.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 72;
      for (const s of [85, 180, 270]) if (h > s - ctx.metersPerBrick && h <= s) return 15;
      return 41;
    },
    build() {
      // 98 storeys, roof 357 m, spire 423 m. Three setbacks line up with the cornices of the neighbouring
      // Wrigley Building, Marina City and IBM Building (~85, 180 and 270 m).
      return union(
        prism({ footprint: fp, y0: 0, height: 85 }),
        prism({ footprint: inset(0.85), y0: 85, height: 95 }),
        prism({ footprint: inset(0.7), y0: 180, height: 90 }),
        prism({ footprint: inset(0.55), y0: 270, height: 87 }),
        cylinder({ cx, cz, r: 3, y0: 357, height: 66 })
      );
    }
  };
};
