module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the thin rhomboid slab with V-notches on its short ends, ~80 x 30 m, on a diagonal.
  const fp = [[27, 87], [81, 67], [83, 63], [87, 65], [98, 61], [33, 0], [17, 6], [15, 12], [11, 8], [0, 12]];
  return {
    name: "200 Clarendon Street (John Hancock Tower)", city: "Boston",
    site: { width: 98, depth: 87, height: 241 },
    scheme: { wall: 41, trim: 71, roof: 72, base: 72, glass: 41 },
    // Reflective blue mirror glass; a dark grey band at the mechanical penthouse.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 3) return 72;
      if (h > 233) return 72;
      return 41;
    },
    build() {
      // 241 m, 62 storeys: Cobb's minimalist parallelogram slab, sheer from the ground; the notches on the short ends
      // run full height.
      return union(prism({ footprint: fp, y0: 0, height: 241 }));
    }
  };
};
