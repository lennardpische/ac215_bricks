module.exports = (api) => {
  const { prism, cylinder, dome, union, rect } = api.primitives;
  return {
    name: "United States Capitol", city: "Washington, D.C.",
    site: { width: 230, depth: 108, height: 88 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: null },
    rounded: true,
    // White sandstone and marble, painted cast-iron dome (white), grey roofs.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      return 15;
    },
    build() {
      // 229 m long, up to 107 m deep. Central block with the rotunda, House and Senate wings at each end
      // (~25 m to the balustrade). The cast-iron dome: peristyle drum ~41 m across to ~45 m, attic drum, dome
      // ~30 m across, lantern and the Statue of Freedom to 88 m.
      const cx = 115, cz = 54;
      return union(
        prism({ footprint: rect(70, 14, 90, 80), y0: 0, height: 25 }),        // central block
        prism({ footprint: rect(0, 4, 70, 100), y0: 0, height: 22 }),         // Senate wing
        prism({ footprint: rect(160, 4, 70, 100), y0: 0, height: 22 }),       // House wing
        prism({ footprint: rect(95, 0, 40, 14), y0: 0, height: 22 }),         // east portico
        cylinder({ cx, cz, r: 20.5, y0: 25, height: 20 }),                    // peristyle drum
        cylinder({ cx, cz, r: 16.5, y0: 45, height: 7 }),                     // attic
        dome({ cx, cz, r: 15, y0: 52 }),
        cylinder({ cx, cz, r: 3, y0: 66, height: 14 }),                       // lantern
        prism({ footprint: rect(cx - 1, cz - 1, 2, 2), y0: 80, height: 8 })   // Statue of Freedom
      );
    }
  };
};
