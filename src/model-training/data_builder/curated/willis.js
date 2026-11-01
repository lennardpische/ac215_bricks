module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  const B = {
    name: "Willis Tower", city: "Chicago",
    scheme: { wall: 0, glass: 40, trim: 72, roof: 72, base: 71, storeyM: 4.1, glassRatio: 0.6 },
    site: { width: 76, depth: 76, height: 442 },
    // Black anodised aluminium and bronze glass; mechanical floors read as gray bands at each tube top.
    facade(b, ctx) {
      if (b.interior) return 0;
      const h = b.layer * ctx.metersPerBrick;
      for (const top of [200, 263, 360, 442]) if (h > top - 2 * ctx.metersPerBrick && h <= top) return 72;
      return 0;
    },
    build() {
      // Nine 75 ft (22.86 m) square tubes in a 3x3 bundle. NW and SE tubes stop at floor 50 (~200 m),
      // NE and SW at floor 66 (~263 m), three more at floor 90 (~360 m); two reach the 442 m roof.
      const s = 22.86, o = 3.7; // margin so the 68.6 m bundle sits centred on the 76 m site
      const tube = (i, j, top) => prism({ footprint: rect(o + i * s, o + j * s, s, s), y0: 0, height: top });
      return union(
        tube(0, 0, 200), tube(2, 2, 200),            // NW, SE
        tube(2, 0, 263), tube(0, 2, 263),            // NE, SW
        tube(1, 0, 360), tube(2, 1, 360), tube(1, 2, 360),
        tube(1, 1, 442), tube(0, 1, 442)             // centre + west reach the roof
      );
    }
  };
  return B;
};
