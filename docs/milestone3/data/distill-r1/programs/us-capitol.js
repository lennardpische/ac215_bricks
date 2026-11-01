module.exports = (api) => {
  const { prism, cylinder, dome, union, rect } = api.primitives;
  // OSM outline: central block with the two wings (Senate north, House south), long axis along z, 20 points.
  const fp = [[64, 0], [4, 9], [8, 47], [36, 47], [26, 88], [0, 98], [4, 141], [26, 142], [36, 168], [36, 182], [4, 188], [8, 226], [108, 219],
    [108, 188], [67, 182], [77, 127], [96, 125], [67, 47], [108, 41], [108, 10]];
  const dx = 52, dz = 114;
  return {
    name: "United States Capitol", city: "Washington DC",
    site: { width: 108, depth: 229, height: 88 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: null },
    // White marble and white-painted cast-iron dome; grey roofs and terrace.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 71;
      if (h > 20 && h <= 23) return 71;
      return 15;
    },
    build() {
      // 229 m long; wings and central block ~23 m to the balustrade. The cast-iron dome: a colonnaded drum ~30 m
      // across rising from 30 to 54 m on a broad base, the dome shell, the lantern and the Statue of Freedom at 87.6 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 23 }),
        cylinder({ cx: dx, cz: dz, r: 22, y0: 23, height: 7 }),
        cylinder({ cx: dx, cz: dz, r: 16, y0: 30, height: 24 }),
        dome({ cx: dx, cz: dz, r: 15, y0: 54 }),
        cylinder({ cx: dx, cz: dz, r: 3.5, y0: 69, height: 12 }),
        cylinder({ cx: dx, cz: dz, r: 1.2, y0: 81, height: 6.6 })
      );
    }
  };
};
