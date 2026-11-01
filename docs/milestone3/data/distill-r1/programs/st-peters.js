module.exports = (api) => {
  const { prism, cylinder, dome, union, rect } = api.primitives;
  // OSM outline: Michelangelo's centralised Greek cross with Maderno's nave, axis along x (facade at the east, x ~ 200-217).
  const fp = [[198, 40], [113, 28], [78, 0], [46, 26], [22, 24], [0, 81], [26, 133], [78, 157], [160, 116], [194, 116], [194, 134], [217, 136], [216, 21], [200, 21]];
  const dx = 70, dz = 79;     // dome over the crossing
  return {
    name: "St. Peter's Basilica", city: "Vatican City",
    site: { width: 217, depth: 157, height: 137 },
    scheme: { wall: 19, trim: 15, roof: 71, base: 28, glass: null },
    // Travertine (tan) with white attic; the lead dome in light grey.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 28;
      if (h > 88) return 71;
      if (h > 42 && h <= 46) return 15;
      return 19;
    },
    build() {
      // Body ~45 m high (facade 45.5 m, 114.7 m wide); nave vault roof to ~50 m. The dome: drum 42 m inside
      // (~60 m outside) from 46 to 88 m, a ~30 m-radius shell, then the lantern and cross to 136.5 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 45 }),
        prism({ footprint: rect(80, 64, 120, 30), y0: 45, height: 5 }),            // nave roof
        prism({ footprint: rect(40, 64, 60, 30), y0: 45, height: 5 }),
        cylinder({ cx: dx, cz: dz, r: 30, y0: 45, height: 43 }),
        dome({ cx: dx, cz: dz, r: 29.5, y0: 88 }),
        cylinder({ cx: dx, cz: dz, r: 5, y0: 115, height: 18 }),
        cylinder({ cx: dx, cz: dz, r: 1.8, y0: 133, height: 3.5 })
      );
    }
  };
};
